"""Modular LLM Client & Prompt Library Loader for PaySphere.

Loads versioned prompt templates directly from `prompts/prompt_library.md`,
substitutes `[PLACEHOLDERS]`, reads API configuration safely from `.env` or
environment variables, executes OpenAI-compatible chat completions with retries,
and degrades gracefully with explicit `API_UNAVAILABLE` status when no API key is
configured. Never fabricates LLM responses or hardcodes credentials.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests


BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_PROMPT_LIB = BASE_DIR / "prompts" / "prompt_library.md"
DEFAULT_ENV_PATH = BASE_DIR / ".env"

PLACEHOLDER_KEY_TOKENS = {
    "",
    "your_api_key_here",
    "your_fast_model_api_key_here",
    "your_reasoning_model_api_key_here",
    "changeme",
}


class LLMUnavailableError(RuntimeError):
    """Raised when live LLM mode is required but credentials/endpoint are unavailable."""


class PromptTemplateError(KeyError):
    """Raised when a requested prompt ID/version cannot be found or rendered."""


def load_env_file(env_path: Path = DEFAULT_ENV_PATH) -> None:
    """Load `.env` key=value pairs without overwriting existing environment variables."""
    try:
        from dotenv import load_dotenv  # type: ignore

        if env_path.exists():
            load_dotenv(dotenv_path=env_path, override=False)
            return
    except ImportError:
        pass

    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


class PromptLibraryLoader:
    """Parses and renders versioned prompt templates from `prompts/prompt_library.md`."""

    BLOCK_PATTERN = re.compile(
        r"<!--\s*PROMPT_ID:\s*([A-Za-z0-9_]+)\s*\|\s*VERSION:\s*([A-Za-z0-9_.]+)\s*-->\s*"
        r"```text\n(.*?)\n```\s*"
        r"<!--\s*END_PROMPT\s*-->",
        re.DOTALL,
    )

    def __init__(self, library_path: Path = DEFAULT_PROMPT_LIB) -> None:
        self.library_path = library_path
        self._templates: Dict[Tuple[str, str], str] = {}
        self._load()

    def _load(self) -> None:
        if not self.library_path.exists():
            raise FileNotFoundError(f"Prompt library not found at {self.library_path}")
        content = self.library_path.read_text(encoding="utf-8")
        for match in self.BLOCK_PATTERN.finditer(content):
            prompt_id = match.group(1).strip()
            version = match.group(2).strip()
            template_body = match.group(3)
            self._templates[(prompt_id, version)] = template_body

    def list_prompts(self) -> List[Tuple[str, str]]:
        """Return sorted list of `(prompt_id, version)` pairs loaded from disk."""
        return sorted(self._templates.keys())

    def get_template(self, prompt_id: str, version: str = "v1.2") -> str:
        """Fetch raw prompt text for `(prompt_id, version)`."""
        key = (prompt_id, version)
        if key not in self._templates:
            raise PromptTemplateError(f"Prompt ({prompt_id}, {version}) not found in {self.library_path}")
        return self._templates[key]

    def render_prompt(self, prompt_id: str, version: str = "v1.2", **variables: Any) -> str:
        """Substitute `[PLACEHOLDER]` slots inside a prompt template cleanly."""
        rendered = self.get_template(prompt_id, version)
        for var_name, var_val in variables.items():
            placeholder = f"[{var_name}]"
            if isinstance(var_val, (dict, list)):
                replacement = json.dumps(var_val, indent=2)
            elif var_val is None:
                replacement = "null"
            else:
                replacement = str(var_val)
            rendered = rendered.replace(placeholder, replacement)
        return rendered


@dataclass
class LLMConfig:
    """Runtime settings for one LLM role (`fast` or `reasoning`)."""

    role: str
    provider: str
    api_key: str
    base_url: str
    model_name: str
    timeout_seconds: int = 45
    max_retries: int = 2

    @property
    def is_configured(self) -> bool:
        key_clean = (self.api_key or "").strip()
        if not self.base_url:
            return False
        # Local Ollama OpenAI-compat endpoints may use dummy key `"ollama"`
        if "localhost" in self.base_url or "127.0.0.1" in self.base_url:
            return bool(self.model_name)
        return bool(key_clean) and key_clean.lower() not in PLACEHOLDER_KEY_TOKENS and bool(self.model_name)


@dataclass
class LLMResponse:
    """Structured response envelope separating API results from unavailable/error states."""

    available: bool
    status: str  # OK | API_UNAVAILABLE | API_ERROR | INVALID_JSON
    model_name: str
    provider: str
    latency_ms: Optional[float] = None
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    raw_text: str = ""
    parsed_json: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


def extract_json_from_text(raw_text: str) -> Optional[Dict[str, Any]]:
    """Parse JSON object from raw model output, stripping optional markdown fences."""
    cleaned = raw_text.strip()
    if not cleaned:
        return None
    fence_match = re.search(r"```(?:json)?\s*\n(.*?)\n```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        obj = json.loads(cleaned)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                obj = json.loads(cleaned[start : end + 1])
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None
        return None


def get_llm_config(role: str = "fast") -> LLMConfig:
    """Build LLMConfig from environment variables (after loading `.env` if present)."""
    load_env_file()
    timeout_s = int(os.environ.get("LLM_TIMEOUT_SECONDS", "45"))
    retries = int(os.environ.get("LLM_MAX_RETRIES", "2"))

    if role == "reasoning":
        provider = os.environ.get("REASONING_PROVIDER", os.environ.get("LLM_PROVIDER", "deepseek"))
        api_key = os.environ.get("REASONING_API_KEY", "") or os.environ.get("LLM_API_KEY", "")
        base_url = os.environ.get("REASONING_BASE_URL", "https://api.deepseek.com/v1")
        model_name = os.environ.get("REASONING_MODEL_NAME", "deepseek-reasoner")
    else:
        provider = os.environ.get("LLM_PROVIDER", "openai_compatible")
        api_key = os.environ.get("LLM_API_KEY", "") or os.environ.get("OPENAI_API_KEY", "")
        base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")
        model_name = os.environ.get("FAST_MODEL_NAME", "gpt-4o-mini")

    return LLMConfig(
        role=role,
        provider=provider,
        api_key=api_key,
        base_url=base_url.rstrip("/"),
        model_name=model_name,
        timeout_seconds=timeout_s,
        max_retries=retries,
    )


class LLMClient:
    """Configurable OpenAI-compatible HTTP client with retry & availability checking."""

    def __init__(self, role: str = "fast", config: Optional[LLMConfig] = None) -> None:
        self.config = config or get_llm_config(role=role)

    def is_available(self) -> bool:
        """Return True only when non-placeholder API configuration is present."""
        return self.config.is_configured

    def complete_json(self, prompt_text: str, system_prompt: Optional[str] = None) -> LLMResponse:
        """Send a prompt to the configured LLM endpoint and parse structured JSON."""
        if not self.is_available():
            return LLMResponse(
                available=False,
                status="API_UNAVAILABLE",
                model_name=self.config.model_name,
                provider=self.config.provider,
                error=(
                    f"No valid API key configured for role='{self.config.role}' "
                    f"(set credentials in `.env` based on `.env.example`)."
                ),
            )

        url = f"{self.config.base_url}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.config.api_key}",
        }
        messages: List[Dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt_text})

        payload: Dict[str, Any] = {
            "model": self.config.model_name,
            "messages": messages,
        }
        if "reasoner" not in self.config.model_name.lower():
            payload["temperature"] = 0.0

        last_err: Optional[str] = None
        for attempt in range(self.config.max_retries + 1):
            t0 = time.perf_counter()
            try:
                resp = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.config.timeout_seconds,
                )
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                if resp.status_code >= 400:
                    last_err = f"HTTP {resp.status_code}: {resp.text[:300]}"
                    if resp.status_code in {429, 500, 502, 503, 504} and attempt < self.config.max_retries:
                        time.sleep(0.5 * (2**attempt))
                        continue
                    return LLMResponse(
                        available=True,
                        status="API_ERROR",
                        model_name=self.config.model_name,
                        provider=self.config.provider,
                        latency_ms=latency_ms,
                        error=last_err,
                    )

                try:
                    body = resp.json()
                    raw_text = body["choices"][0]["message"]["content"]
                    if not isinstance(raw_text, str):
                        raise TypeError("choices[0].message.content must be a string")
                    usage = body.get("usage", {}) if isinstance(body.get("usage"), dict) else {}
                except (ValueError, KeyError, IndexError, TypeError) as exc:
                    return LLMResponse(
                        available=True,
                        status="INVALID_JSON",
                        model_name=self.config.model_name,
                        provider=self.config.provider,
                        latency_ms=latency_ms,
                        raw_text=resp.text[:500] if isinstance(resp.text, str) else "",
                        error=f"Malformed chat completion response envelope: {exc}",
                    )
                parsed = extract_json_from_text(raw_text)
                if parsed is None:
                    return LLMResponse(
                        available=True,
                        status="INVALID_JSON",
                        model_name=self.config.model_name,
                        provider=self.config.provider,
                        latency_ms=latency_ms,
                        prompt_tokens=usage.get("prompt_tokens"),
                        completion_tokens=usage.get("completion_tokens"),
                        total_tokens=usage.get("total_tokens"),
                        raw_text=raw_text,
                        error="Model response could not be parsed as valid JSON.",
                    )

                return LLMResponse(
                    available=True,
                    status="OK",
                    model_name=self.config.model_name,
                    provider=self.config.provider,
                    latency_ms=latency_ms,
                    prompt_tokens=usage.get("prompt_tokens"),
                    completion_tokens=usage.get("completion_tokens"),
                    total_tokens=usage.get("total_tokens"),
                    raw_text=raw_text,
                    parsed_json=parsed,
                )
            except requests.RequestException as exc:
                last_err = f"Network/client error: {exc}"
                if attempt < self.config.max_retries:
                    time.sleep(0.5 * (2**attempt))
                    continue

        return LLMResponse(
            available=False,
            status="API_ERROR",
            model_name=self.config.model_name,
            provider=self.config.provider,
            error=last_err or "Unknown API error",
        )
