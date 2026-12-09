"use strict";

const SPOTLIGHT_IDS = new Set(["APP_001", "APP_002", "APP_003", "APP_004", "APP_015", "APP_018", "APP_028"]);

let bundle = null;
let currentFilter = "all";
let currentSearch = "";
let selectedAppId = "APP_004";
let currentTolerance = 0;
let currentPromptVer = "v1.2";
const humanSignOffMap = new Map();

function esc(val) {
  if (val === null || val === undefined) return "null";
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtInr(val) {
  if (val === null || val === undefined) return '<span class="val-null">null</span>';
  return "INR " + Number(val).toLocaleString("en-IN");
}

function fmtMonths(val, simulateV10NullBug) {
  if (val === null || val === undefined) {
    return simulateV10NullBug
      ? '<span class="val-bug">0 months (v1.0 BUG)</span>'
      : '<span class="val-null">null (Not Provided)</span>';
  }
  return `${val} months`;
}

function badgeClassForStatus(status) {
  if (!status) return "badge-muted";
  if (status === "ALL_CHECKS_PASSED" || status === "MATCH" || status === "COMPLETE") return "badge-clean";
  if (status.startsWith("MATCH_WITHIN_")) return "badge-clean";
  if (status === "FLAGGED_AND_INCOMPLETE" || status === "DISCREPANCY_FLAGGED") return "badge-bad";
  return "badge-warn";
}

function badgeClassForRisk(risk) {
  if (risk === "LOW") return "badge-clean";
  if (risk === "MEDIUM") return "badge-warn";
  return "badge-bad";
}

function highlightRedactions(text) {
  const safe = esc(text);
  return safe.replace(/\[REDACTED_[A-Z_]+\]/g, (tok) => `<span class="redact-hl">${tok}</span>`);
}

function evaluateDynamicStage3(app, tolerancePct, simulateV10Bug) {
  const mf = app.stage_2.main_form;
  const att = app.stage_2.attachments;
  const base = app.stage_3;

  const missingFields = [...(base.completeness_check.missing_fields || [])];
  const formTurnover = simulateV10Bug && mf.declared_annual_turnover_inr === null ? 0 : mf.declared_annual_turnover_inr;
  const formTenure = simulateV10Bug && mf.requested_tenure_months === null ? 0 : mf.requested_tenure_months;

  const bankCredits = att.bank_statement_summary.verified_annual_credit_inr;
  const mandateLoan = att.nach_mandate.mandate_loan_amount_inr;
  const mandateTenure = att.nach_mandate.mandate_tenure_months;
  const gstCert = att.gst_certificate.gstin;
  const docReg = att.business_registration.registration_id;

  const evalInr = (label, a, b) => {
    if (a === null || b === null) {
      return { main: a, att: b, varianceInr: null, variancePct: null, status: "UNVERIFIABLE_MISSING_DATA" };
    }
    const diff = b - a;
    const pct = a !== 0 ? Number(((diff / a) * 100).toFixed(2)) : 0;
    let status = "MATCH";
    if (diff !== 0) {
      status = Math.abs(pct) <= tolerancePct ? `MATCH_WITHIN_${tolerancePct}%_TOLERANCE` : "DISCREPANCY_FLAGGED";
    }
    return { label, main: a, att: b, varianceInr: diff, variancePct: pct, status };
  };

  const turnoverPair = evalInr("annual_turnover", formTurnover, bankCredits);
  const loanPair = evalInr("loan_amount", mf.requested_loan_amount_inr, mandateLoan);

  let tenurePair;
  if (formTenure === null || mandateTenure === null) {
    tenurePair = { main: formTenure, att: mandateTenure, varianceMonths: null, status: "UNVERIFIABLE_MISSING_DATA" };
  } else {
    const mDiff = mandateTenure - formTenure;
    tenurePair = {
      main: formTenure,
      att: mandateTenure,
      varianceMonths: mDiff,
      status: mDiff === 0 ? "MATCH" : "DISCREPANCY_FLAGGED",
    };
  }

  const norm = (s) => (s ? String(s).trim().toUpperCase().replace(/\s+/g, "") : "");
  const gstMatch = norm(mf.declared_gstin) === norm(gstCert);
  const regMatch = norm(mf.declared_registration_id) === norm(docReg);

  const flags = [];
  if (turnoverPair.status === "DISCREPANCY_FLAGGED") {
    flags.push(`annual_turnover: Form INR ${turnoverPair.main.toLocaleString("en-IN")} vs Bank Credits INR ${turnoverPair.att.toLocaleString("en-IN")} (${turnoverPair.variancePct}%, exceeds ${tolerancePct}% tolerance)`);
  }
  if (loanPair.status === "DISCREPANCY_FLAGGED") {
    flags.push(`loan_amount: Form INR ${loanPair.main.toLocaleString("en-IN")} vs NACH Mandate INR ${loanPair.att.toLocaleString("en-IN")} (${loanPair.variancePct}%, exceeds ${tolerancePct}% tolerance)`);
  }
  if (tenurePair.status === "DISCREPANCY_FLAGGED") {
    flags.push(`loan_tenure: Form ${tenurePair.main} mo vs Mandate ${tenurePair.att} mo (variance ${tenurePair.varianceMonths > 0 ? "+" : ""}${tenurePair.varianceMonths} mo — strict 0% rule)`);
  }
  if (!gstMatch) {
    flags.push(`gstin_id: Form '${mf.declared_gstin}' vs GST Certificate '${gstCert}' (strict 0% match)`);
  }
  if (!regMatch) {
    flags.push(`registration_id: Form '${mf.declared_registration_id}' vs Business Reg Doc '${docReg}' (strict 0% match)`);
  }

  const hasDisc = flags.length > 0;
  const hasMissing = missingFields.length > 0;
  let overall = "ALL_CHECKS_PASSED";
  if (hasDisc && hasMissing) overall = "FLAGGED_AND_INCOMPLETE";
  else if (hasDisc) overall = "FLAGGED_DISCREPANCY";
  else if (hasMissing) overall = "INCOMPLETE_KYC";

  const totalIssues = flags.length + missingFields.length;
  const risk = totalIssues === 0 ? "LOW" : totalIssues === 1 ? "MEDIUM" : "HIGH";

  return {
    turnoverPair,
    loanPair,
    tenurePair,
    gstPair: { main: mf.declared_gstin, att: gstCert, status: gstMatch ? "MATCH" : "DISCREPANCY_FLAGGED" },
    regPair: { main: mf.declared_registration_id, att: docReg, status: regMatch ? "MATCH" : "DISCREPANCY_FLAGGED" },
    missingFields,
    flags,
    overall,
    risk,
  };
}

function renderPacketList() {
  const ul = document.getElementById("packet-list");
  const query = currentSearch.trim().toLowerCase();
  const filtered = bundle.applications.filter((app) => {
    const isClean = app.stage_3.overall_verification_status === "ALL_CHECKS_PASSED";
    if (currentFilter === "clean" && !isClean) return false;
    if (currentFilter === "defective" && isClean) return false;
    if (currentFilter === "spotlight" && !SPOTLIGHT_IDS.has(app.application_id)) return false;
    if (query) {
      const hay = `${app.application_id} ${app.merchant_trade_name} ${app.locality} ${app.error_tags.join(" ")}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  if (!filtered.length) {
    ul.innerHTML = '<li class="packet-item"><span class="packet-sub">No matching packets.</span></li>';
    return;
  }

  ul.innerHTML = filtered
    .map((app) => {
      const st = app.stage_3.overall_verification_status;
      const rk = app.stage_4.risk_rating;
      const active = app.application_id === selectedAppId ? "active" : "";
      return `
        <li class="packet-item ${active}" data-id="${app.application_id}">
          <div class="packet-item-top">
            <span class="packet-id">${app.application_id}</span>
            <span class="risk-badge ${badgeClassForRisk(rk)}">${rk}</span>
          </div>
          <div class="packet-name">${esc(app.merchant_trade_name)}</div>
          <div class="packet-sub">${esc(app.locality)} &bull; ${esc(st)}</div>
        </li>
      `;
    })
    .join("");

  ul.querySelectorAll(".packet-item[data-id]").forEach((li) => {
    li.addEventListener("click", () => {
      selectedAppId = li.getAttribute("data-id");
      document.getElementById("guardrail-alert").classList.add("hidden");
      renderPacketList();
      renderSelectedPacket();
    });
  });
}

function renderSelectedPacket() {
  const app = bundle.applications.find((a) => a.application_id === selectedAppId) || bundle.applications[0];
  const simulateBug = currentPromptVer === "v1.0";
  const sim = evaluateDynamicStage3(app, currentTolerance, simulateBug);

  document.getElementById("detail-app-id").textContent = app.application_id;
  document.getElementById("detail-trade-name").textContent = app.merchant_trade_name;

  const ob = document.getElementById("detail-overall-badge");
  ob.textContent = sim.overall;
  ob.className = `status-badge ${badgeClassForStatus(sim.overall)}`;

  const rb = document.getElementById("detail-risk-badge");
  rb.textContent = `${sim.risk} RISK`;
  rb.className = `risk-badge ${badgeClassForRisk(sim.risk)}`;

  document.getElementById("detail-meta").textContent =
    `${app.locality}, Bengaluru • ${app.business_category} • Alias: ${app.stage_1.merchant_alias}`;

  const tagsEl = document.getElementById("detail-tags");
  tagsEl.innerHTML = app.error_tags.length
    ? app.error_tags.map((t) => `<span class="tag-chip">Seeded Error: ${esc(t)}</span>`).join("")
    : '<span class="tag-chip">Seeded Ground Truth: CLEAN PACKET</span>';

  const decision = humanSignOffMap.get(app.application_id);
  const effectiveApprovalStatus = decision ? decision.status : app.stage_4.approval_status;
  const hitlBadge = document.getElementById("detail-hitl-badge");
  const lockTitle = document.getElementById("detail-lock-title");
  document.getElementById("detail-approval-lock").textContent = effectiveApprovalStatus;
  hitlBadge.classList.remove("status-approved", "status-rejected");
  if (decision && decision.status === "HUMAN_OFFICER_APPROVED") {
    hitlBadge.classList.add("status-approved");
    lockTitle.textContent = "Human Officer Signed Off";
  } else if (decision && decision.status === "HUMAN_OFFICER_REJECTED") {
    hitlBadge.classList.add("status-rejected");
    lockTitle.textContent = "Human Officer Rejected / Held";
  } else {
    lockTitle.textContent = "Human-in-the-Loop Locked";
  }

  // Stage 1
  document.getElementById("s1-gate").textContent = `GATE 1: ${app.stage_1.gate_1_status}`;
  const red = app.stage_1.redactions_applied;
  document.getElementById("s1-redactions").innerHTML = Object.entries(red)
    .map(([k, v]) => `<span class="red-chip">${esc(k.replace("_redacted", ""))}: <strong>${v}</strong></span>`)
    .join("");
  document.getElementById("s1-sanitized-text").innerHTML = highlightRedactions(app.stage_1.sanitized_document_text);

  // Stage 2
  const mf = app.stage_2.main_form;
  const att = app.stage_2.attachments;
  const provCount = Object.keys(app.stage_2.field_provenance || {}).length;
  document.getElementById("s2-gate").textContent = `GATE 2: ${app.stage_2.gate_2_status}`;
  document.getElementById("s2-method-line").innerHTML =
    `Extraction: <code>${esc(app.stage_2.extraction_method)}</code> &bull; Provenance: <strong>${provCount} fields verified</strong> &bull; API Status: <code>${esc(app.stage_2.api_status)}</code>`;

  document.getElementById("s2-extract-cols").innerHTML = `
    <div class="extract-box">
      <h4>Main Application Form (Claims)</h4>
      <div class="kv-row"><span>Annual Turnover</span><span class="kv-val">${simulateBug && mf.declared_annual_turnover_inr === null ? '<span class="val-bug">INR 0 (v1.0 BUG)</span>' : fmtInr(mf.declared_annual_turnover_inr)}</span></div>
      <div class="kv-row"><span>Loan Amount</span><span class="kv-val">${fmtInr(mf.requested_loan_amount_inr)}</span></div>
      <div class="kv-row"><span>Loan Tenure</span><span class="kv-val">${fmtMonths(mf.requested_tenure_months, simulateBug)}</span></div>
      <div class="kv-row"><span>Declared GSTIN</span><span class="kv-val">${esc(mf.declared_gstin)}</span></div>
      <div class="kv-row"><span>Registration ID</span><span class="kv-val">${esc(mf.declared_registration_id)}</span></div>
    </div>
    <div class="extract-box">
      <h4>Verified Attachments (Ground)</h4>
      <div class="kv-row"><span>Bank 12M Credits</span><span class="kv-val">${fmtInr(att.bank_statement_summary.verified_annual_credit_inr)}</span></div>
      <div class="kv-row"><span>NACH Mandate Loan</span><span class="kv-val">${fmtInr(att.nach_mandate.mandate_loan_amount_inr)}</span></div>
      <div class="kv-row"><span>NACH Tenure</span><span class="kv-val">${att.nach_mandate.mandate_tenure_months} months</span></div>
      <div class="kv-row"><span>GST Cert. GSTIN</span><span class="kv-val">${esc(att.gst_certificate.gstin)}</span></div>
      <div class="kv-row"><span>Business Reg ID</span><span class="kv-val">${esc(att.business_registration.registration_id)}</span></div>
    </div>
  `;
  document.getElementById("s2-raw-json").textContent = JSON.stringify(
    { main_form: mf, attachments: att, provenance_fields: provCount },
    null,
    2
  );

  // Stage 3
  document.getElementById("s3-gate").textContent = `GATE 3: ${app.stage_3.gate_3_status}`;
  document.getElementById("s3-completeness").innerHTML = sim.missingFields.length
    ? `<span><strong>KYC Completeness:</strong> <span class="status-badge badge-warn">INCOMPLETE</span></span><span>Missing: ${sim.missingFields.map((m) => `<code>${esc(m)}</code>`).join(", ")}</span>`
    : `<span><strong>KYC Completeness:</strong> <span class="status-badge badge-clean">COMPLETE</span></span><span>All mandatory KYC declarations &amp; financial fields present</span>`;

  const pairRows = [
    {
      name: "1. Annual Turnover (Form vs. Bank Credits)",
      mf: sim.turnoverPair.main === null ? '<span class="val-null">null</span>' : fmtInr(sim.turnoverPair.main),
      att: fmtInr(sim.turnoverPair.att),
      varText: sim.turnoverPair.varianceInr === null ? "N/A (Missing)" : `INR ${sim.turnoverPair.varianceInr.toLocaleString("en-IN")} (${sim.turnoverPair.variancePct}%)`,
      tolRule: `${currentTolerance}% Dynamic INR`,
      status: sim.turnoverPair.status,
    },
    {
      name: "2. Loan Amount (Form vs. NACH Mandate)",
      mf: fmtInr(sim.loanPair.main),
      att: fmtInr(sim.loanPair.att),
      varText: `INR ${sim.loanPair.varianceInr.toLocaleString("en-IN")} (${sim.loanPair.variancePct}%)`,
      tolRule: `${currentTolerance}% Dynamic INR`,
      status: sim.loanPair.status,
    },
    {
      name: "3. Loan Tenure (Form vs. NACH Mandate)",
      mf: fmtMonths(sim.tenurePair.main, simulateBug),
      att: `${sim.tenurePair.att} months`,
      varText: sim.tenurePair.varianceMonths === null ? "Unverifiable (null)" : `${sim.tenurePair.varianceMonths > 0 ? "+" : ""}${sim.tenurePair.varianceMonths} months`,
      tolRule: "Strict 0% Locked",
      status: sim.tenurePair.status,
    },
    {
      name: "4. GSTIN ID (Form vs. GST Certificate)",
      mf: `<code>${esc(sim.gstPair.main)}</code>`,
      att: `<code>${esc(sim.gstPair.att)}</code>`,
      varText: sim.gstPair.status === "MATCH" ? "Exact Match" : "Mismatch",
      tolRule: "Strict 0% Locked",
      status: sim.gstPair.status,
    },
    {
      name: "5. Business Reg ID (Form vs. Reg Doc)",
      mf: `<code>${esc(sim.regPair.main)}</code>`,
      att: `<code>${esc(sim.regPair.att)}</code>`,
      varText: sim.regPair.status === "MATCH" ? "Exact Match" : "ID Transposition / Mismatch",
      tolRule: "Strict 0% Locked",
      status: sim.regPair.status,
    },
  ];

  document.getElementById("s3-pairs-tbody").innerHTML = pairRows
    .map(
      (r) => `
      <tr>
        <td><strong>${r.name}</strong></td>
        <td>${r.mf}</td>
        <td>${r.att}</td>
        <td>${r.varText}</td>
        <td><code>${r.tolRule}</code></td>
        <td><span class="status-badge ${badgeClassForStatus(r.status)}">${r.status}</span></td>
      </tr>
    `
    )
    .join("");

  const discBox = document.getElementById("s3-discrepancies");
  if (sim.flags.length || (simulateBug && app.application_id === "APP_018")) {
    discBox.className = "discrepancy-box has-issues";
    const bugNotice =
      simulateBug && app.application_id === "APP_018"
        ? "<li><strong>v1.0 Null-Coercion Bug Active:</strong> Missing tenure was coerced to <code>0</code>, creating a false <code>+18 month</code> discrepancy! Switch back to <code>v1.2</code> to restore <code>null</code> safety.</li>"
        : "";
    discBox.innerHTML = `<strong>Flagged Discrepancies (${sim.flags.length}):</strong><ul>${bugNotice}${sim.flags.map((f) => `<li>${esc(f)}</li>`).join("")}</ul>`;
  } else {
    discBox.className = "discrepancy-box";
    discBox.innerHTML = `<strong>Flagged Discrepancies:</strong> None under current <code>${currentTolerance}%</code> INR tolerance.`;
  }

  // Stage 4
  const s4Decision = humanSignOffMap.get(app.application_id);
  const s4Status = s4Decision ? s4Decision.status : app.stage_4.approval_status;
  const s4GateBadge = document.getElementById("s4-gate");
  s4GateBadge.textContent = s4Decision ? `GATE 4: ${s4Status}` : "GATE 4: LOCKED";

  document.getElementById("s4-metrics").innerHTML = `
    <span class="s4-chip">Risk Rating: <span class="risk-badge ${badgeClassForRisk(sim.risk)}">${sim.risk}</span></span>
    <span class="s4-chip">Approval Lock: <code>${esc(s4Status)}</code></span>
    <span class="s4-chip">AI Auto-Decision Prohibited: <strong>${app.stage_4.ai_decision_prohibited}</strong></span>
  `;

  const auditLogEl = document.getElementById("officer-audit-log");
  auditLogEl.classList.remove("is-approved", "is-rejected");
  if (s4Decision) {
    auditLogEl.classList.add(s4Decision.status === "HUMAN_OFFICER_APPROVED" ? "is-approved" : "is-rejected");
    auditLogEl.innerHTML = `
      <div><strong>Audit Trail Status:</strong> <code>${esc(s4Decision.status)}</code></div>
      <div class="audit-log-meta">
        <div><strong>Officer:</strong> ${esc(s4Decision.officerName)}</div>
        <div><strong>Timestamp:</strong> ${esc(s4Decision.timestamp)}</div>
        <div><strong>Review Note:</strong> ${esc(s4Decision.reviewNote)}</div>
        <div><strong>AI Auto-Decision Prohibited:</strong> <code>${app.stage_4.ai_decision_prohibited}</code> (Gate 4 AI lock enforced)</div>
      </div>
    `;
  } else {
    auditLogEl.innerHTML = `
      <div><strong>Audit Trail Status:</strong> <code>${esc(app.stage_4.approval_status)}</code></div>
      <div class="audit-log-meta">Awaiting authorized human credit officer sign-off. <strong>AI Auto-Decision Prohibited:</strong> <code>${app.stage_4.ai_decision_prohibited}</code>.</div>
    `;
  }

  document.getElementById("s4-exec-note").innerHTML = `
    <strong>Officer Executive Summary:</strong><br/>${esc(app.stage_4.executive_summary)}
    <br/><small><strong>Recommended Action:</strong> ${esc(app.stage_4.recommended_next_action)}</small>
  `;

  const ds = app.live_deepseek_audit;
  document.getElementById("s4-live-deepseek").innerHTML = ds
    ? `<strong>Live DeepSeek-R1 Verification (${esc(ds.batch_id)}):</strong> Verdict <code>${esc(ds.observed_overall_status)}</code> matched Python <code>${esc(ds.expected_overall_status)}</code> | Risk Policy Note: ${esc(ds.notes)}`
    : "Application is in portfolio batch APP_031–APP_050 (verified across 50-packet Python pipeline; live LLM 30-case benchmark covers APP_001–APP_030).";
}

function renderAnalyticsTab() {
  const ranking = bundle.metrics.onboarding_check_failure_ranking;
  document.getElementById("failure-bars").innerHTML = ranking
    .map((item) => {
      const share26 = ((item.failure_count / 26) * 100).toFixed(1);
      return `
        <div class="bar-row">
          <div><strong>${esc(item.check_name)}</strong></div>
          <div class="bar-track"><div class="bar-fill" style="width:${Math.min(100, item.pct_of_50_apps * 4)}%"></div></div>
          <div><strong>${item.failure_count}</strong> cases (${item.pct_of_50_apps}% / ${share26}% of 26)</div>
        </div>
      `;
    })
    .join("");

  const rep = bundle.metrics.deterministic_python_repeatability_app_001;
  const cg = bundle.live_comparison.chatgpt_10_run_summary;
  const ds = bundle.live_comparison.deepseek_30_case_summary;
  const cards = [
    {
      title: "1. Deterministic Python Repeatability",
      status: "EXECUTED",
      badge: "badge-clean",
      desc: `${rep.runs}/10 fallback runs on APP_001 averaged ${rep.avg_runtime_ms} ms with 1 SHA-256 hash (${rep.sha256_hash.slice(0, 10)}...).`,
    },
    {
      title: "2. Live ChatGPT Reliability (10 Fresh Chats)",
      status: "EXECUTED (LIVE)",
      badge: "badge-clean",
      desc: `10/10 valid JSON & identical ALL_CHECKS_PASSED / LOW verdicts on APP_001. Average latency: ${cg.avg_elapsed_seconds} s.`,
    },
    {
      title: "3. Live DeepSeek-R1 Audit (30 Cases)",
      status: "EXECUTED (LIVE)",
      badge: "badge-clean",
      desc: `30/30 exact extraction, null preservation & status match across APP_001–030 (25/30 risk-tier agreement).`,
    },
    {
      title: "4. Automated Python .env HTTP API",
      status: "NOT_EXECUTED_API_UNAVAILABLE",
      badge: "badge-muted",
      desc: "0/10 executed offline because zero paid API keys are stored in .env (honestly logged, never mocked).",
    },
  ];
  document.getElementById("channels-grid").innerHTML = cards
    .map(
      (c) => `
      <div class="channel-card">
        <span class="status-badge ${c.badge}">${c.status}</span>
        <h4>${c.title}</h4>
        <p>${c.desc}</p>
      </div>
    `
    )
    .join("");

  document.getElementById("rubric-tbody").innerHTML =
    bundle.rubric
      .map(
        (r) => `
      <tr>
        <td><strong>${esc(r.criterion)}</strong></td>
        <td>${r.weight_pct}%</td>
        <td>${r.manual_score.toFixed(1)}</td>
        <td><strong>${r.v12_score.toFixed(1)}</strong></td>
        <td>${esc(r.rationale)}</td>
      </tr>
    `
      )
      .join("") +
    `<tr><td><strong>Weighted Total (100%)</strong></td><td>100%</td><td><strong>2.50</strong></td><td><strong>4.80</strong></td><td><strong>+2.30-point (+92%) quality improvement</strong></td></tr>`;
}

// Custom Browser Pipeline (Pure JS Stage 1-4 Engine)
const CUSTOM_PRESET_TRICKY = `====================================================================
PAYSPHERE MERCHANT ONBOARDING & LOAN PACKET — CUSTOM_001
====================================================================
[SECTION 1: MAIN APPLICATION FORM]
Applicant Contact Name   : Rahul Sharma
Applicant Email          : rahul.sharma@example.invalid
Applicant Phone          : +91-9876543210
Applicant Tax Ref (Mask) : ABCDE1234F
Merchant Trade Name      : Nandi Fresh Roasters
Business Locality        : Indiranagar, Bengaluru
Declared Annual Turnover : INR 8,000,000
Requested Loan Amount    : INR 1,500,000
Requested Loan Tenure    : 24 months
Declared GSTIN           : 29SYNTH9001A1Z5
Declared Registration ID : UDYAM-KA-BLR-2022-1068
Beneficial Owner Declared: YES
Cancelled Cheque Attached: YES
Address Proof Attached   : YES
KYC Declaration Signed   : YES

[SECTION 2: ATTACHMENT — GST CERTIFICATE]
Certificate GSTIN        : 29SYNTH9001A1Z5
GST Reported Turnover    : INR 8,000,000
Registration Status      : ACTIVE

[SECTION 3: ATTACHMENT — BANK STATEMENT SUMMARY & NACH MANDATE]
12M Verified Credits     : INR 6,200,000
Mandate Loan Amount      : INR 1,500,000
Mandate Loan Tenure      : 24 months
Cancelled Cheque Verified: YES

[SECTION 4: ATTACHMENT — BUSINESS REGISTRATION DOCUMENT]
Registration ID          : UDYAM-KA-BLR-2022-1086
Address Proof Verified   : YES
Beneficial Owner Verified: YES
====================================================================`;

const CUSTOM_PRESET_LEAK = `====================================================================
PAYSPHERE MERCHANT ONBOARDING & LOAN PACKET — CUSTOM_BAD
====================================================================
[SECTION 1: MAIN APPLICATION FORM]
Applicant Email          : founder@realdomain.com
Merchant Trade Name      : QuickTest Mart
Declared Annual Turnover : INR 4,000,000
[SECTION 2: ATTACHMENT — GST CERTIFICATE]
Certificate GSTIN        : 29SYNTH9999Z1Z1
====================================================================`;

function runBrowserCustomPipeline() {
  const raw = document.getElementById("custom-input").value || "";
  const tol = Math.max(0, Number(document.getElementById("custom-tolerance").value || 0));
  const out = document.getElementById("custom-output");

  const requiredSections = [
    "MAIN APPLICATION FORM",
    "GST CERTIFICATE",
    "BANK STATEMENT SUMMARY",
    "BUSINESS REGISTRATION DOCUMENT",
  ];
  const missingSections = requiredSections.filter((s) => !raw.toUpperCase().includes(s));
  if (missingSections.length) {
    out.innerHTML = `<div class="guardrail-alert">GATE 1 BLOCKED (PIIGateError): Missing mandatory document section(s): ${missingSections.map(esc).join(", ")}</div>`;
    return;
  }

  let redCount = { names: 0, emails: 0, phones: 0, tax: 0 };
  let scrubbed = raw
    .replace(/(Applicant Contact Name\s*:\s*)(.+)/gi, (_, p) => { redCount.names++; return `${p}[REDACTED_APPLICANT_NAME]`; })
    .replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g, () => { redCount.emails++; return "[REDACTED_EMAIL]"; })
    .replace(/(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}/g, () => { redCount.phones++; return "[REDACTED_PHONE]"; })
    .replace(/\b[A-Z]{5}\d{4}[A-Z]\b/g, () => { redCount.tax++; return "[REDACTED_PAN]"; });

  const pickInr = (pattern) => {
    const m = scrubbed.match(pattern);
    if (!m) return null;
    if (/NOT PROVIDED/i.test(m[1])) return null;
    return Number(m[1].replace(/,/g, ""));
  };
  const pickStr = (pattern) => {
    const m = scrubbed.match(pattern);
    return m ? m[1].trim() : null;
  };
  const pickInt = (pattern) => {
    const m = scrubbed.match(pattern);
    return m ? Number(m[1]) : null;
  };

  const formTurn = pickInr(/Declared Annual Turnover\s*:\s*(?:INR\s*)?([0-9,]+|\[NOT PROVIDED\])/i);
  const bankTurn = pickInr(/12M Verified Credits\s*:\s*(?:INR\s*)?([0-9,]+)/i);
  const formLoan = pickInr(/Requested Loan Amount\s*:\s*(?:INR\s*)?([0-9,]+)/i);
  const mandLoan = pickInr(/Mandate Loan Amount\s*:\s*(?:INR\s*)?([0-9,]+)/i);
  const formTen = pickInt(/Requested Loan Tenure\s*:\s*(\d+)\s*months/i);
  const mandTen = pickInt(/Mandate Loan Tenure\s*:\s*(\d+)\s*months/i);
  const formGst = pickStr(/Declared GSTIN\s*:\s*([A-Z0-9]+)/i);
  const certGst = pickStr(/Certificate GSTIN\s*:\s*([A-Z0-9]+)/i);
  const formReg = pickStr(/Declared Registration ID\s*:\s*([^\n]+)/i);
  const docReg = pickStr(/Registration ID\s*:\s*([^\n]+)/i);
  const trade = pickStr(/Merchant Trade Name\s*:\s*([^\n]+)/i) || "Custom Merchant";

  const turnDiff = formTurn !== null && bankTurn !== null ? bankTurn - formTurn : null;
  const turnPct = turnDiff !== null && formTurn !== 0 ? Number(((turnDiff / formTurn) * 100).toFixed(2)) : null;
  const turnOk = turnDiff === 0 || (turnPct !== null && Math.abs(turnPct) <= tol);
  const regOk = formReg && docReg && formReg.toUpperCase() === docReg.toUpperCase();
  const gstOk = formGst && certGst && formGst.toUpperCase() === certGst.toUpperCase();
  const loanDiff = formLoan !== null && mandLoan !== null ? mandLoan - formLoan : null;
  const loanPct = loanDiff !== null && formLoan !== 0 ? Number(((loanDiff / formLoan) * 100).toFixed(2)) : null;
  const loanOk = loanDiff === 0 || (loanPct !== null && Math.abs(loanPct) <= tol);
  const tenOk = formTen !== null && mandTen !== null && formTen === mandTen;

  const issues = [];
  if (!turnOk) issues.push(`Turnover mismatch: ${turnPct}% (exceeds ${tol}% tolerance)`);
  if (!loanOk) issues.push(`Loan mismatch: ${loanPct}% (exceeds ${tol}% tolerance)`);
  if (!tenOk) issues.push(`Tenure mismatch/missing: Form ${formTen} vs Mandate ${mandTen} (Strict 0%)`);
  if (!gstOk) issues.push(`GSTIN mismatch: ${formGst} vs ${certGst} (Strict 0%)`);
  if (!regOk) issues.push(`Registration ID mismatch: ${formReg} vs ${docReg} (Strict 0%)`);

  const risk = issues.length === 0 ? "LOW" : issues.length === 1 ? "MEDIUM" : "HIGH";
  out.innerHTML = `
    <div class="redaction-chips">
      <span class="gate-badge gate-pass">GATE 1: PASS</span>
      <span class="red-chip">Names scrubbed: ${redCount.names}</span>
      <span class="red-chip">Emails scrubbed: ${redCount.emails}</span>
      <span class="red-chip">Phones scrubbed: ${redCount.phones}</span>
      <span class="red-chip">PAN scrubbed: ${redCount.tax}</span>
    </div>
    <p><strong>Merchant:</strong> ${esc(trade)} &bull; <strong>Risk:</strong> <span class="risk-badge ${badgeClassForRisk(risk)}">${risk}</span> &bull; <strong>Lock:</strong> <code>PENDING_OFFICER_SIGN_OFF</code></p>
    <div class="${issues.length ? "discrepancy-box has-issues" : "discrepancy-box"}">
      <strong>Stage 3 Audit (${tol}% INR tolerance; Strict 0% Tenure/IDs):</strong>
      ${issues.length ? `<ul>${issues.map((i) => `<li>${esc(i)}</li>`).join("")}</ul>` : "All 5 cross-document checks passed cleanly."}
    </div>
    <details class="json-drawer" open>
      <summary>Stage 1 Scrubbed Text Preview</summary>
      <pre class="doc-preview">${highlightRedactions(scrubbed)}</pre>
    </details>
  `;
}

function wireEvents() {
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  document.getElementById("packet-search").addEventListener("input", (e) => {
    currentSearch = e.target.value;
    renderPacketList();
  });

  document.querySelectorAll(".filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".filter-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentFilter = btn.dataset.filter;
      renderPacketList();
    });
  });

  const slider = document.getElementById("tolerance-slider");
  const setTol = (val) => {
    currentTolerance = Number(val);
    slider.value = currentTolerance;
    document.getElementById("tolerance-readout").textContent = `${currentTolerance}%`;
    document.querySelectorAll(".preset-btn[data-tol]").forEach((b) => {
      b.classList.toggle("active", Number(b.dataset.tol) === currentTolerance);
    });
    renderSelectedPacket();
  };
  slider.addEventListener("input", (e) => setTol(e.target.value));
  document.querySelectorAll(".preset-btn[data-tol]").forEach((b) => {
    b.addEventListener("click", () => setTol(b.dataset.tol));
  });

  document.querySelectorAll(".ver-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".ver-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      currentPromptVer = btn.dataset.ver;
      document.getElementById("version-hint").innerHTML =
        currentPromptVer === "v1.0"
          ? "<strong>v1.0 Simulation:</strong> Lacks null negative constraint — check <code>APP_018</code> to see missing tenure coerced to <code>0</code>!"
          : "Separated <code>main_form</code> vs. <code>attachments</code> + strict <code>null</code> preservation + 26-field provenance.";
      renderSelectedPacket();
    });
  });

  const alertBox = document.getElementById("guardrail-alert");
  document.getElementById("btn-sim-approve").addEventListener("click", () => {
    alertBox.classList.remove("hidden");
    alertBox.textContent = "Gate 4 BLOCKED (ValidationGateError): 'AUTO_APPROVED' is prohibited! approval_status MUST stay PENDING_OFFICER_SIGN_OFF.";
  });
  document.getElementById("btn-sim-reject").addEventListener("click", () => {
    alertBox.classList.remove("hidden");
    alertBox.textContent = "Gate 4 BLOCKED (ValidationGateError): 'AUTO_REJECTED' is prohibited! Clerical mismatches require human officer sign-off.";
  });

  const recordOfficerDecision = (status) => {
    const officerInput = document.getElementById("officer-name-input").value.trim();
    const noteInput = document.getElementById("officer-note-input").value.trim();
    const defaultNote =
      status === "HUMAN_OFFICER_APPROVED"
        ? "Verified Udyam ID / bank statement manually; cleared for sanction."
        : "Held/rejected after manual officer audit pending supporting KYC verification.";
    humanSignOffMap.set(selectedAppId, {
      status,
      officerName: officerInput || "Officer: Prince Singh (Credit Desk)",
      reviewNote: noteInput || defaultNote,
      timestamp: new Date().toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "medium" }),
    });
    renderSelectedPacket();
  };

  document.getElementById("btn-officer-approve").addEventListener("click", () => {
    recordOfficerDecision("HUMAN_OFFICER_APPROVED");
  });
  document.getElementById("btn-officer-reject").addEventListener("click", () => {
    recordOfficerDecision("HUMAN_OFFICER_REJECTED");
  });
  document.getElementById("btn-officer-reset").addEventListener("click", () => {
    humanSignOffMap.delete(selectedAppId);
    renderSelectedPacket();
  });

  document.getElementById("custom-input").value = CUSTOM_PRESET_TRICKY;
  document.getElementById("btn-preset-tricky").addEventListener("click", () => {
    document.getElementById("custom-input").value = CUSTOM_PRESET_TRICKY;
    runBrowserCustomPipeline();
  });
  document.getElementById("btn-preset-missing").addEventListener("click", () => {
    document.getElementById("custom-input").value = CUSTOM_PRESET_LEAK;
    runBrowserCustomPipeline();
  });
  document.getElementById("btn-run-custom").addEventListener("click", runBrowserCustomPipeline);
}

async function init() {
  const resp = await fetch("data/demo_bundle.json");
  bundle = await resp.json();

  document.getElementById("kpi-total").textContent = bundle.metrics.total_cases;
  document.getElementById("kpi-clean").textContent = bundle.metrics.clean_cases;
  document.getElementById("kpi-flagged").textContent = bundle.metrics.flagged_or_incomplete_cases;
  document.getElementById("kpi-lock").textContent =
    `${bundle.metrics.approval_lock_breakdown.PENDING_OFFICER_SIGN_OFF}/${bundle.metrics.total_cases}`;

  wireEvents();
  renderPacketList();
  renderSelectedPacket();
  renderAnalyticsTab();
  runBrowserCustomPipeline();
}

init().catch((err) => {
  document.getElementById("workbench").innerHTML = `<div class="guardrail-alert">Failed to load web/data/demo_bundle.json: ${esc(err)}. Run via python3 -m http.server 8080 --directory web</div>`;
});
