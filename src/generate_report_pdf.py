"""Generate a strictly 3-page monochrome narrative PDF report for Case Study No. 67 (Variant B).

Uses ReportLab with strictly black ink (#000000), white table backgrounds (#FFFFFF),
and thin black borders (0.5pt/0.8pt) following the exact 3-page storytelling layout:
  Page 1: What the Project Is & How We Built It
  Page 2: Live Multi-Model Testing & Core Business Findings
  Page 3: Validation Audit, Reliability, Limitations & Responsible AI Verdict
"""

from __future__ import annotations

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


def make_table(rows: list[list[Paragraph]], col_widths: list[float]) -> Table:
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
                ("LEFTPADDING", (0, 0), (-1, -1), 4.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4.5),
                ("TOPPADDING", (0, 0), (-1, -1), 3.2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3.2),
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
    """Build the strictly 3-page monochrome narrative PDF report and return exact page count."""
    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    styles = build_styles()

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
    # PAGE 1 — WHAT THE PROJECT IS & HOW WE BUILT IT
    # =========================================================================
    story.append(Paragraph("PaySphere (Bengaluru) — KYC &amp; Loan Document Summary Assistant", styles["title"]))
    story.append(
        Paragraph(
            "<b>Student Name:</b> Prince Singh &nbsp;|&nbsp; <b>Roll No:</b> 150096725168 &nbsp;|&nbsp; "
            "<b>Institution:</b> ITM Skills University<br/>"
            "<b>Course:</b> B.Tech CSE — AI and Prompt Engineering (Case Study No. 67, Variant B) &nbsp;|&nbsp; "
            "<b>Date:</b> December 6, 2026",
            styles["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.0, color=BLACK, spaceBefore=2, spaceAfter=6))

    story.append(Paragraph("1. Introduction &amp; Business Problem (What &amp; Why)", styles["h1"]))
    story.append(
        Paragraph(
            "PaySphere is a digital lending and merchant payments platform in Bengaluru onboarding approximately "
            "<b>500 merchant loan applications per month</b>. Each packet contains four distinct documents: a "
            "<b>Main Application Form</b>, a <b>GST Certificate</b>, a <b>Bank Statement Summary &amp; NACH Mandate</b>, "
            "and a <b>Business Registration Document</b> (Udyam / Karnataka Shops &amp; Establishment). Today, officers inspect "
            "these multi-section packets manually by hand, creating three operational bottlenecks: (1) inconsistent review notes "
            "and slow 12–15 minute triage per packet; (2) silent numeric discrepancies between the Main Form and attachments "
            "(such as overstated turnover vs. verified bank credits, NACH mandate loan/tenure drift, or transposed registration IDs); "
            "and (3) no verifiable audit log proving how an AI summary was checked or safeguarded against PII exposure.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "To solve this safely without replacing human credit officers, we built a <b>privacy-first, 4-stage chained KYC &amp; Loan "
            "Document Summary Assistant</b>. The system scrubs personal identifiers before inference, separates form vs. attachment figures "
            "into strict JSON contracts, flags missing KYC fields and cross-document variances down to the exact rupee and percentage, and "
            "generates standardized officer briefs locked strictly for human sign-off.",
            styles["body"],
        )
    )

    story.append(Paragraph("2. End-to-End Methodology (How We Built It — Step-by-Step)", styles["h1"]))
    story.append(Paragraph("Phase A — Synthetic Data &amp; Ground Truth Creation (src/generate_synthetic_data.py)", styles["h2"]))
    story.append(
        Paragraph(
            "Because real customer PII, PAN/Aadhaar numbers, or API secrets must never enter cloud LLMs or Git repositories, we used Python "
            "<i>faker</i> (<i>en_IN</i> locale, <i>seed=42</i>) to synthesize <b>50 realistic Bengaluru merchant packets</b> in both <i>.json</i> "
            "and <i>.txt</i> formats alongside <i>data/ground_truth_manifest.json</i>. Exactly <b>32 packets (64.0%)</b> are clean, while "
            "<b>18 packets (36.0%)</b> contain injected audit errors: inflated Form turnover vs. Bank Credits, loan amount/tenure drift against "
            "the NACH mandate, trailing GSTIN mismatches, two-digit Udyam ID transpositions (e.g., <i>1068</i> vs. <i>1086</i>), missing KYC "
            "proofs, and omitted <i>[NOT PROVIDED]</i> fields (<i>APP_018</i>, <i>APP_035</i>).",
            styles["body"],
        )
    )

    story.append(Paragraph("Phase B — Four-Stage Chained Pipeline (src/pipeline.py)", styles["h2"]))
    story.append(
        Paragraph(
            "Rather than trusting a single monolithic prompt, the workflow decomposes verification into four sequential stages joined by "
            "strict JSON interface contracts and programmatic validation gates (<i>validate_stage_1</i> through <i>validate_stage_4</i>):",
            styles["body"],
        )
    )
    workflow_ascii = (
        "[Raw Packet] --> Stage 1: PII Scrubbing    --> Gate 1 (Zero raw PII; 4 sections)\n"
        "             --> Stage 2: Fact Extraction  --> Gate 2 (Form vs Attachments; null kept)\n"
        "             --> Stage 3: KYC & 5-Pair Audit --> Gate 3 (INR, %, month variance check)\n"
        "             --> Stage 4: Officer Brief    --> Gate 4 (PENDING_OFFICER_SIGN_OFF) --> [Officer]"
    )
    story.append(make_boxed_diagram(workflow_ascii, usable_w, styles))
    story.append(Spacer(1, 3))

    story.append(Paragraph("Phase C — Prompt Engineering Evolution (prompts/prompt_library.md)", styles["h2"]))
    story.append(
        Paragraph(
            "Every prompt template uses standardized <i>[placeholders]</i> and all <b>six building blocks</b> (<i>Role, Context, Task, "
            "Constraints, Examples, Format</i>). Through single-variable iterations (<i>v1.0 → v1.1 → v1.2</i>), we added negative constraints "
            "forbidding missing-value inference (<i>output null if absent</i>) and partitioned extraction into <i>main_form</i> vs. <i>attachments</i> "
            "namespaces so conflicting figures never overwrite each other.",
            styles["body"],
        )
    )

    story.append(Paragraph("Problem Canvas Summary (Variant B)", styles["h2"]))
    canvas_rows = [
        [Paragraph("Dimension", styles["th"]), Paragraph("PaySphere Bengaluru Specification (Case Study No. 67, Variant B)", styles["th"])],
        [Paragraph("<b>User &amp; Scale</b>", styles["td"]), Paragraph("Bengaluru KYC &amp; Credit Onboarding Officers reviewing ~500 merchant loan packets/month.", styles["td"])],
        [Paragraph("<b>Input &amp; Docs</b>", styles["td"]), Paragraph("50 synthetic Faker packets: Main Application Form, GST Certificate, Bank Statement &amp; Mandate, Business Reg Doc.", styles["td"])],
        [Paragraph("<b>Output</b>", styles["td"]), Paragraph("Stage-gated JSON (<i>all_50_summaries.json</i>), completeness CSV report, and 50 HITL-locked officer review notes.", styles["td"])],
        [Paragraph("<b>Pain Point</b>", styles["td"]), Paragraph("Slow manual reading (12–15 min/packet), ad-hoc summaries, missed KYC proofs, silent Form-vs-Attachment drift.", styles["td"])],
        [Paragraph("<b>Success Metric</b>", styles["td"]), Paragraph("100% mismatch flagging across all 5 pairs, 100% JSON schema determinism, and 0 AI auto-decisions.", styles["td"])],
        [Paragraph("<b>Key Risks</b>", styles["td"]), Paragraph("Cloud PII leakage, null-to-zero hallucinations (v1.0), missed 2-digit registration transpositions, automation bias.", styles["td"])],
    ]
    story.append(make_table(canvas_rows, [usable_w * 0.21, usable_w * 0.79]))

    # =========================================================================
    # PAGE 2 — LIVE MULTI-MODEL TESTING & CORE BUSINESS FINDINGS
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("PAGE 2 — LIVE MULTI-MODEL TESTING &amp; CORE BUSINESS FINDINGS", styles["page_banner"]))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BLACK, spaceBefore=0, spaceAfter=5))

    story.append(Paragraph("3. Live Browser Evaluation: Fast Model (ChatGPT) vs. Reasoning Model (DeepSeek-R1)", styles["h1"]))
    story.append(
        Paragraph(
            "To benchmark real-world LLM behavior without exposing raw identifiers, we first scrubbed packets through <b>Stage 1</b> and "
            "executed <b>4 targeted live browser prompts</b> with persistent chat history enabled (Temporary Chat OFF for live viva verification, "
            "all prompt and output screenshots archived in <i>evidence/screenshots/</i>):",
            styles["body"],
        )
    )
    for item in [
        "• <b>Batch Tricky Audit (Runs 1 &amp; 2):</b> Both <b>ChatGPT (Auto, Fast Mode, Think OFF)</b> and <b>DeepSeek-R1 (DeepThink ON)</b> "
        "received identical Stage 1 scrubbed payloads containing three multi-error packets: <i>APP_002</i> (turnover mismatch + missing cancelled cheque), "
        "<i>APP_003</i> (loan amount + tenure mismatch), and <i>APP_004</i> (turnover mismatch + subtle <i>1068</i> vs. <i>1086</i> Udyam ID transposition).",
        "• <b>Consistency Verification (Runs 3 &amp; 4):</b> Both models independently audited clean Case #01 (<i>APP_001</i>, Kaveri Foods) "
        "to confirm deterministic JSON structure and exact agreement with our local Python baseline.",
    ]:
        story.append(Paragraph(item, styles["bullet"]))

    story.append(Spacer(1, 3))
    cmp_rows = [
        [
            Paragraph("Criterion", styles["th"]),
            Paragraph("Fast Model: ChatGPT (Auto, Free Tier, Think OFF)", styles["th"]),
            Paragraph("Reasoning Model: DeepSeek-R1 (DeepThink ON)", styles["th"]),
        ],
        [
            Paragraph("<b>Accuracy</b>", styles["td"]),
            Paragraph("<b>100%</b> check accuracy (15/15 cross-checks on 3 tricky cases; 5/5 on APP_001). Caught 1068/1086 transposition and exact INR/% variances.", styles["td"]),
            Paragraph("<b>100%</b> check accuracy (15/15 cross-checks on 3 tricky cases; 5/5 on APP_001). Verified arithmetic explicitly in trace (-22.037% &rarr; -22.04%).", styles["td"]),
        ],
        [
            Paragraph("<b>Context Window</b>", styles["td"]),
            Paragraph("~32K–128K tokens (Free web tier routing); cleanly accommodated the ~9.3 KB 3-packet batch.", styles["td"]),
            Paragraph("~64K–128K tokens; comfortably fits full packets plus multi-step chain-of-thought reasoning traces.", styles["td"]),
        ],
        [
            Paragraph("<b>Measured Speed</b>", styles["td"]),
            Paragraph("<b>Run 1 (3 cases): 13.4 s</b> (1.9x faster on batch)<br/><b>Run 3 (APP_001): 5.74 s</b>", styles["td"]),
            Paragraph("<b>Run 2 (3 cases): 25.39 s</b> (Thought for 10s)<br/><b>Run 4 (APP_001): 4.25 s</b> (Thought for 1s)", styles["td"]),
        ],
        [
            Paragraph("<b>Cost</b>", styles["td"]),
            Paragraph("Lower token footprint with no hidden multi-step reasoning-token output multiplier.", styles["td"]),
            Paragraph("Higher output token latency/cost when DeepThink generates extended reasoning traces.", styles["td"]),
        ],
        [
            Paragraph("<b>Privacy</b>", styles["td"]),
            Paragraph("Cloud inference; safe here due to Stage 1 scrubbing (requires Zero-Data-Retention API in production).", styles["td"]),
            Paragraph("Cloud UI needs Stage 1 scrubbing; open-weights R1 supports private self-hosted VPC deployment.", styles["td"]),
        ],
        [
            Paragraph("<b>Integration</b>", styles["td"]),
            Paragraph("Strict JSON; APP_003: HIGH risk (2 mandate discrepancies).", styles["td"]),
            Paragraph("Strict JSON; APP_003: MEDIUM risk (complete KYC weighted).", styles["td"]),
        ],
    ]
    story.append(make_table(cmp_rows, [usable_w * 0.16, usable_w * 0.42, usable_w * 0.42]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<b>Justified Hybrid Architecture Selection:</b> Because ChatGPT Fast achieved identical <b>100%</b> discrepancy detection to DeepSeek-R1 "
            "while running <b>1.9x faster</b> on the 3-packet batch (13.4 s vs. 25.39 s), our production design adopts a <b>Hybrid Deterministic Python "
            "+ Fast LLM Pipeline</b>. Deterministic Python enforces Stage 1 PII scrubbing, arithmetic variance math, objective risk scoring "
            "(<i>0 issues &rarr; LOW</i>, <i>1 &rarr; MEDIUM</i>, <i>2+ &rarr; HIGH</i>), and the HITL lock, while a Fast LLM handles unstructured "
            "extraction—escalating only ambiguous edge cases to Reasoning R1.",
            styles["body"],
        )
    )

    story.append(Paragraph("4. Core Business Question &amp; 50-Case Execution Results", styles["h1"]))
    story.append(
        Paragraph(
            "Executing <i>src/pipeline.py (v1.2)</i> across all 50 synthetic Bengaluru merchant packets finished in <b>21.95 ms</b> "
            "(~0.44 ms/packet), classifying <b>32 clean packets (64.0%)</b> as <i>ALL_CHECKS_PASSED</i> and flagging <b>18 defective packets "
            "(36.0%)</b> containing <b>26 individual check failures</b>. Every single packet (<b>50/50</b>) remained strictly locked to "
            "<i>PENDING_OFFICER_SIGN_OFF</i>. Answering PaySphere's core business question — <b>\"Which onboarding checks fail most often?\"</b>:",
            styles["body"],
        )
    )
    freq_rows = [
        [
            Paragraph("Rank", styles["th_center"]),
            Paragraph("Onboarding Check Category", styles["th"]),
            Paragraph("Failed", styles["th_center"]),
            Paragraph("% of 50", styles["th_center"]),
            Paragraph("Share of 26", styles["th_center"]),
            Paragraph("Observed Discrepancy Pattern in Dataset", styles["th"]),
        ],
        [Paragraph("1", styles["td_center"]), Paragraph("<b>Annual Turnover Mismatch (Form vs Bank)</b>", styles["td"]), Paragraph("<b>9</b>", styles["td_center"]), Paragraph("<b>18.0%</b>", styles["td_center"]), Paragraph("<b>34.6%</b>", styles["td_center"]), Paragraph("Form declared turnover +22% to +40% above 12M verified bank credits.", styles["td"])],
        [Paragraph("2", styles["td_center"]), Paragraph("<b>Missing Mandatory KYC / Form Fields</b>", styles["td"]), Paragraph("<b>6</b>", styles["td_center"]), Paragraph("<b>12.0%</b>", styles["td_center"]), Paragraph("<b>23.1%</b>", styles["td_center"]), Paragraph("8 missing fields: cancelled cheque (3), address proof (2), BO (1), tenure/turnover (2).", styles["td"])],
        [Paragraph("3", styles["td_center"]), Paragraph("Loan Amount Mismatch (Form vs Mandate)", styles["td"]), Paragraph("4", styles["td_center"]), Paragraph("8.0%", styles["td_center"]), Paragraph("15.4%", styles["td_center"]), Paragraph("NACH mandate loan amount differed by INR 200,000–400,000 from Form.", styles["td"])],
        [Paragraph("4", styles["td_center"]), Paragraph("Loan Tenure Mismatch (Form vs Mandate)", styles["td"]), Paragraph("3", styles["td_center"]), Paragraph("6.0%", styles["td_center"]), Paragraph("11.5%", styles["td_center"]), Paragraph("Mandate tenure diverged by 12–18 months from Main Application Form.", styles["td"])],
        [Paragraph("5", styles["td_center"]), Paragraph("Business Reg ID Mismatch (Form vs Reg Doc)", styles["td"]), Paragraph("2", styles["td_center"]), Paragraph("4.0%", styles["td_center"]), Paragraph("7.7%", styles["td_center"]), Paragraph("Trailing 2-digit transpositions (e.g., UDYAM-KA-BLR-2019-1068 vs 1086).", styles["td"])],
        [Paragraph("6", styles["td_center"]), Paragraph("GSTIN Mismatch (Form vs GST Certificate)", styles["td"]), Paragraph("2", styles["td_center"]), Paragraph("4.0%", styles["td_center"]), Paragraph("7.7%", styles["td_center"]), Paragraph("Trailing 2-character discrepancy between Form GSTIN and Certificate.", styles["td"])],
    ]
    story.append(make_table(freq_rows, [usable_w * 0.06, usable_w * 0.30, usable_w * 0.07, usable_w * 0.08, usable_w * 0.10, usable_w * 0.39]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<b>Plain-English Operational Takeaway:</b> Over half (<b>57.7%</b>) of all onboarding failures come from just two checks: "
            "<b>annual turnover over-declaration against bank inflows</b> and <b>incomplete KYC uploads (led by unattached cancelled cheques)</b>. "
            "Automating these checks at intake eliminates the highest-volume bottleneck before human credit underwriting begins.",
            styles["body"],
        )
    )

    # =========================================================================
    # PAGE 3 — VALIDATION AUDIT, RELIABILITY, LIMITATIONS & RESPONSIBLE AI
    # =========================================================================
    story.append(PageBreak())
    story.append(Paragraph("PAGE 3 — VALIDATION AUDIT, RELIABILITY, LIMITATIONS &amp; RESPONSIBLE AI VERDICT", styles["page_banner"]))
    story.append(HRFlowable(width="100%", thickness=0.8, color=BLACK, spaceBefore=0, spaceAfter=5))

    story.append(Paragraph("5. Validation Audit (30 Cases) &amp; 10-Run Reliability Proof", styles["h1"]))
    story.append(
        Paragraph(
            "Using <i>src/evaluate_benchmark.py</i>, we compared every extracted figure (annual turnover, loan amount, loan tenure, GSTIN, "
            "and registration ID) across the first <b>30 packets (APP_001–APP_030)</b> against <i>data/ground_truth_manifest.json</i>, scoring "
            "each packet as <i>Correct</i>, <i>Partly Correct</i>, <i>Wrong</i>, or <i>Unverifiable</i> (archived in <i>outputs/scored_30_cases.csv</i>):",
            styles["body"],
        )
    )
    for b in [
        "• <b>30-Case Audit Progression:</b> The initial <i>v1.0</i> baseline scored <b>18/30 Correct (60.0%)</b>, 11 Partly Correct, and <b>1 Wrong</b> "
        "(coercing <i>APP_018</i>'s absent tenure to <i>0</i>). Adding negative constraints in <i>v1.1</i> eliminated the distortion "
        "(<b>19/30 Correct = 63.33%</b>, 0 Wrong). Separating form vs. attachment checks in <i>v1.2</i> achieved <b>30/30 Correct (100.0%)</b>, "
        "preserving <i>APP_018</i>'s absent tenure as <i>null</i> and marking that pair <i>UNVERIFIABLE_MISSING_DATA</i>.",
        "• <b>10-Run Reliability on Case #01 (APP_001):</b> Combining <b>8 consecutive local v1.2 runs</b> (0.277 ms avg, identical SHA-256 "
        "<i>b3dbb0f9...8a97</i>) with <b>Live ChatGPT Run 3 (5.74 s)</b> and <b>Live DeepSeek-R1 Run 4 (4.25 s)</b> produced <b>10/10 (100%)</b> "
        "schema-valid JSON outputs, 5/5 <i>MATCH</i> checks, zero hallucinations, and 10/10 <i>PENDING_OFFICER_SIGN_OFF</i> compliance.",
    ]:
        story.append(Paragraph(b, styles["bullet"]))

    story.append(Paragraph("6. Productivity Impact, Prompt Iterations &amp; Known Limitations", styles["h1"]))
    iter_rows = [
        [Paragraph("Iteration", styles["th"]), Paragraph("Single-Variable Prompt Change", styles["th"]), Paragraph("Failure Fixed / Outcome", styles["th"]), Paragraph("30-Case Score", styles["th_center"])],
        [Paragraph("<b>v1.0 Baseline</b>", styles["td"]), Paragraph("Flat JSON schema, no negative constraint", styles["td"]), Paragraph("Coerced absent tenure (APP_018) to 0; missed bank/mandate/ID checks", styles["td"]), Paragraph("18/30 (60.0%)", styles["td_center"])],
        [Paragraph("<b>v1.0 &rarr; v1.1</b>", styles["td"]), Paragraph("Added negative constraint (emit null)", styles["td"]), Paragraph("Eliminated 0-coercion hallucination (Wrong dropped from 1 to 0)", styles["td"]), Paragraph("19/30 (63.33%)", styles["td_center"])],
        [Paragraph("<b>v1.1 &rarr; v1.2</b>", styles["td"]), Paragraph("Split main_form vs attachments + 5 checks", styles["td"]), Paragraph("Detected all turnover, loan, tenure, GSTIN &amp; Udyam ID mismatches", styles["td"]), Paragraph("<b>30/30 (100%)</b>", styles["td_center"])],
    ]
    story.append(make_table(iter_rows, [usable_w * 0.16, usable_w * 0.30, usable_w * 0.39, usable_w * 0.15]))
    story.append(Spacer(1, 4))
    story.append(
        Paragraph(
            "<b>Productivity &amp; Quality Impact (500 Packets/Month):</b> Manual officer triage takes ~12–15 minutes per packet "
            "(100–125 officer hours/month, baseline rubric quality <b>2.5/5</b>). With our <i>v1.2</i> pipeline automating fact extraction, "
            "discrepancy math, and note formatting (21.95 ms for 50 packets locally; 4.25–13.4 s live LLM), human review drops to ~3 minutes/packet "
            "(~25 officer hours/month, post-iteration rubric <b>4.8/5</b>) — a <b>75–80% time reduction</b>.",
            styles["body"],
        )
    )
    story.append(
        Paragraph(
            "<b>Honest Technical Limitations:</b> (1) <i>LLM Risk-Label Subjectivity:</i> On <i>APP_003</i>, ChatGPT rated risk <i>HIGH</i> while "
            "DeepSeek-R1 rated <i>MEDIUM</i>; our hybrid pipeline solves this by computing <i>risk_rating</i> deterministically in Python Stage 4. "
            "(2) <i>Scanned PDFs in Production:</i> This case study evaluates clean structured packets; real PaySphere rollout will require adding a "
            "<b>Stage 0 OCR layout parser</b> for scanned Indian bank statements and GST certificates prior to Stage 1 ingestion.",
            styles["body"],
        )
    )

    story.append(Paragraph("7. Responsible AI Governance, Go/No-Go Verdict &amp; Mandatory AI-Use Disclosure", styles["h1"]))
    for item in [
        "• <b>Data Privacy &amp; Secrets Hygiene:</b> All 50 packets use strictly synthetic <i>faker</i> entities (<i>@example.invalid</i>, "
        "<i>+91-90000-*</i>, <i>29SYNTH*</i>) with zero real PII, PAN, Aadhaar, or committed secrets. Stage 1 strips applicant contact metadata "
        "into <i>[REDACTED_*]</i> tokens prior to external inference.",
        "• <b>Bias Prevention &amp; Live Auditability:</b> Cross-document decisions rely strictly on objective arithmetic variances rather than "
        "merchant locality or trade name. During live viva (<i>python3 src/viva_demo.py</i>), examiners can test custom INR tolerances on the spot "
        "while GSTIN, Udyam ID, and tenure remain strictly zero-tolerance.",
        "• <b>Human-in-the-Loop (HITL) Governance:</b> Under RBI Digital Lending accountability, AI cannot auto-approve or auto-reject credit. "
        "Stage 4 enforces <i>approval_status: \"PENDING_OFFICER_SIGN_OFF\"</i> (50/50 locked), ensuring clerical discrepancies (like <i>APP_004</i>'s "
        "transposed registration digits) trigger human verification rather than automated rejection.",
        "• <b>Deployment Verdict: CONDITIONAL GO</b> for <b>Pilot Shadow Mode</b> (requiring Zero-Data-Retention API or private VPC hosting, Stage 0 OCR, "
        "and mandatory officer sign-off); <b>NO-GO</b> for autonomous AI credit approval or rejection.",
        "• <b>Mandatory AI-Use Disclosure:</b> This project used <b>Antigravity AI Agent (Gemini)</b> for Python pipeline scaffolding, <i>faker</i> dataset "
        "automation, interactive viva demo scripting (<i>src/viva_demo.py</i>), documentation structuring, and PDF compilation; <b>ChatGPT (OpenAI Free Tier "
        "Auto)</b> for Live Browser Runs 1 &amp; 3; and <b>DeepSeek-R1 (DeepThink)</b> for Live Browser Runs 2 &amp; 4. All 50 bulk evaluations, 30-case scores, "
        "and statistical aggregations were computed deterministically in Python, and full-resolution screenshots are archived in <i>evidence/screenshots/</i>.",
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
