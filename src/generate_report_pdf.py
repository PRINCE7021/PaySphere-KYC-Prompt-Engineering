"""Generate a strictly monochrome 2-3 page PDF report for Case Study No. 67 (Variant B).

Uses ReportLab with strictly black ink (#000000), white table backgrounds (#FFFFFF),
and thin black borders (0.5pt) to satisfy strict academic monochrome print rules.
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
    Paragraph,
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
    """Create crisp monochrome black typography styles."""
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleMono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=12.5,
            leading=15,
            textColor=BLACK,
            alignment=TA_CENTER,
            spaceAfter=2,
        ),
        "subtitle": ParagraphStyle(
            "SubtitleMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=BLACK,
            alignment=TA_CENTER,
            spaceAfter=4,
        ),
        "h1": ParagraphStyle(
            "H1Mono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=12.5,
            textColor=BLACK,
            spaceBefore=6,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "BodyMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.4,
            leading=11.0,
            textColor=BLACK,
            alignment=TA_JUSTIFY,
            spaceAfter=3.5,
        ),
        "bullet": ParagraphStyle(
            "BulletMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.3,
            leading=10.8,
            textColor=BLACK,
            leftIndent=10,
            firstLineIndent=-7,
            spaceAfter=2.2,
        ),
        "th": ParagraphStyle(
            "THMono",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7.8,
            leading=9.6,
            textColor=BLACK,
            alignment=TA_LEFT,
        ),
        "td": ParagraphStyle(
            "TDMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.7,
            leading=9.6,
            textColor=BLACK,
            alignment=TA_LEFT,
        ),
        "td_center": ParagraphStyle(
            "TDCenterMono",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=7.7,
            leading=9.6,
            textColor=BLACK,
            alignment=TA_CENTER,
        ),
        "mono_box": ParagraphStyle(
            "MonoBox",
            parent=base["Normal"],
            fontName="Courier",
            fontSize=7.4,
            leading=9.5,
            textColor=BLACK,
            alignment=TA_LEFT,
        ),
    }


def make_table(rows: list[list[Paragraph]], col_widths: list[float]) -> Table:
    """Create a monochrome white-background table with thin black gridlines."""
    tbl = Table(rows, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), WHITE),
                ("TEXTCOLOR", (0, 0), (-1, -1), BLACK),
                ("GRID", (0, 0), (-1, -1), 0.5, BLACK),
                ("BOX", (0, 0), (-1, -1), 0.8, BLACK),
                ("LINEBELOW", (0, 0), (-1, 0), 0.9, BLACK),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 2.8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.8),
            ]
        )
    )
    return tbl


def add_page_number(canvas, doc) -> None:
    """Draw monochrome footer with student ID and page count."""
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(BLACK)
    canvas.drawString(14 * mm, 9 * mm, "PaySphere Case Study No. 67 (Variant B) — Prince Singh (150096725168)")
    canvas.drawRightString(A4[0] - 14 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def generate_pdf() -> int:
    """Build the 3-page monochrome PDF report and return its exact page count."""
    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    styles = build_styles()

    doc = SimpleDocTemplate(
        str(PDF_PATH),
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=14 * mm,
        title="PaySphere KYC & Loan Document Summary Assistant — Case Study No. 67 (Variant B)",
        author="Prince Singh (150096725168)",
    )
    usable_w = A4[0] - 28 * mm

    story = []

    # Header Block
    story.append(Paragraph("PaySphere (Bengaluru) — KYC &amp; Loan Document Summary Assistant", styles["title"]))
    story.append(
        Paragraph(
            "<b>Student:</b> Prince Singh &nbsp;|&nbsp; <b>Roll No:</b> 150096725168 &nbsp;|&nbsp; "
            "<b>Institution:</b> ITM Skills University<br/>"
            "<b>Course:</b> B.Tech CSE (2025–29) — AI and Prompt Engineering (Sem II) &nbsp;|&nbsp; "
            "<b>Case Study No. 67 (Variant B)</b>",
            styles["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=0.9, color=BLACK, spaceBefore=2, spaceAfter=5))

    # Section 1: Problem Statement & Design Decisions
    story.append(Paragraph("1. Executive Summary &amp; Architecture Design Decisions", styles["h1"]))
    story.append(
        Paragraph(
            "PaySphere processes ~500 merchant loan onboarding applications per month in Bengaluru. Manual inspection "
            "of multi-document packets causes inconsistent officer notes, delays from missing KYC items, and undetected "
            "figure discrepancies between the Main Application Form and supporting attachments (GST Certificate, Bank "
            "Statement Summary &amp; NACH Mandate, and Business Registration Document). To address this safely, we built a "
            "<b>4-stage chained prompt pipeline</b> (<i>src/pipeline.py</i>) with strict JSON interface contracts and "
            "programmatic validation gates after every stage:",
            styles["body"],
        )
    )
    for b in [
        "• <b>Stage 1 (PII Scrubbing Boundary):</b> Deterministically masks owner names, emails, phones, and tax references "
        "into <i>[REDACTED_*]</i> tokens before any external LLM sees the packet (Gate 1 blocks unredacted PII patterns).",
        "• <b>Stage 2 (Separated Extraction):</b> Extracts <i>main_form</i> vs. <i>attachments</i> into distinct JSON "
        "namespaces using prompt <i>v1.2</i>; negative constraints enforce <i>null</i> on absent fields (Gate 2 rejects non-numeric/0 coercion).",
        "• <b>Stage 3 (Completeness &amp; Cross-Document Audit):</b> Evaluates 9 mandatory KYC items and computes exact INR, %, "
        "and month variances across 5 pairs: annual turnover, loan amount, loan tenure, GSTIN, and registration ID (Gate 3).",
        "• <b>Stage 4 (Officer Brief &amp; Hard HITL Lock):</b> Drafts a factual review note locked at "
        "<i>approval_status: \"PENDING_OFFICER_SIGN_OFF\"</i>; Gate 4 programmatically halts any <i>AUTO_APPROVED</i> or <i>AUTO_REJECTED</i> output.",
    ]:
        story.append(Paragraph(b, styles["bullet"]))

    # Section 2: Problem Canvas & 4-Stage Workflow
    story.append(Paragraph("2. Problem Canvas &amp; Four-Stage Workflow Summary", styles["h1"]))
    canvas_rows = [
        [Paragraph("Dimension", styles["th"]), Paragraph("PaySphere Bengaluru Specification (Variant B)", styles["th"])],
        [Paragraph("<b>User &amp; Scale</b>", styles["td"]), Paragraph("Bengaluru KYC &amp; Credit Officers reviewing 500 merchant onboarding packets/month.", styles["td"])],
        [Paragraph("<b>Input &amp; Docs</b>", styles["td"]), Paragraph("50 strictly synthetic Faker packets: Main Form + GST Certificate + Bank Statement/Mandate + Business Reg Doc.", styles["td"])],
        [Paragraph("<b>Output</b>", styles["td"]), Paragraph("Stage-gated JSON (<i>all_50_summaries.json</i>), failure report CSV, and 50 locked officer review notes.", styles["td"])],
        [Paragraph("<b>Pain Point</b>", styles["td"]), Paragraph("Ad-hoc manual summaries, missing KYC delays, silent turnover/loan/tenure/ID drift across attachments.", styles["td"])],
        [Paragraph("<b>Success Metric</b>", styles["td"]), Paragraph("100% mismatch flagging across all 5 pairs, 100% schema stability, 0 AI auto-decisions.", styles["td"])],
        [Paragraph("<b>Key Risks</b>", styles["td"]), Paragraph("PII leaks to cloud LLMs, null-to-0 hallucinations (v1.0), 2-digit ID transpositions, officer automation bias.", styles["td"])],
    ]
    story.append(make_table(canvas_rows, [usable_w * 0.22, usable_w * 0.78]))
    story.append(Spacer(1, 3))
    story.append(
        Paragraph(
            "<b>Workflow Flow (docs/01_problem_canvas_and_workflow.md):</b> "
            "<i>Start ([...]) &rarr; Stage 1 PII Scrub [...] &rarr; Gate 1 Zero PII {...} &rarr; Stage 2 Form/Attachment JSON [...] "
            "&rarr; Gate 2 Schema/Null {...} &rarr; Stage 3 Cross-Doc Checks [...] &rarr; Gate 3 Variance {...} &rarr; "
            "Stage 4 Summary [...] &rarr; Gate 4 HITL Lock {...} &rarr; Human Officer Sign-Off [[...]] &rarr; End ([...])</i>.",
            styles["mono_box"],
        )
    )

    # Section 3: Measured Results (50-case run & Business Question)
    story.append(Paragraph("3. Measured Results: 50-Case Run &amp; Core Business Question", styles["h1"]))
    story.append(
        Paragraph(
            "Executing <i>src/pipeline.py (v1.2)</i> across all 50 synthetic applications (32 clean = 64.0%, 18 defective = 36.0% "
            "with 26 total check failures) completed in <b>21.95 ms</b> (~0.44 ms/packet) with <b>50/50</b> locked at "
            "<i>PENDING_OFFICER_SIGN_OFF</i>. Answering the business question — <b>\"Which onboarding checks fail most often?\"</b>:",
            styles["body"],
        )
    )
    freq_rows = [
        [
            Paragraph("Rank", styles["th"]),
            Paragraph("Onboarding Check Category", styles["th"]),
            Paragraph("Failed Packets", styles["th"]),
            Paragraph("% of 50", styles["th"]),
            Paragraph("Share of 26 Failures", styles["th"]),
            Paragraph("Observed Discrepancy Pattern", styles["th"]),
        ],
        [Paragraph("1", styles["td_center"]), Paragraph("Annual Turnover Mismatch (Form vs Bank)", styles["td"]), Paragraph("9", styles["td_center"]), Paragraph("18.0%", styles["td_center"]), Paragraph("34.6%", styles["td_center"]), Paragraph("Declared turnover +22% to +40% above 12M verified bank credits", styles["td"])],
        [Paragraph("2", styles["td_center"]), Paragraph("Missing Mandatory KYC / Form Fields", styles["td"]), Paragraph("6", styles["td_center"]), Paragraph("12.0%", styles["td_center"]), Paragraph("23.1%", styles["td_center"]), Paragraph("Cancelled cheque (3), address proof (2), BO (1), tenure/turnover (2)", styles["td"])],
        [Paragraph("3", styles["td_center"]), Paragraph("Loan Amount Mismatch (Form vs Mandate)", styles["td"]), Paragraph("4", styles["td_center"]), Paragraph("8.0%", styles["td_center"]), Paragraph("15.4%", styles["td_center"]), Paragraph("NACH mandate differs by INR 200,000–400,000 from Main Form", styles["td"])],
        [Paragraph("4", styles["td_center"]), Paragraph("Loan Tenure Mismatch (Form vs Mandate)", styles["td"]), Paragraph("3", styles["td_center"]), Paragraph("6.0%", styles["td_center"]), Paragraph("11.5%", styles["td_center"]), Paragraph("Mandate tenure differs by 12–18 months from Main Form", styles["td"])],
        [Paragraph("5", styles["td_center"]), Paragraph("Business Reg ID Mismatch (Form vs Reg Doc)", styles["td"]), Paragraph("2", styles["td_center"]), Paragraph("4.0%", styles["td_center"]), Paragraph("7.7%", styles["td_center"]), Paragraph("2-digit transpositions (e.g. UDYAM-...-1068 vs 1086)", styles["td"])],
        [Paragraph("6", styles["td_center"]), Paragraph("GSTIN Mismatch (Form vs GST Certificate)", styles["td"]), Paragraph("2", styles["td_center"]), Paragraph("4.0%", styles["td_center"]), Paragraph("7.7%", styles["td_center"]), Paragraph("Trailing 2-character mismatch between Form and Certificate", styles["td"])],
    ]
    story.append(make_table(freq_rows, [usable_w * 0.06, usable_w * 0.28, usable_w * 0.10, usable_w * 0.08, usable_w * 0.13, usable_w * 0.35]))

    # Section 4: 30-Case Scored Audit & 10-Run Reliability
    story.append(Paragraph("4. 30-Case Scored Audit &amp; 10-Run Reliability Verification", styles["h1"]))
    story.append(
        Paragraph(
            "• <b>30-Case Audit (APP_001–APP_030 against ground truth):</b> <i>v1.0</i> scored <b>18/30 Correct (60.0%)</b>, "
            "11 Partly Correct, and 1 Wrong (<i>APP_018</i> coerced absent tenure to <i>0</i>). <i>v1.1</i> reached "
            "<b>19/30 Correct (63.33%)</b>, 11 Partly Correct, 0 Wrong. Production <i>v1.2</i> achieved <b>30/30 Correct (100.0%)</b>, "
            "0 Partly Correct, 0 Wrong, accurately marking <i>APP_018</i>'s absent source tenure as <i>null</i> and "
            "<i>UNVERIFIABLE_MISSING_DATA</i>.<br/>"
            "• <b>10-Run Reliability on Case #01 (APP_001):</b> Combining 8 local <i>v1.2</i> pipeline runs (0.277 ms avg, "
            "identical SHA-256 <i>b3dbb0f9...8a97</i>), Live ChatGPT Run 3 (5.74 s), and Live DeepSeek-R1 Run 4 (4.25 s) "
            "yielded <b>10/10 (100%)</b> valid JSON outputs, 5/5 <i>MATCH</i> checks, 0 hallucinations, and strict HITL lock.",
            styles["body"],
        )
    )

    # Section 5: Live Multi-Model Tool Comparison
    story.append(Paragraph("5. Fast Model vs. Reasoning Model Comparison (Live Browser Evidence)", styles["h1"]))
    story.append(
        Paragraph(
            "Both models were evaluated live in the built-in browser (persistent chat history enabled, Stage 1 PII-scrubbed "
            "inputs only) on 3 tricky mismatch packets (<i>APP_002, APP_003, APP_004</i>) and Case #01 (<i>APP_001</i>):",
            styles["body"],
        )
    )
    cmp_rows = [
        [Paragraph("Criterion", styles["th"]), Paragraph("Fast Model: ChatGPT (Auto, Think OFF)", styles["th"]), Paragraph("Reasoning Model: DeepSeek-R1 (DeepThink ON)", styles["th"])],
        [Paragraph("<b>Accuracy</b>", styles["td"]), Paragraph("100% check accuracy (15/15 cross-checks on 3 cases; 5/5 on APP_001). Caught 1068/1086 transposition.", styles["td"]), Paragraph("100% check accuracy (15/15 cross-checks on 3 cases; 5/5 on APP_001). Step-by-step reasoning trace.", styles["td"])],
        [Paragraph("<b>Measured Speed</b>", styles["td"]), Paragraph("<b>Run 1 (3 cases): 13.4 s</b> (1.9x faster) | <b>Run 3 (APP_001): 5.74 s</b>", styles["td"]), Paragraph("<b>Run 2 (3 cases): 25.39 s</b> (Thought 10s) | <b>Run 4 (APP_001): 4.25 s</b> (Thought 1s)", styles["td"])],
        [Paragraph("<b>Context &amp; Cost</b>", styles["td"]), Paragraph("~32K–128K context; low token cost without reasoning-token multiplier.", styles["td"]), Paragraph("~64K–128K context; higher output token latency/cost when DeepThink runs long.", styles["td"])],
        [Paragraph("<b>Privacy</b>", styles["td"]), Paragraph("External cloud inference; requires Stage 1 scrubbing (ZDR API for prod).", styles["td"]), Paragraph("External cloud UI; open-weights R1 enables self-hosted VPC deployment.", styles["td"])],
        [Paragraph("<b>Integration</b>", styles["td"]), Paragraph("Strict JSON; APP_003: HIGH risk (2 mandate discrepancies).", styles["td"]), Paragraph("Strict JSON; APP_003: MEDIUM risk (complete KYC).", styles["td"])],
    ]
    story.append(make_table(cmp_rows, [usable_w * 0.15, usable_w * 0.425, usable_w * 0.425]))
    story.append(Spacer(1, 2.5))
    story.append(
        Paragraph(
            "<b>Final Architecture Selection:</b> Hybrid deterministic Python (Gates 1–4 &amp; variance math) + Fast LLM extraction "
            "(1.9x faster on multi-packet batches with equal 100% accuracy), escalating only ambiguous edge cases to Reasoning R1. "
            "Full-resolution screenshots of the live ChatGPT and DeepSeek prompts and JSON outputs are archived in <i>evidence/screenshots/</i>.",
            styles["body"],
        )
    )

    # Section 6: Productivity, Prompt Iterations & Limitations
    story.append(Paragraph("6. Productivity Gains, Prompt Iterations &amp; Known Limitations", styles["h1"]))
    iter_rows = [
        [Paragraph("Iteration", styles["th"]), Paragraph("Single-Variable Change", styles["th"]), Paragraph("Failure Fixed / Outcome", styles["th"]), Paragraph("30-Case Score", styles["th"])],
        [Paragraph("v1.0 Baseline", styles["td"]), Paragraph("Flat schema, no negative constraint", styles["td"]), Paragraph("Coerced null tenure (APP_018) to 0; missed attachment pairs", styles["td"]), Paragraph("18/30 (60.0%)", styles["td_center"])],
        [Paragraph("v1.0 &rarr; v1.1", styles["td"]), Paragraph("Added negative constraint (output null)", styles["td"]), Paragraph("Eliminated null-to-0 hallucination (Wrong: 1 &rarr; 0)", styles["td"]), Paragraph("19/30 (63.3%)", styles["td_center"])],
        [Paragraph("v1.1 &rarr; v1.2", styles["td"]), Paragraph("Split main_form vs attachments + 5 checks", styles["td"]), Paragraph("Detected all turnover, loan, tenure, GSTIN &amp; reg ID mismatches", styles["td"]), Paragraph("30/30 (100%)", styles["td_center"])],
    ]
    story.append(make_table(iter_rows, [usable_w * 0.16, usable_w * 0.30, usable_w * 0.39, usable_w * 0.15]))
    story.append(Spacer(1, 2.5))
    story.append(
        Paragraph(
            "<b>Productivity &amp; Limitations:</b> For 500 packets/month, manual triage (~12–15 min/packet, 100–125 hrs/month, "
            "rubric 2.5/5) drops to AI-assisted verification (~3 min/packet, ~25 hrs/month, rubric 4.8/5 — a <b>~75–80% time saving</b>). "
            "Limitations include LLM subjective risk drift (<i>HIGH</i> vs <i>MEDIUM</i> on <i>APP_003</i>, solved via deterministic "
            "Python thresholds) and the need for Stage 0 OCR preprocessing before ingesting scanned Indian bank statements.",
            styles["body"],
        )
    )

    # Section 7: Responsible AI Go/No-Go & Mandatory Disclosure
    story.append(Paragraph("7. Responsible AI Verdict &amp; Mandatory AI-Use Disclosure", styles["h1"]))
    story.append(
        Paragraph(
            "• <b>Bias, Privacy &amp; Oversight (Human-in-the-Loop):</b> Zero real PII, Aadhaar/PAN, or secrets are stored or transmitted; "
            "deterministic arithmetic checks prevent demographic or locality bias across Bengaluru hubs. Human-in-the-Loop (HITL) "
            "is mandatory under RBI digital lending accountability: Stage 4 locks every case to <i>PENDING_OFFICER_SIGN_OFF</i>.<br/>"
            "• <b>Deployment Verdict: CONDITIONAL GO</b> for Pilot Shadow Mode (with mandatory Stage 1 PII scrubbing, VPC/ZDR inference, "
            "and human officer sign-off); <b>NO-GO</b> for autonomous AI credit approval or rejection.<br/>"
            "• <b>Mandatory AI-Use Disclosure:</b> This study utilized <b>Antigravity AI Agent (Gemini)</b> for Python pipeline scaffolding, "
            "Faker dataset automation, documentation formatting, and PDF generation; <b>ChatGPT (OpenAI Free Tier)</b> for Live Runs 1 &amp; 3; "
            "and <b>DeepSeek-R1 (DeepThink)</b> for Live Runs 2 &amp; 4. All 50-case outputs and metrics were computed locally in Python.",
            styles["body"],
        )
    )

    doc.build(story, onFirstPage=add_page_number, onLaterPages=add_page_number)
    reader = PdfReader(str(PDF_PATH))
    page_count = len(reader.pages)
    print(f"Generated {PDF_PATH} -> {page_count} page(s)")
    return page_count


if __name__ == "__main__":
    pages = generate_pdf()
    if not (2 <= pages <= 3):
        raise SystemExit(f"ERROR: Page count {pages} violates strict 2-3 page constraint!")
