"""Generate a strictly 3-page monochrome narrative PDF report for Case Study No. 67 (Variant B).

Uses ReportLab with strictly black ink (#000000), white table backgrounds (#FFFFFF),
and thin black borders (0.5pt/0.8pt) following the exact 3-page storytelling layout:
  Page 1: What the Project Is & How We Built It
  Page 2: Live Multi-Model Testing & Core Business Findings
  Page 3: Validation Audit, Reliability, Limitations & Responsible AI Verdict
"""

from __future__ import annotations

import json
from pathlib import Path
from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


BASE_DIR = Path(__file__).resolve().parent.parent
PDF_PATH = BASE_DIR / "report" / "PaySphere_CaseStudy67_Report.pdf"
METRICS_PATH = BASE_DIR / "outputs" / "validation_metrics.json"

BLACK = colors.HexColor("#000000")
WHITE = colors.HexColor("#FFFFFF")


def build_styles() -> dict[str, ParagraphStyle]:
    """Create crisp monochrome black typography styles with generous spacing."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleMono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=BLACK,
            alignment=TA_CENTER,
            spaceAfter=3,
        ),
        "subtitle": ParagraphStyle(
            "SubtitleMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.6,
            leading=11.5,
            textColor=BLACK,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "page_banner": ParagraphStyle(
            "PageBannerMono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=BLACK,
            alignment=TA_LEFT,
            spaceBefore=0,
            spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "H1Mono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.2,
            leading=13,
            textColor=BLACK,
            spaceBefore=7,
            spaceAfter=3.5,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "H2Mono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.0,
            leading=11.5,
            textColor=BLACK,
            spaceBefore=4.5,
            spaceAfter=2.5,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "BodyMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.4,
            textColor=BLACK,
            alignment=TA_JUSTIFY,
            spaceAfter=4.0,
        ),
        "bullet": ParagraphStyle(
            "BulletMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.4,
            leading=11.2,
            textColor=BLACK,
            leftIndent=11,
            firstLineIndent=-8,
            spaceAfter=2.8,
        ),
        "th": ParagraphStyle(
            "THMono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.0,
            leading=10.0,
            textColor=BLACK,
            alignment=TA_LEFT,
        ),
        "th_center": ParagraphStyle(
            "THCenterMono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.0,
            leading=10.0,
            textColor=BLACK,
            alignment=TA_CENTER,
        ),
        "td": ParagraphStyle(
            "TDMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.9,
            leading=10.0,
            textColor=BLACK,
            alignment=TA_LEFT,
        ),
        "td_center": ParagraphStyle(
            "TDCenterMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.9,
            leading=10.0,
            textColor=BLACK,
            alignment=TA_CENTER,
        ),
        "ascii_diagram": ParagraphStyle(
            "AsciiDiagram",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=6.8,
            leading=9.2,
            textColor=BLACK,
            leftIndent=4,
            spaceBefore=2,
            spaceAfter=4,
        ),
    }


def make_table(rows: list[list[Paragraph]], col_widths: list[float], top_bottom_pad: float = 2.8) -> Table:
    """Create a monochrome white-background table with thin black borders."""
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("TEXTCOLOR", (0, 0), (-1, -1), BLACK),
                ("GRID", (0, 0), (-1, -1), 0.5, BLACK),
                ("BOX", (0, 0), (-1, -1), 0.85, BLACK),
                ("LINEBELOW", (0, 0), (-1, 0), 0.95, BLACK),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4.2),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4.2),
                ("TOPPADDING", (0, 0), (-1, -1), top_bottom_pad),
                ("BOTTOMPADDING", (0, 0), (-1, -1), top_bottom_pad),
            ]
        )
    )
    return tbl


def make_boxed_diagram(ascii_text: str, usable_w: float, styles: dict[str, ParagraphStyle]) -> Table:
    """Wrap an ASCII workflow diagram in a crisp monochrome white box with thin black border."""
    tbl = Table([[Preformatted(ascii_text, styles["ascii_diagram"])]], colWidths=[usable_w])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("BOX", (0, 0), (-1, -1), 0.65, BLACK),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return tbl


def add_page_number(canvas, doc) -> None:
    """Draw monochrome footer with student details and page count."""
    canvas.saveState()
    canvas.setFont("Helvetica", 7.6)
    canvas.setFillColor(BLACK)
    canvas.drawString(15 * mm, 10 * mm, "PaySphere Case Study No. 67 (Variant B) — Prince Singh (150096725168) | ITM Skills University")
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page} of 3")
    canvas.restoreState()


def generate_pdf() -> int:
    """Build the strictly 3-page monochrome narrative PDF report aligned with validation_metrics.json."""
    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    styles = build_styles()

    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    vcomp = metrics["version_comparison_30_cases"]
    v10_ms = vcomp["v1.0"]["total_50_runtime_ms"]
    v11_ms = vcomp["v1.1"]["total_50_runtime_ms"]
    v12_ms = vcomp["v1.2"]["total_50_runtime_ms"]
    v12_per_pkt_ms = round(v12_ms / max(metrics["total_cases"], 1), 2)
    rep = metrics["deterministic_python_repeatability_app_001"]
    rep_avg_ms = rep["avg_runtime_ms"]
    rep_hash_short = f"{rep['sha256_hash'][:8]}...{rep['sha256_hash'][-4:]}"
    llm_rel_status = metrics["llm_10_run_reliability"]["llm_api_10_run_status"]

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=13 * mm,
        bottomMargin=15 * mm,
        title="PaySphere KYC & Loan Document Summary Assistant — Case Study No. 67 (Variant B)",
        author="Prince Singh (150096725168)",
    )
    usable_w = A4[0] - 30 * mm
    story = []

    # =========================================================================
    # PAGE 1 — CASE STUDY SCOPE, PROBLEM CANVAS & END-TO-END BUILD JOURNEY
    # =========================================================================
    story.append(Paragraph("PaySphere (Bengaluru) — KYC &amp; Loan Document Summary Assistant", styles["title"]))
    story.append(
        Paragraph(
            "<b>Student Name:</b> Prince Singh &nbsp;|&nbsp; <b>Roll No:</b> 150096725168 &nbsp;|&nbsp; "
            "<b>Institution:</b> ITM Skills University &nbsp;|&nbsp; <b>Date:</b> December 6, 2026<br/>"
            "<b>Course:</b> B.Tech CSE (AI &amp; Prompt Eng., Case Study 67, Variant B) &nbsp;|&nbsp; "
            "github.com/PRINCE7021/PaySphere-KYC-Prompt-Engineering",
            styles["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.0, color=BLACK, spaceBefore=2, spaceAfter=5))

    story.append(Paragraph("1. Understanding Case Study No. 67 (Variant B) &amp; Problem Canvas", styles["h1"]))
    story.append(
        Paragraph(
            "PaySphere is a Bengaluru-based digital lending and merchant payments platform onboarding roughly "
            "<b>500 merchant loan packets per month</b>. Every packet contains four documents: a <b>Main Application Form</b>, "
            "a <b>GST Certificate</b>, a <b>Bank Statement Summary &amp; NACH Mandate</b>, and a <b>Business Registration Document</b> "
            "(Udyam / Karnataka Shops &amp; Est.). Manual inspection creates three pain points: (1) slow <b>12–15 min/packet</b> reviews "
            "with ad-hoc notes; (2) silent Main Form vs. Attachment discrepancies (inflated turnover vs. verified bank credits, NACH "
            "loan/tenure drift, or 2-digit registration transpositions); and (3) zero privacy safeguards or audit trail when unstructured "
            "packets are pasted into cloud AI tools. Management's core question is: <b>\"Which onboarding checks fail most often?\"</b>",
            styles["body"],
        )
    )
    canvas_rows = [
        [Paragraph("Canvas Dimension", styles["th"]), Paragraph("PaySphere Bengaluru Specification (Case Study No. 67, Variant B)", styles["th"])],
        [Paragraph("<b>User &amp; Monthly Scale</b>", styles["td"]), Paragraph("Bengaluru KYC &amp; Credit Onboarding Officers reviewing ~500 merchant onboarding packets/month.", styles["td"])],
        [Paragraph("<b>Input Documents (4/pkt)</b>", styles["td"]), Paragraph("50 synthetic Faker packets: Main Application Form, GST Certificate, Bank Statement &amp; NACH Mandate, Business Reg Doc.", styles["td"])],
        [Paragraph("<b>Automated Outputs</b>", styles["td"]), Paragraph("Stage-gated JSON (<i>all_50_summaries.json</i>), completeness &amp; failure CSVs, and 50 HITL-locked officer briefs.", styles["td"])],
        [Paragraph("<b>Success Criteria</b>", styles["td"]), Paragraph("100% 5-pair discrepancy &amp; missing-KYC flagging, null-safe JSON extraction, and 0 AI auto-approvals/rejections.", styles["td"])],
        [Paragraph("<b>Primary Operational Risks</b>", styles["td"]), Paragraph("Cloud PII leakage, null-to-zero coercion (v1.0 bug), missed 2-digit ID swaps (1068/1086), and officer automation bias.", styles["td"])],
    ]
    story.append(make_table(canvas_rows, [usable_w * 0.24, usable_w * 0.76]))
    story.append(Spacer(1, 3))

    story.append(Paragraph("2. How We Worked Start-to-End (Chronological Phases 1 to 4)", styles["h1"]))
    for step_text in [
        "• <b>Step 1 — Privacy-Safe Synthetic Corpus (src/generate_synthetic_data.py):</b> Using Python <i>faker</i> (<i>en_IN</i>, <i>seed=42</i>), "
        "we generated <b>50 fictional Bengaluru merchant packets</b> (.json/.txt) plus <i>data/ground_truth_manifest.json</i> with zero real PII "
        "(<i>@example.invalid</i>, <i>+91-90000-*</i>, <i>29SYNTH*</i>): <b>32 clean (64.0%)</b> and <b>18 defective (36.0%)</b> holding "
        "<b>26 seeded check failures</b> (turnover inflation, mandate drift, GSTIN mismatches, Udyam 1068/1086 swaps, missing KYC, and [NOT PROVIDED] fields).",
        "• <b>Step 2 — Modular 4-Stage Chained Pipeline &amp; Gates (src/pipeline.py &amp; Modules):</b> Rather than using one monolithic prompt that "
        "leaks PII or miscalculates percentages, we split auditing into four sequential stages guarded by strict Python validation gates:",
    ]:
        story.append(Paragraph(step_text, styles["bullet"]))

    flow_rows = [
        [
            Paragraph("1. PII Scrub -&gt; Gate 1", styles["th_center"]),
            Paragraph("2. Extract JSON -&gt; Gate 2", styles["th_center"]),
            Paragraph("3. 5-Pair Audit -&gt; Gate 3", styles["th_center"]),
            Paragraph("4. Officer Note -&gt; Gate 4", styles["th_center"]),
        ],
        [
            Paragraph("Masks names, email, phone, PAN, Aadhaar, UPI, acct. Fails closed if PII leaks or &lt;4 sections.", styles["td"]),
            Paragraph("Splits main_form vs. attachments + 26-field provenance. Grounding check rejects unsupported claims.", styles["td"]),
            Paragraph("Audits KYC completeness + exact INR, %, month, GSTIN &amp; ID match (strict 0% ID/tenure).", styles["td"]),
            Paragraph("Assigns deterministic risk rating &amp; brief. Hard Lock:<br/><i>PENDING_OFFICER_<br/>SIGN_OFF</i>.", styles["td"]),
        ],
    ]
    story.append(make_table(flow_rows, [usable_w * 0.25] * 4, top_bottom_pad=2.5))
    story.append(Spacer(1, 3))
    for step_text in [
        "• <b>Step 3 — 6-Block Prompt Library &amp; Iterative Tuning (prompts/prompt_library.md):</b> Built tagged templates loaded at runtime by "
        "<i>PromptLibraryLoader</i> using all six blocks (Role, Context, Task, Constraints, Examples, Format), <i>[placeholders]</i>, 9 sub-components, "
        "and paired sample inputs/outputs. Evolved prompts one variable at a time (<i>v1.0 -&gt; v1.1 -&gt; v1.2</i>) to stop <i>0</i>-coercion and split schemas.",
        "• <b>Step 4 — Live Testing (ChatGPT &amp; DeepSeek-R1) + Transparent Execution Modes:</b> After Stage 1 scrubbing, we ran controlled live web "
        "evaluations in <b>ChatGPT</b> and <b>DeepSeek-R1</b> (10 fresh ChatGPT reliability runs on <i>APP_001</i>; all 30 cases <i>APP_001–APP_030</i> "
        "audited live on DeepSeek-R1). Locally, <i>auto | llm | deterministic</i> execution verifies provenance against sanitized text and logs "
        "<i>deterministic_python_fallback</i> (with API scripts reporting <i>NOT_EXECUTED_API_UNAVAILABLE</i> offline without paid <i>.env</i> keys).",
    ]:
        story.append(Paragraph(step_text, styles["bullet"]))

    story.append(Paragraph("Concrete End-to-End Packet Trace (Stage 1 Scrubbed Input -&gt; Stage 4 Audited Output)", styles["h2"]))
    trace_rows = [
        [
            Paragraph("Packet", styles["th"]),
            Paragraph("Stage 1 &amp; Stage 2 Extraction (Separated Namespaces)", styles["th"]),
            Paragraph("Stage 3 Checksum &amp; Stage 4 HITL Officer Decision", styles["th"]),
        ],
        [
            Paragraph("<b>APP_004</b><br/>Malnad Mart", styles["td"]),
            Paragraph("Owner PII masked to <i>[REDACTED_*]</i>; main_form (5.20M turnover, ID <i>1068</i>) isolated from bank/reg attachments (3.74M credits, ID <i>1086</i>).", styles["td"]),
            Paragraph("Flags <b>-28.08%</b> turnover drop + <b>1068/1086</b> digit swap -&gt; <i>FLAGGED_DISCREPANCY / HIGH / PENDING_OFFICER_SIGN_OFF</i>.", styles["td"]),
        ],
        [
            Paragraph("<b>APP_018</b><br/>Crescent Dist.", styles["td"]),
            Paragraph("Main Form <i>requested_tenure_months = [NOT PROVIDED]</i> while bank mandate states 18 mo; 26-field source provenance checked against packet text.", styles["td"]),
            Paragraph("Preserves <b>null</b> (never coerces 0) -&gt; tenure <i>UNVERIFIABLE_MISSING_DATA / INCOMPLETE_KYC / PENDING_OFFICER_SIGN_OFF</i>.", styles["td"]),
        ],
    ]
    story.append(make_table(trace_rows, [usable_w * 0.14, usable_w * 0.43, usable_w * 0.43], top_bottom_pad=2.5))

    # =========================================================================
    # PAGE 2 — TOOL COMPARISON (CHATGPT VS DEEPSEEK-R1) & BUSINESS FINDINGS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("PAGE 2 — TOOL COMPARISON (CHATGPT VS. DEEPSEEK-R1) &amp; BUSINESS FINDINGS", styles["page_banner"]))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BLACK, spaceBefore=0, spaceAfter=5))

    story.append(Paragraph("3. Live Fast vs. Reasoning Model Comparison (evidence/live_browser_runs.json)", styles["h1"]))
    story.append(
        Paragraph(
            "Using identical Stage 1 PII-scrubbed <i>v1.2</i> prompts (Temporary Chat OFF, persistent history saved), we tested <b>ChatGPT (Auto, "
            "Fast Model, Think OFF)</b> head-to-head against <b>DeepSeek-R1 (DeepThink ON)</b> on tricky packets (<i>APP_002–004</i>) and <i>APP_001</i>, "
            "then ran <b>10 fresh persistent ChatGPT sessions</b> on <i>APP_001</i> and audited <b>all 30 cases (APP_001–APP_030) live on DeepSeek-R1</b>:",
            styles["body"],
        )
    )

    cmp_rows = [
        [
            Paragraph("Evaluation Criterion", styles["th"]),
            Paragraph("Fast Model: ChatGPT (Auto, Free Tier, Think OFF)", styles["th"]),
            Paragraph("Reasoning Model: DeepSeek-R1 (DeepThink ON)", styles["th"]),
        ],
        [
            Paragraph("<b>Accuracy &amp; Coverage</b>", styles["td"]),
            Paragraph("<b>100%</b> paired check accuracy (15/15 on APP_002–004; 5/5 on APP_001) + <b>10/10 consistent APP_001 reliability runs</b>.", styles["td"]),
            Paragraph("<b>100% extraction, null &amp; status accuracy across all 30/30 live cases</b> (APP_001–030), flagging 1068/1086, 1476/1467, GSTIN &amp; APP_018 null.", styles["td"]),
        ],
        [
            Paragraph("<b>Context Window</b>", styles["td"]),
            Paragraph("~32K–128K tokens (Free web tier); fits multi-packet audit prompts without truncation.", styles["td"]),
            Paragraph("~64K–128K tokens; comfortably handles 5–6 packet batches (Batches 1–5) plus chain-of-thought reasoning traces.", styles["td"]),
        ],
        [
            Paragraph("<b>Measured Speed</b>", styles["td"]),
            Paragraph("<b>Batch (3 cases): 13.4 s</b> (1.9x faster)<br/><b>10-Run APP_001 Avg: 11.64 s</b> (5.74–15.66 s)", styles["td"]),
            Paragraph("<b>Batch (3 cases): 25.39 s</b> (10s think) | <b>APP_001: 4.25 s</b><br/><b>Batches 1–5 (5–6 cases): 13.43–23.0 s</b> (7–13s think)", styles["td"]),
        ],
        [
            Paragraph("<b>Cost</b>", styles["td"]),
            Paragraph("Free web tier / lower API token footprint with no hidden multi-step reasoning-token output multiplier.", styles["td"]),
            Paragraph("Free web tier / higher output token latency and cost overhead when DeepThink emits long reasoning blocks.", styles["td"]),
        ],
        [
            Paragraph("<b>Privacy</b>", styles["td"]),
            Paragraph("Cloud inference; safe here solely via Stage 1 scrubbing (production requires Zero-Data-Retention API).", styles["td"]),
            Paragraph("Cloud UI needs Stage 1 scrubbing; open-weights R1 allows private VPC self-hosting inside PaySphere infrastructure.", styles["td"]),
        ],
        [
            Paragraph("<b>Integration &amp; Risk Rules</b>", styles["td"]),
            Paragraph("Strict JSON without prose; 10/10 identical APP_001 verdicts; assigned APP_003 HIGH risk.", styles["td"]),
            Paragraph("Strict JSON across 30/30 cases; matched Python risk on 25/30 cases with <b>5 subjective risk divergences</b> (APP_003/007/011/015/022).", styles["td"]),
        ],
    ]
    story.append(make_table(cmp_rows, [usable_w * 0.17, usable_w * 0.415, usable_w * 0.415]))
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            "<b>Justified Final Model &amp; Architecture Choice:</b> We selected a <b>Hybrid Deterministic Python + Fast LLM Architecture</b>, escalating "
            "only ambiguous multi-document anomalies to DeepSeek-R1. ChatGPT Fast matched DeepSeek-R1 accuracy at <b>1.9x faster batch speed</b> (13.4 s "
            "vs. 25.39 s) and scored <b>10/10 fresh-chat consistency</b>, while DeepSeek-R1's 30-case run exposed <b>5/30 subjective risk-tier differences</b> "
            "(<i>APP_003</i> rated MEDIUM vs. HIGH; single severe mismatches rated HIGH vs. MEDIUM)—proving Python must own Stage 3 math, Stage 4 risk rules, and Gate 4 lock.",
            styles["body"],
        )
    )

    story.append(Paragraph("4. Core Business Findings Across All 50 Packets (\"Which checks fail most often?\")", styles["h1"]))
    story.append(
        Paragraph(
            f"Executing the complete 50-packet workflow in <i>deterministic_python_fallback</i> finished in <b>{v12_ms:.2f} ms</b> "
            f"(~{v12_per_pkt_ms:.2f} ms/packet), cleanly classifying <b>32 clean packets (64.0%)</b> and isolating <b>18 defective packets (36.0%)</b> "
            "containing <b>26 individual onboarding failures</b> (3 flagged-&amp;-incomplete, 12 discrepant, 3 incomplete KYC):",
            styles["body"],
        )
    )
    freq_rows = [
        [
            Paragraph("Rank", styles["th_center"]),
            Paragraph("Onboarding Check Category", styles["th"]),
            Paragraph("Failed", styles["th_center"]),
            Paragraph("% of 50", styles["th_center"]),
            Paragraph("% of 26", styles["th_center"]),
            Paragraph("Observed Evidence &amp; Root Cause in Dataset", styles["th"]),
        ],
        [Paragraph("1", styles["td_center"]), Paragraph("<b>Annual Turnover Mismatch (Form vs Bank)</b>", styles["td"]), Paragraph("<b>9</b>", styles["td_center"]), Paragraph("<b>18.0%</b>", styles["td_center"]), Paragraph("<b>34.6%</b>", styles["td_center"]), Paragraph("Merchants overstated declared turnover +22% to +40% above verified bank credits.", styles["td"])],
        [Paragraph("2", styles["td_center"]), Paragraph("<b>Missing Mandatory KYC / Form Fields</b>", styles["td"]), Paragraph("<b>6</b>", styles["td_center"]), Paragraph("<b>12.0%</b>", styles["td_center"]), Paragraph("<b>23.1%</b>", styles["td_center"]), Paragraph("8 gaps: cancelled cheque (3), address proof (2), BO (1), tenure/turnover [NOT PROVIDED] (2).", styles["td"])],
        [Paragraph("3", styles["td_center"]), Paragraph("Loan Amount Mismatch (Form vs Mandate)", styles["td"]), Paragraph("4", styles["td_center"]), Paragraph("8.0%", styles["td_center"]), Paragraph("15.4%", styles["td_center"]), Paragraph("NACH mandate amount drifted by INR 200,000–400,000 from Main Application Form.", styles["td"])],
        [Paragraph("4", styles["td_center"]), Paragraph("Loan Tenure Mismatch (Form vs Mandate)", styles["td"]), Paragraph("3", styles["td_center"]), Paragraph("6.0%", styles["td_center"]), Paragraph("11.5%", styles["td_center"]), Paragraph("Mandate repayment duration differed by 12–18 months from Main Form request.", styles["td"])],
        [Paragraph("5", styles["td_center"]), Paragraph("Business Reg ID Mismatch (Form vs Reg Doc)", styles["td"]), Paragraph("2", styles["td_center"]), Paragraph("4.0%", styles["td_center"]), Paragraph("7.7%", styles["td_center"]), Paragraph("Trailing 2-digit transpositions (1068 vs 1086 in APP_004; 1476 vs 1467 in APP_028).", styles["td"])],
        [Paragraph("6", styles["td_center"]), Paragraph("GSTIN Mismatch (Form vs GST Certificate)", styles["td"]), Paragraph("2", styles["td_center"]), Paragraph("4.0%", styles["td_center"]), Paragraph("7.7%", styles["td_center"]), Paragraph("Trailing 2-character mismatch between Form GSTIN and GST Certificate (APP_015, 043).", styles["td"])],
    ]
    story.append(make_table(freq_rows, [usable_w * 0.06, usable_w * 0.29, usable_w * 0.07, usable_w * 0.08, usable_w * 0.09, usable_w * 0.41]))
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            "<b>Executive Answer:</b> Over half (<b>57.7%</b>) of all PaySphere onboarding failures stem from just two checks: "
            "<b>Annual Turnover inflation against 12-month bank inflows (#1)</b> and <b>Missing Mandatory KYC items, led by cancelled cheques (#2)</b>.",
            styles["body"],
        )
    )

    # =========================================================================
    # PAGE 3 — VALIDATION, RUBRIC LIFT, LIMITATIONS & RESPONSIBLE AI
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("PAGE 3 — VALIDATION AUDIT, RUBRIC SCORING, LIMITATIONS &amp; RESPONSIBLE AI", styles["page_banner"]))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BLACK, spaceBefore=0, spaceAfter=5))

    story.append(Paragraph("5. Prompt Evolution, Hallucination Fixes &amp; Four Verification Channels", styles["h1"]))
    iter_rows = [
        [Paragraph("Version Progression", styles["th"]), Paragraph("Single Variable Changed", styles["th"]), Paragraph("Hallucination / Failure Fixed", styles["th"]), Paragraph("30-Case Audit Score", styles["th_center"])],
        [Paragraph("<b>v1.0 Baseline</b>", styles["td"]), Paragraph("Flat JSON schema, no negative constraint", styles["td"]), Paragraph("Coerced absent APP_018 tenure to 0 (invented +18m mismatch); missed attachment pairs", styles["td"]), Paragraph("18/30 (60.0%)<br/>1 Wrong, 11 Partly", styles["td_center"])],
        [Paragraph("<b>v1.0 -&gt; v1.1</b>", styles["td"]), Paragraph("Added strict null negative constraint", styles["td"]), Paragraph("Eliminated 0-coercion hallucination (Wrong=0; APP_018 extracted null properly)", styles["td"]), Paragraph("19/30 (63.33%)<br/>0 Wrong, 11 Partly", styles["td_center"])],
        [Paragraph("<b>v1.1 -&gt; v1.2</b>", styles["td"]), Paragraph("Split main_form/attachments + provenance", styles["td"]), Paragraph("Caught all bank/mandate/ID mismatches + 26-field grounding; verified 30/30 live DeepSeek-R1", styles["td"]), Paragraph("<b>30/30 (100%)</b><br/>Fallback &amp; Live Status", styles["td_center"])],
    ]
    story.append(make_table(iter_rows, [usable_w * 0.16, usable_w * 0.25, usable_w * 0.42, usable_w * 0.17]))
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            f"• <b>Four Strictly Separated Verification Channels &amp; 26/26 Unit Tests (tests/):</b> (1) <b>10-Run Python Repeatability (APP_001):</b> "
            f"10/10 runs averaged {rep_avg_ms:.3f} ms with 1 unique SHA-256 (<i>{rep_hash_short}</i>). (2) <b>10-Run Live ChatGPT Reliability (APP_001):</b> "
            f"10/10 fresh chats (11.64 s avg) returned valid JSON, ALL_CHECKS_PASSED, LOW risk &amp; PENDING_OFFICER_SIGN_OFF. (3) <b>30-Case Live DeepSeek-R1 "
            f"Audit:</b> 30/30 exact extraction &amp; verdict match (25/30 risk-tier). (4) <b>Python .env HTTP API Scripts:</b> honestly logged <i>{llm_rel_status}</i> offline.",
            styles["bullet"],
        )
    )

    story.append(Paragraph("6. Weighted Solution Evaluation Rubric (2.50 -&gt; 4.80/5.00), Impact &amp; Limitations", styles["h1"]))
    rubric_rows = [
        [
            Paragraph("Rubric Criterion (Weight)", styles["th"]),
            Paragraph("Manual", styles["th_center"]),
            Paragraph("v1.2", styles["th_center"]),
            Paragraph("Observed Evidence &amp; Scoring Rationale", styles["th"]),
        ],
        [
            Paragraph("<b>C1. Fact &amp; Null Handling (20%)</b>", styles["td"]),
            Paragraph("2.0", styles["td_center"]),
            Paragraph("<b>5.0</b>", styles["td_center"]),
            Paragraph("Preserves <i>null</i> (APP_018) without 0-coercion; 26-field provenance grounded against sanitized input.", styles["td"]),
        ],
        [
            Paragraph("<b>C2. Mismatch &amp; ID Recall (25%)</b>", styles["td"]),
            Paragraph("2.0", styles["td_center"]),
            Paragraph("<b>5.0</b>", styles["td_center"]),
            Paragraph("Detects 26/26 failures incl. 1068/1086, 1476/1467 &amp; GSTIN swaps (30/30 Python &amp; DeepSeek-R1).", styles["td"]),
        ],
        [
            Paragraph("<b>C3. Privacy &amp; PII Boundary (20%)</b>", styles["td"]),
            Paragraph("2.5", styles["td_center"]),
            Paragraph("<b>4.6</b>", styles["td_center"]),
            Paragraph("Gate 1 fails closed via <i>PIIGateError</i> (-0.4: structured regex requires statistical NER for free text).", styles["td"]),
        ],
        [
            Paragraph("<b>C4. Standardization &amp; Sample I/O (20%)</b>", styles["td"]),
            Paragraph("2.5", styles["td_center"]),
            Paragraph("<b>5.0</b>", styles["td_center"]),
            Paragraph("Validated JSON, CSV logs, paired prompt sample I/O (Section 6), and 50 uniform officer notes.", styles["td"]),
        ],
        [
            Paragraph("<b>C5. HITL &amp; Prod Readiness (15%)</b>", styles["td"]),
            Paragraph("4.0", styles["td_center"]),
            Paragraph("<b>4.2</b>", styles["td_center"]),
            Paragraph("50/50 PENDING lock + 10/10 live ChatGPT (-0.8: no Stage 0 OCR and unexecuted offline <i>.env</i> API).", styles["td"]),
        ],
        [
            Paragraph("<b>Weighted Total Score (100%)</b>", styles["td"]),
            Paragraph("<b>2.50</b>", styles["td_center"]),
            Paragraph("<b>4.80</b>", styles["td_center"]),
            Paragraph("<b>+2.30-point (+92%) quality improvement</b> across 26/26 passing tests &amp; interactive localhost web UI.", styles["td"]),
        ],
    ]
    story.append(make_table(rubric_rows, [usable_w * 0.29, usable_w * 0.08, usable_w * 0.07, usable_w * 0.56], top_bottom_pad=2.1))
    story.append(Spacer(1, 2.5))
    story.append(
        Paragraph(
            f"<b>Productivity &amp; Technical Boundaries:</b> Estimated officer review drops from ~12–15 min/packet (~100–125 hrs/mo) to ~3 min/packet "
            f"(~25 hrs/mo, <b>~75–80% estimated savings</b>) alongside measured runtimes of <b>{v12_ms:.2f} ms</b> (Python fallback) and <b>11.64–25.39 s</b> "
            "(live browser). <i>Known Limitations:</i> (1) <i>No Stage 0 OCR</i> (digital text/JSON only); (2) <i>Regex PII</i> needs statistical NER for unstructured "
            "paragraphs and <i>.env</i> Python HTTP API scripts stay at <i>NOT_EXECUTED_API_UNAVAILABLE</i> offline; (3) <i>LLM risk subjectivity</i> resolved via Stage 4 rules.",
            styles["body"],
        )
    )

    story.append(Paragraph("7. Responsible AI Governance, Conditional Go Verdict &amp; AI-Use Disclosure", styles["h1"]))
    for item in [
        "• <b>Privacy, Bias &amp; Secrets Hygiene:</b> All 50 packets use strictly synthetic <i>faker</i> identities (<i>@example.invalid</i>, <i>+91-90000-*</i>, "
        "<i>29SYNTH*</i>) with zero committed secrets or <i>.env</i> files. Gate 1 scrubs applicant PII prior to cloud inference, while objective numeric checks eliminate locality bias.",
        "• <b>Human-in-the-Loop (HITL) &amp; Interactive Localhost Demo (web/):</b> Under RBI Digital Lending compliance, AI never auto-approves or "
        "auto-rejects loans (<i>approval_status: \"PENDING_OFFICER_SIGN_OFF\"</i>, 50/50 locked). Our pure-frontend <b>localhost workbench</b> "
        "(<i>web/index.html</i> on <i>http://localhost:8080</i>) lets examiners inspect all 50 packets, vary INR tolerance dynamically, test the v1.0 "
        "null-bug vs. v1.2, trigger Gate 4 HITL blocks, and test custom packets live in the browser.",
        "• <b>Deployment Verdict: CONDITIONAL GO</b> for <b>Pilot Shadow Mode</b> (requiring Zero-Data-Retention API or self-hosted VPC inference, Stage 0 OCR, "
        "and mandatory officer sign-off); <b>NO-GO</b> for autonomous AI credit decisioning.",
        "• <b>Mandatory AI-Use Disclosure:</b> Live LLM evaluations were conducted solely using free-tier <b>ChatGPT (OpenAI Auto, Think OFF)</b> and "
        "<b>DeepSeek-R1 (DeepThink ON)</b> on Stage 1 PII-scrubbed packets, with all Python pipeline scripts, <i>faker</i> synthetic data generation, <i>26</i> automated unit tests, "
        "frontend workbench bundle generation, and PDF compilation executed locally in Python (screenshots archived in <i>evidence/screenshots/</i>).",
    ]:
        story.append(Paragraph(item, styles["bullet"]))

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    reader = PdfReader(str(PDF_PATH))
    page_count = len(reader.pages)
    print(f"Generated {PDF_PATH} -> {page_count} page(s)")
    return page_count


if __name__ == "__main__":
    pages = generate_pdf()
    if pages != 3:
        raise SystemExit(f"ERROR: Page count {pages} violates strict 3-page requirement!")
