"""Generate the 16-slide Flarre Workflow Assurance presentation with python-pptx.

The deck uses a restrained white/black/charcoal system, one steel-blue accent,
real product screenshots, and no template clip art. Run from any directory:
    python presentation/build_deck.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "presentation" / "assets"
OUTPUT = ROOT / "presentation" / "Flarre_Workflow_Assurance_Presentation.pptx"

FONT = "Aptos"
INK = RGBColor(0x15, 0x17, 0x1A)
CHARCOAL = RGBColor(0x34, 0x39, 0x40)
GRAY = RGBColor(0x64, 0x6B, 0x76)
MID = RGBColor(0x98, 0xA2, 0xAE)
LINE = RGBColor(0xE3, 0xE6, 0xEA)
LINE_SOFT = RGBColor(0xEE, 0xF0, 0xF3)
SOFT = RGBColor(0xF7, 0xF8, 0xFA)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ACCENT = RGBColor(0x1F, 0x4E, 0x79)
ACCENT_SOFT = RGBColor(0xEE, 0xF3, 0xF8)
DARK_PANEL_TEXT = RGBColor(0xE7, 0xEB, 0xF0)
DARK_PANEL_MUTED = RGBColor(0x9A, 0xA7, 0xB5)
DARK_LINE = RGBColor(0x35, 0x3B, 0x42)

SLIDE_W = 13.333
SLIDE_H = 7.5
M = 0.7
CW = SLIDE_W - 2 * M
TOTAL_SLIDES = 16


# ---------------------------------------------------------------------------
# Primitive helpers
# ---------------------------------------------------------------------------


def _style_run(run, *, size=12, color=INK, bold=False, italic=False, font=FONT, spc=None):
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    if spc is not None:
        run._r.get_or_add_rPr().set("spc", str(int(spc)))


def add_text(
    slide,
    x,
    y,
    w,
    h,
    text,
    *,
    size=12,
    color=INK,
    bold=False,
    italic=False,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing=1.05,
    spc=None,
    font=FONT,
):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = anchor
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    run = paragraph.add_run()
    run.text = text
    _style_run(run, size=size, color=color, bold=bold, italic=italic, font=font, spc=spc)
    return box


def add_runs(
    slide,
    x,
    y,
    w,
    h,
    runs,
    *,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
    line_spacing=1.05,
):
    """Add a textbox containing styled runs. runs: list of (text, style_dict)."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = anchor
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    paragraph.line_spacing = line_spacing
    for text, style in runs:
        run = paragraph.add_run()
        run.text = text
        _style_run(run, **style)
    return box


def add_bullets(
    slide,
    x,
    y,
    w,
    h,
    items,
    *,
    size=11,
    color=CHARCOAL,
    accent=ACCENT,
    space_after=6,
    line_spacing=1.08,
):
    """Bulleted list with hanging indent. Items are str or (bold_lead, rest)."""
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.line_spacing = line_spacing
        paragraph.space_after = Pt(space_after)
        p_pr = paragraph._p.get_or_add_pPr()
        p_pr.set("marL", str(int(Inches(0.19))))
        p_pr.set("indent", str(int(-Inches(0.19))))
        dot = paragraph.add_run()
        dot.text = "•  "
        _style_run(dot, size=size, color=accent, bold=True)
        if isinstance(item, tuple):
            lead, rest = item
            r1 = paragraph.add_run()
            r1.text = lead
            _style_run(r1, size=size, color=INK, bold=True)
            r2 = paragraph.add_run()
            r2.text = rest
            _style_run(r2, size=size, color=color, bold=False)
        else:
            run = paragraph.add_run()
            run.text = item
            _style_run(run, size=size, color=color, bold=False)
    return box


def add_rect(slide, x, y, w, h, *, fill=None, line=None, line_width=0.75, shape=MSO_SHAPE.RECTANGLE, radius=None):
    shape_obj = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    shape_obj.shadow.inherit = False
    if fill is None:
        shape_obj.fill.background()
    else:
        shape_obj.fill.solid()
        shape_obj.fill.fore_color.rgb = fill
    if line is None:
        shape_obj.line.fill.background()
    else:
        shape_obj.line.color.rgb = line
        shape_obj.line.width = Pt(line_width)
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shape_obj.adjustments[0] = radius
        except Exception:
            pass
    shape_obj.text_frame.text = ""
    return shape_obj


def add_line(slide, x1, y1, x2, y2, *, color=LINE, width=0.75, dash=None):
    connector = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    connector.line.color.rgb = color
    connector.line.width = Pt(width)
    if dash is not None:
        connector.line.dash_style = dash
    return connector


def add_picture_fit(slide, image_path, x, y, w, h, *, border=True, align="center"):
    with Image.open(image_path) as img:
        iw, ih = img.size
    aspect = iw / ih
    target = w / h
    if aspect > target:
        pw = w
        ph = w / aspect
    else:
        ph = h
        pw = h * aspect
    if align == "left":
        px = x
    elif align == "right":
        px = x + w - pw
    else:
        px = x + (w - pw) / 2
    py = y + (h - ph) / 2
    picture = slide.shapes.add_picture(str(image_path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        add_rect(slide, px, py, pw, ph, fill=None, line=LINE, line_width=0.75)
    return picture, (px, py, pw, ph)


# ---------------------------------------------------------------------------
# Slide scaffolding
# ---------------------------------------------------------------------------


def base_slide(prs, kicker, title, *, subtitle=None, title_size=28, kicker_color=ACCENT):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_text(slide, M, 0.42, CW, 0.22, kicker.upper(), size=9, color=kicker_color, bold=True, spc=120)
    add_text(slide, M, 0.70, CW, 0.62, title, size=title_size, color=INK, bold=True, line_spacing=1.0)
    if subtitle:
        add_text(slide, M, 1.34, CW, 0.34, subtitle, size=12, color=GRAY, line_spacing=1.05)
    return slide


def add_footer(slide, number):
    add_line(slide, M, 7.08, SLIDE_W - M, 7.08, color=LINE, width=0.75)
    add_text(slide, M, 7.17, 8.5, 0.2, "Flarre Workflow Assurance  ·  Concept prototype  ·  Synthetic data", size=8, color=MID)
    add_text(
        slide, SLIDE_W - M - 1.2, 7.17, 1.2, 0.2, f"{number:02d} / {TOTAL_SLIDES:02d}", size=8, color=MID, bold=True, align=PP_ALIGN.RIGHT
    )


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_table(slide, x, y, w, col_fracs, headers, rows, row_heights, *, header_h=0.36, font_size=10.3, header_size=8.3, bold_first=True):
    col_ws = [w * frac for frac in col_fracs]
    xs = [x]
    for cw in col_ws[:-1]:
        xs.append(xs[-1] + cw)
    # Header
    for col_x, col_w, header in zip(xs, col_ws, headers):
        add_text(slide, col_x + 0.08, y + 0.05, col_w - 0.14, header_h - 0.08, header.upper(), size=header_size, color=GRAY, bold=True, spc=60, anchor=MSO_ANCHOR.MIDDLE)
    add_line(slide, x, y + header_h, x + w, y + header_h, color=INK, width=1.1)
    current_y = y + header_h
    for row_index, (row, row_h) in enumerate(zip(rows, row_heights)):
        for col_index, (col_x, col_w, value) in enumerate(zip(xs, col_ws, row)):
            if isinstance(value, list):
                add_runs(slide, col_x + 0.08, current_y + 0.07, col_w - 0.18, row_h - 0.1, value, anchor=MSO_ANCHOR.MIDDLE, line_spacing=1.04)
            else:
                add_text(
                    slide,
                    col_x + 0.08,
                    current_y + 0.07,
                    col_w - 0.18,
                    row_h - 0.1,
                    value,
                    size=font_size,
                    color=INK if (bold_first and col_index == 0) else CHARCOAL,
                    bold=bold_first and col_index == 0,
                    anchor=MSO_ANCHOR.MIDDLE,
                    line_spacing=1.04,
                )
        current_y += row_h
        add_line(slide, x, current_y, x + w, current_y, color=LINE, width=0.75)
    return current_y


# ---------------------------------------------------------------------------
# Slides
# ---------------------------------------------------------------------------


def slide_01_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    # Dark side panel
    panel_x = 8.55
    add_rect(slide, panel_x, 0, SLIDE_W - panel_x, SLIDE_H, fill=INK)
    add_text(slide, M, 0.72, 7.2, 0.25, "FLARRE AI ENGINEER INTERN HACKATHON  ·  2026", size=9, color=ACCENT, bold=True, spc=120)
    add_text(slide, M, 1.75, 7.3, 0.8, "Workflow", size=50, color=INK, bold=True, line_spacing=0.95)
    add_text(slide, M, 2.62, 7.3, 0.8, "Assurance", size=50, color=INK, bold=True, line_spacing=0.95)
    add_rect(slide, M, 3.82, 0.85, 0.055, fill=ACCENT)
    add_text(
        slide,
        M,
        4.12,
        6.95,
        1.0,
        "Know whether an AI claims workflow met its requirements, why it did not, and what is safe to do next.",
        size=19,
        color=CHARCOAL,
        line_spacing=1.12,
    )
    add_text(slide, M, 5.62, 7.2, 0.3, "Product and working prototype  ·  P&C insurance claims", size=11, color=INK, bold=True)
    add_text(slide, M, 5.98, 7.2, 0.3, "Live demo: https://flarre-workflow-assurance.vercel.app", size=10, color=ACCENT, bold=True)
    add_text(slide, M, 6.72, 7.2, 0.45, "Concept prototype. All claims, policies, documents and payouts are synthetic.\nRules are illustrative configuration, not legal or claims-handling advice.", size=8.5, color=GRAY, line_spacing=1.15)

    add_text(slide, panel_x + 0.55, 0.72, 3.6, 0.25, "THE CLAIM TRANSACTION", size=8.5, color=DARK_PANEL_MUTED, bold=True, spc=120)
    stats = [
        ("07", "workflow stages", "From claim intake to payout reconciliation"),
        ("08", "assurance checks", "Seven deterministic rules, one semantic check"),
        ("04", "demo scenarios", "Verified, missing evidence, conflict, broken controls"),
        ("00", "autonomous actions", "Every consequential step stays with a human"),
    ]
    y = 1.55
    for index, (number, label, detail) in enumerate(stats):
        add_text(slide, panel_x + 0.55, y, 1.2, 0.55, number, size=30, color=WHITE, bold=True, line_spacing=0.9)
        add_text(slide, panel_x + 1.78, y + 0.02, 2.55, 0.25, label.upper(), size=8.5, color=DARK_PANEL_MUTED, bold=True, spc=90)
        add_text(slide, panel_x + 1.78, y + 0.31, 2.35, 0.45, detail, size=9.5, color=DARK_PANEL_TEXT, line_spacing=1.08)
        y += 1.16
        if index < len(stats) - 1:
            add_line(slide, panel_x + 0.55, y - 0.22, SLIDE_W - 0.55, y - 0.22, color=DARK_LINE, width=0.75)
    add_text(slide, panel_x + 0.55, 6.72, 3.5, 0.45, "One claim. One timeline.\nOne evidence trail.", size=10, color=DARK_PANEL_TEXT, line_spacing=1.15)
    notes(slide, "Open with the promise, not the technology. This is a concept prototype for Flarre's domain. It is not a claim that Flarre already lacks this capability.")
    return slide


def slide_02_silent_failure(prs):
    slide = base_slide(prs, "The problem", "Every agent can succeed. The claim can still be wrong.")
    add_text(slide, M, 1.62, 5.2, 0.25, "A LOCALLY SUCCESSFUL WORKFLOW", size=8.5, color=GRAY, bold=True, spc=100)
    rows = [
        ("Claims Intake Agent", "Completed", False),
        ("Document Extraction Agent", "Completed", False),
        ("Policy Validation Agent", "Skipped: API timeout", True),
        ("Risk Assessment Agent", "Completed", False),
        ("Settlement Recommendation Agent", "Completed", False),
    ]
    y = 2.02
    for name, status, bad in rows:
        add_rect(slide, M, y, 5.35, 0.52, fill=WHITE, line=LINE)
        if bad:
            add_rect(slide, M, y, 0.055, 0.52, fill=ACCENT)
        add_text(slide, M + 0.2, y + 0.05, 2.7, 0.42, name, size=10.5, color=INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        add_text(slide, M + 5.35 - 1.9, y + 0.05, 1.7, 0.42, status, size=9.5, color=ACCENT if bad else GRAY, bold=bad, align=PP_ALIGN.RIGHT, anchor=MSO_ANCHOR.MIDDLE)
        y += 0.63
    add_text(slide, M, y + 0.05, 5.35, 0.5, "No agent raised an exception. The workflow still should not have proceeded.", size=10.5, color=GRAY, italic=True, line_spacing=1.1)

    add_text(slide, 6.55, 1.62, 6.0, 0.25, "WHAT THE BUSINESS SEES", size=8.5, color=GRAY, bold=True, spc=100)
    examples = [
        ("01", "A mandatory police report never arrived.", "The theft claim reached settlement anyway because every individual step returned success. (Scenario B)"),
        ("02", "Policy validation timed out and was skipped.", "Risk and settlement proceeded without confirmed coverage. (Scenario D)"),
        ("03", "$27,500 recommended against a $25,000 limit.", "No authorized human approved the payout; reconciliation held funds only after the fact. (Scenario D)"),
        ("04", "Two accounts of the same incident cannot both be true.", "The vehicle was parked and unattended, or a driver reversed into a bollard. Every deterministic check passed. (Scenario C)"),
    ]
    y = 2.02
    for number, headline, detail in examples:
        add_text(slide, 6.55, y + 0.02, 0.35, 0.25, number, size=9, color=ACCENT, bold=True)
        add_text(slide, 6.95, y, 5.6, 0.27, headline, size=11.5, color=INK, bold=True, line_spacing=1.02)
        add_text(slide, 6.95, y + 0.28, 5.6, 0.4, detail, size=10, color=GRAY, line_spacing=1.08)
        y += 0.86

    add_line(slide, M, 6.06, SLIDE_W - M, 6.06, color=LINE, width=0.75)
    add_text(
        slide,
        M,
        6.22,
        CW,
        0.55,
        "Observability records what ran. Evaluation scores outputs. Neither, by itself, establishes that the claim transaction met its requirements.",
        size=12.5,
        color=INK,
        bold=True,
        line_spacing=1.1,
    )
    add_footer(slide, 2)
    notes(slide, "The examples are synthetic scenarios from the working prototype. The category distinction is corroborated by public observability/evaluation guidance from LangSmith, Langfuse and MLflow.")
    return slide


def slide_03_claims_chain(prs):
    slide = base_slide(prs, "Why claims", "Claims decisions are chained. A missed control travels downstream.", title_size=25.5)
    stages = [
        ("Intake", None),
        ("Document\nextraction", "missing evidence"),
        ("Policy\nvalidation", "skipped"),
        ("Risk\nassessment", None),
        ("Settlement\nrecommendation", "above limit"),
        ("Human\nauthorization", "never recorded"),
        ("Reconciliation", "payout held"),
    ]
    x = M
    box_w = 1.51
    gap = 0.16
    y = 1.95
    for index, (label, marker) in enumerate(stages):
        bx = x + index * (box_w + gap)
        add_rect(slide, bx, y, box_w, 0.92, fill=WHITE if marker is None else ACCENT_SOFT, line=LINE)
        if marker:
            add_rect(slide, bx, y, box_w, 0.055, fill=ACCENT)
        add_text(slide, bx + 0.12, y + 0.16, box_w - 0.24, 0.62, label, size=10.5, color=INK, bold=True, line_spacing=1.0)
        if marker:
            add_text(slide, bx + 0.02, y + 1.03, box_w - 0.04, 0.3, marker.upper(), size=7.2, color=ACCENT, bold=True, spc=40, line_spacing=1.0)
        if index < len(stages) - 1:
            add_text(slide, bx + box_w - 0.005, y + 0.25, gap + 0.01, 0.35, "›", size=16, color=MID, bold=True, align=PP_ALIGN.CENTER)

    add_text(slide, M, 3.42, CW, 0.25, "ILLUSTRATIVE FAILURE POINTS FROM THE PROTOTYPE", size=8, color=GRAY, bold=True, spc=90)

    columns = [
        ("Evidence is scattered", "Documents, agent outputs, approvals and claims-core records live in different systems and formats. A trace of one agent rarely tells the whole claim story."),
        ("Success signals are local", "An extraction agent can succeed on an incomplete packet. A risk agent can succeed without a coverage result. Local status codes cannot see the missing control."),
        ("Accountability is cumulative", "Before releasing, holding or reworking a claim, a reviewer needs to see what happened, what evidence supports it, and what is safe to do next."),
    ]
    col_w = (CW - 0.8) / 3
    for index, (heading, body) in enumerate(columns):
        cx = M + index * (col_w + 0.4)
        add_line(slide, cx, 3.83, cx, 4.62, color=LINE, width=1.0)
        add_text(slide, cx + 0.18, 3.83, col_w - 0.18, 0.28, heading, size=12, color=INK, bold=True)
        add_text(slide, cx + 0.18, 4.18, col_w - 0.18, 0.85, body, size=10.5, color=CHARCOAL, line_spacing=1.12)

    add_rect(slide, M, 5.22, CW, 1.42, fill=SOFT, line=None)
    add_rect(slide, M, 5.22, 0.06, 1.42, fill=ACCENT)
    add_text(slide, M + 0.36, 5.4, 2.2, 0.25, "THE QUESTION THIS ANSWERS", size=8, color=ACCENT, bold=True, spc=90)
    add_text(
        slide,
        M + 0.36,
        5.73,
        CW - 0.7,
        0.7,
        "Did this claim workflow satisfy its defined requirements, and if not, where is the earliest evidenced failure?",
        size=20,
        color=INK,
        bold=True,
        line_spacing=1.05,
    )
    add_footer(slide, 3)
    notes(slide, "The workflow and controls are illustrative configuration for synthetic claims, not legal or claims-handling advice. The chain shows why verification must cross stages rather than inspect one agent.")
    return slide


def slide_04_product(prs):
    slide = base_slide(
        prs,
        "The product",
        "An assurance layer for the claim transaction.",
        subtitle="Know whether a workflow met its defined requirements, understand why it did not, and determine the next safe action.",
    )
    steps = [
        ("01", "Ingest", "Structured events from agents, tools, human approvers and core systems. Strict contract, idempotent by event ID."),
        ("02", "Reconstruct", "One timeline per claim. Source timestamps preserved. Late arrivals placed in the correct historical position."),
        ("03", "Verify", "Deterministic checks first. A semantic evaluator only where meaning is required. Missing data never becomes a pass."),
        ("04", "Intervene & record", "Evidence-linked findings, human review actions and a hash-chained audit trail. No autonomous claim action."),
    ]
    gap = 0.24
    card_w = (CW - 3 * gap) / 4
    for index, (number, heading, body) in enumerate(steps):
        cx = M + index * (card_w + gap)
        add_rect(slide, cx, 1.92, card_w, 2.08, fill=WHITE, line=LINE)
        add_rect(slide, cx, 1.92, card_w, 0.05, fill=INK if index < 3 else ACCENT)
        add_text(slide, cx + 0.22, 2.14, 0.5, 0.25, number, size=9, color=ACCENT, bold=True)
        add_text(slide, cx + 0.22, 2.46, card_w - 0.44, 0.32, heading, size=15, color=INK, bold=True)
        add_text(slide, cx + 0.22, 2.91, card_w - 0.44, 0.92, body, size=10.3, color=CHARCOAL, line_spacing=1.13)
        if index < 3:
            add_text(slide, cx + card_w + 0.02, 2.72, gap - 0.04, 0.3, "›", size=18, color=MID, bold=True, align=PP_ALIGN.CENTER)

    add_text(slide, M, 4.4, 5.7, 0.25, "WHAT IT IS", size=8.5, color=ACCENT, bold=True, spc=100)
    add_bullets(
        slide,
        M,
        4.75,
        5.7,
        1.9,
        [
            ("Outcome verification. ", "A claims-specific policy checks whether the transaction satisfied its requirements."),
            ("Independent of the executing agents. ", "An open event contract can take evidence from different stacks."),
            ("Decision support. ", "Evidence, attribution and next action for a responsible human reviewer."),
        ],
        size=10.8,
        accent=ACCENT,
        space_after=7,
    )
    add_rect(slide, 6.75, 4.32, 0.02, 2.35, fill=LINE)
    add_text(slide, 7.05, 4.4, 5.58, 0.25, "WHAT IT IS NOT", size=8.5, color=GRAY, bold=True, spc=100)
    add_bullets(
        slide,
        7.05,
        4.75,
        5.58,
        1.9,
        [
            ("Not a monitoring dashboard. ", "It does not stop at traces, charts or pass/fail scores."),
            ("Not an adjudicator. ", "It never approves, denies, prices or pays a claim."),
            ("Not a replacement. ", "It complements observability, orchestration, core claims systems and Flarre's Knowledge Graph."),
        ],
        size=10.8,
        accent=GRAY,
        space_after=7,
    )
    add_footer(slide, 4)
    notes(slide, "Four verbs: ingest, reconstruct, verify, intervene and record. The important boundary is on the right: not a dashboard, not an adjudicator, not a replacement for Flarre's existing capabilities.")
    return slide


def slide_05_scenarios(prs):
    slide = base_slide(
        prs,
        "Working prototype",
        "Four scenarios show four different failure shapes.",
        subtitle="Each run creates a new synthetic claim, emits the same structured events an external adapter would send, and evaluates policy v1.0.0.",
    )
    headers = ["Scenario", "What it tests", "Assurance result", "Finding and next action"]
    rows = [
        [
            [("A  ", {"size": 11, "color": ACCENT, "bold": True}), ("Clean collision claim", {"size": 10.5, "color": INK, "bold": True})],
            "All stages, documents, coverage, approval and reconciliation are valid.",
            "Verified\n8 of 8 checks pass",
            "No finding. The workflow counts as verified.",
        ],
        [
            [("B  ", {"size": 11, "color": ACCENT, "bold": True}), ("Missing police report", {"size": 10.5, "color": INK, "bold": True})],
            "Theft claim lacks mandatory evidence while every agent still reports success.",
            "Action required\n7 pass, 1 fail",
            "Missing document at extraction. Request missing evidence.",
        ],
        [
            [("C  ", {"size": 11, "color": ACCENT, "bold": True}), ("Conflicting incident accounts", {"size": 10.5, "color": INK, "bold": True})],
            "Deterministic controls all pass; two narratives cannot both be true.",
            "Action required\n7 pass, 1 semantic fail",
            "Route to human review. Resolving moves it to Closed with exceptions.",
        ],
        [
            [("D  ", {"size": 11, "color": ACCENT, "bold": True}), ("Broken approval and coverage controls", {"size": 10.5, "color": INK, "bold": True})],
            "Validation skipped, $27,500 above the $25,000 limit, no approval, payout held.",
            "Action required\n3 pass, 5 fail",
            "Hold transition, obtain authorization, reconcile payout.",
        ],
    ]
    end_y = add_table(slide, M, 1.95, CW, [0.21, 0.30, 0.20, 0.29], headers, rows, [0.85, 0.85, 0.94, 0.94], header_h=0.38, font_size=10.2)
    add_text(slide, M, end_y + 0.28, CW, 0.3, "Two more cases live only in the labelled evaluation set: invalid stage order (E) and semantic abstention on insufficient narrative evidence (F).", size=10, color=GRAY, italic=True)
    add_text(slide, M, end_y + 0.7, CW, 0.3, "Detection is not the same as correction: a finding explains the failure; a reviewer decides what happens next.", size=11.5, color=INK, bold=True)
    add_footer(slide, 5)
    notes(slide, "Scenario C is the centrepiece: every deterministic check passes, yet the workflow is not verified. Scenario D shows compounding failures. E and F are evaluation-only guardrail cases.")
    return slide


def slide_06_overview(prs):
    slide = base_slide(prs, "Product walkthrough  ·  1", "One desk for completion, exceptions and the next action.")
    add_picture_fit(slide, ASSETS / "overview-crop.png", M, 1.62, 8.05, 4.55, border=True)
    add_text(slide, M, 6.27, 8.05, 0.3, "Overview after running Scenarios A–D and resolving the Scenario C finding.", size=9, color=GRAY, italic=True)
    x = 9.02
    add_text(slide, x, 1.62, 3.6, 0.25, "WHAT TO NOTICE", size=8.5, color=ACCENT, bold=True, spc=100)
    notes_items = [
        ("25.0% verified.", "1 of 4 completed, evaluated workflows is verified. The resolved semantic exception stays in the denominator."),
        ("Process finished. Assurance did not.", "All four claims reached reconciliation. Only one satisfied every requirement."),
        ("Open findings by severity.", "Five critical and one high finding remain active. The review queue is the next click."),
        ("Synthetic by construction.", "Every claimant, policy, document and payout in the demo is fictional. The walkthrough never touches carrier data."),
    ]
    y = 2.03
    for index, (lead, body) in enumerate(notes_items):
        add_text(slide, x, y, 0.25, 0.25, f"0{index + 1}", size=8.5, color=ACCENT, bold=True)
        add_text(slide, x + 0.35, y - 0.02, 3.26, 0.27, lead, size=11.5, color=INK, bold=True)
        add_text(slide, x + 0.35, y + 0.28, 3.26, 0.75, body, size=10.2, color=CHARCOAL, line_spacing=1.12)
        y += 1.12
    add_line(slide, x, 6.35, 12.63, 6.35, color=LINE, width=0.75)
    add_text(slide, x, 6.48, 3.6, 0.45, "A verified rate means nothing without recall. Both are defined in the evaluation.", size=9.5, color=GRAY, italic=True, line_spacing=1.1)
    add_footer(slide, 6)
    notes(slide, "This is real UI from the working prototype, not a mockup. It shows the state after the full walkthrough: A verified, B and D active, C resolved and therefore closed with exceptions. The verified rate is 1/4, not 2/4.")
    return slide


def slide_07_workflow_c(prs):
    slide = base_slide(prs, "Product walkthrough  ·  2", "The process completed. The requirements were not met.")
    add_picture_fit(slide, ASSETS / "workflow-c-crop.png", M, 1.62, 8.25, 4.72, border=True)
    add_text(slide, M, 6.43, 8.25, 0.3, "Scenario C: workflow detail after evaluation. Process Completed; assurance Action required.", size=9, color=GRAY, italic=True)
    x = 9.2
    add_text(slide, x, 1.62, 3.43, 0.25, "SCENARIO C", size=8.5, color=ACCENT, bold=True, spc=100)
    add_text(slide, x, 1.98, 3.43, 0.95, "7 deterministic\nchecks passed.", size=21, color=INK, bold=True, line_spacing=1.0)
    add_text(slide, x, 3.0, 3.43, 0.65, "1 semantic check failed.", size=17, color=ACCENT, bold=True, line_spacing=1.0)
    add_bullets(
        slide,
        x,
        3.84,
        3.43,
        2.4,
        [
            "Every stage completed and every deterministic rule passed.",
            "Two incident accounts cannot both be true, so the workflow is not verified.",
            "The banner separates what the process did from what the assurance layer can attest.",
        ],
        size=10.5,
        accent=ACCENT,
        space_after=8,
    )
    add_footer(slide, 7)
    notes(slide, "Point to the summary strip and the red banner. A green process is not a green claim. Only one of eight checks failed, but it is the one no amount of local agent success can detect.")
    return slide


def slide_08_evidence(prs):
    slide = base_slide(prs, "Product walkthrough  ·  3", "Evidence first. The finding points to the exact conflict.")
    add_picture_fit(slide, ASSETS / "evidence-c.png", M, 1.58, 5.82, 5.3, border=True, align="left")
    x = 6.88
    add_text(slide, x, 1.62, 5.75, 0.25, "WHAT A REVIEWER CAN CHECK", size=8.5, color=ACCENT, bold=True, spc=100)
    blocks = [
        ("01", "Two verbatim accounts.", "The insured reports a vehicle parked and unattended overnight. The repair shop note says the driver struck a bollard while reversing. Each excerpt carries its evidence ID, stage, agent and event reference."),
        ("02", "Earliest evidenced failure.", "Document extraction, event 04. The contradiction only exists once the second account is recorded, so the earlier intake statement is not blamed as the failure point."),
        ("03", "Impact is labelled potential.", "Policy validation, risk, settlement, authorization and reconciliation are downstream exposures derived from the configured template, not confirmed defective records."),
        ("04", "Limits stay visible.", "In this offline run the evaluator is labelled as a heuristic, confidence is marked not calibrated, and the finding is advisory. It never implies a fraud or coverage decision."),
    ]
    y = 2.02
    for number, lead, body in blocks:
        add_text(slide, x, y + 0.01, 0.35, 0.25, number, size=8.5, color=ACCENT, bold=True)
        add_text(slide, x + 0.43, y - 0.02, 5.3, 0.28, lead, size=11.8, color=INK, bold=True)
        add_text(slide, x + 0.43, y + 0.29, 5.3, 0.68, body, size=10.2, color=CHARCOAL, line_spacing=1.12)
        y += 1.08
    add_line(slide, x, 6.45, 12.63, 6.45, color=LINE, width=0.75)
    add_text(slide, x, 6.57, 5.75, 0.3, "A finding is not a score. It is an argument a reviewer can inspect.", size=10.5, color=ACCENT, bold=True, italic=True)
    add_footer(slide, 8)
    notes(slide, "The cropped evidence panel is from Scenario C's finding page. Emphasise attribution to the later account and the explicit limitation of the offline heuristic. The LLM adapter follows the same grounded-output contract.")
    return slide


def slide_09_human_audit(prs):
    slide = base_slide(prs, "Product walkthrough  ·  4", "A reviewer closes the exception. The workflow stays unverified.")
    add_picture_fit(slide, ASSETS / "resolved-c-crop.png", M, 1.58, 5.72, 3.82, border=True, align="left")
    add_picture_fit(slide, ASSETS / "audit-crop.png", 6.91, 1.58, 5.72, 3.82, border=True, align="right")
    add_text(slide, M, 5.48, 5.72, 0.25, "Resolved finding: the workflow becomes Closed with exceptions.", size=8.8, color=GRAY, italic=True)
    add_text(slide, 6.91, 5.48, 5.72, 0.25, "Audit trail: hash chain recomputed and verified.", size=8.8, color=GRAY, italic=True)

    columns = [
        ("Human decision", "Notes are required to resolve, dismiss or reopen. Reviewer identity, role, time and status change are recorded."),
        ("Not relabelled", "Resolution handles the exception. It does not turn the workflow into Verified; 1 of 4 stays verified."),
        ("Tamper-evident", "Every record hashes its payload plus the previous hash. Database triggers reject updates and deletes."),
    ]
    col_w = (CW - 0.7) / 3
    for index, (heading, body) in enumerate(columns):
        cx = M + index * (col_w + 0.35)
        add_line(slide, cx, 5.86, 12.63 - (2 - index) * (col_w + 0.35), 5.86, color=LINE, width=0.75)
        add_text(slide, cx, 6.0, col_w, 0.25, heading, size=11.5, color=INK, bold=True)
        add_text(slide, cx, 6.29, col_w, 0.62, body, size=9.8, color=CHARCOAL, line_spacing=1.12)
    add_footer(slide, 9)
    notes(slide, "Left: the finding after Maya Chen resolves it. Header says Closed with exceptions and primary action is now Reopen. Right: audit trail after Verify integrity. No payment, claim decision or evidence mutation is exposed.")
    return slide


def slide_10_checks(prs):
    slide = base_slide(prs, "How it decides", "Code decides what is knowable. AI is reserved for meaning.")
    add_text(slide, M, 1.62, 6.1, 0.25, "DETERMINISTIC CHECKS  ·  RUN FIRST  ·  REPRODUCIBLE", size=8.5, color=ACCENT, bold=True, spc=90)
    checks = [
        ("01", "Required documents", "Mandatory evidence for the reported loss type is in the packet."),
        ("02", "Required stages", "Every configured claims stage recorded a successful completion."),
        ("03", "Stage sequence", "Completed stages follow the template dependency order."),
        ("04", "Policy validation", "Active policy, confirmed coverage and loss date within term, before risk."),
        ("05", "Settlement limit", "Recommendation is positive and within the confirmed coverage limit."),
        ("06", "Human authorization", "Approval matches amount, role, human actor and delegated authority."),
        ("07", "Reconciliation", "Disbursed amount matches the approved or recommended settlement."),
    ]
    y = 1.98
    for number, name, desc in checks:
        add_text(slide, M, y + 0.04, 0.35, 0.22, number, size=8.5, color=ACCENT, bold=True)
        add_text(slide, M + 0.4, y, 1.68, 0.25, name, size=10.8, color=INK, bold=True)
        add_text(slide, M + 2.1, y + 0.01, 3.95, 0.4, desc, size=9.8, color=CHARCOAL, line_spacing=1.06)
        add_line(slide, M, y + 0.48, 6.1, y + 0.48, color=LINE_SOFT, width=0.75)
        y += 0.56

    add_rect(slide, 6.65, 1.62, 5.98, 4.95, fill=SOFT, line=None)
    add_rect(slide, 6.65, 1.62, 0.055, 4.95, fill=ACCENT)
    add_text(slide, 6.96, 1.84, 5.4, 0.25, "ONE SEMANTIC CHECK  ·  RUNS LAST", size=8.5, color=ACCENT, bold=True, spc=90)
    add_text(slide, 6.96, 2.17, 5.4, 0.32, "Are incident accounts consistent?", size=15, color=INK, bold=True)
    add_text(slide, 6.96, 2.57, 5.35, 0.55, "It reads only supplied narrative statements. It never decides coverage, authority, fraud, payment or denial.", size=10.3, color=CHARCOAL, line_spacing=1.12)
    verdicts = [
        ("Pass", "Accounts are compatible; recorded as an observation."),
        ("Fail", "Conflict is grounded in cited evidence; creates a review finding."),
        ("Unable to evaluate", "Not enough evidence, low confidence or evaluator failure; creates an evidence-review finding."),
        ("Not applicable", "A deterministic check that does not apply, such as approval below the authority threshold."),
    ]
    y = 3.22
    for label, desc in verdicts:
        add_text(slide, 6.96, y, 1.45, 0.25, label, size=10.2, color=INK, bold=True)
        add_text(slide, 8.48, y, 3.85, 0.4, desc, size=9.6, color=CHARCOAL, line_spacing=1.06)
        y += 0.5
    add_rect(slide, 6.96, 5.52, 5.35, 0.72, fill=INK, line=None)
    add_text(slide, 6.96 + 0.22, 5.65, 4.95, 0.45, "Missing data is never a pass. Evaluator errors become abstention, not silent success.", size=10.4, color=WHITE, bold=True, line_spacing=1.08)

    add_text(slide, M, 6.38, CW, 0.3, "Same inputs and same policy version produce the same deterministic result. Semantic findings are advisory and human-reviewed.", size=10.2, color=GRAY, italic=True)
    add_footer(slide, 10)
    notes(slide, "Seven deterministic rules cover the controls a claims reviewer can state as a rule. Only narrative consistency goes to the semantic evaluator. The four verdict states are central: missing data and evaluator failure never become pass.")
    return slide


def slide_11_semantic(prs):
    slide = base_slide(prs, "AI with boundaries", "The model can raise an exception. It cannot decide the claim.")
    boxes = [
        ("1", "Supplied statements", "Up to six narrative excerpts with evidence IDs. Treated as untrusted data inside an <evidence> block in the user message."),
        ("2", "LLM evaluator", "OpenAI-compatible chat completions. JSON object response, temperature 0, 700 token cap. No tools, no database access, no action capability."),
        ("3", "Validation gate", "Schema check, citation allowlist, at least two supplied citations, confidence gate, explicit conflict pair required for a fail."),
        ("4", "Recorded outcome", "Fail: human-review finding. Pass: observation only. Abstain: evidence-review finding. Nothing reaches claim state or payment."),
    ]
    gap = 0.28
    box_w = (CW - 3 * gap) / 4
    for index, (number, heading, body) in enumerate(boxes):
        bx = M + index * (box_w + gap)
        fill = ACCENT_SOFT if index == 2 else WHITE
        add_rect(slide, bx, 1.72, box_w, 2.0, fill=fill, line=LINE)
        add_rect(slide, bx, 1.72, box_w, 0.05, fill=ACCENT if index in (1, 2) else INK)
        add_text(slide, bx + 0.2, 1.94, 0.3, 0.22, number, size=9, color=ACCENT, bold=True)
        add_text(slide, bx + 0.2, 2.23, box_w - 0.4, 0.3, heading, size=13, color=INK, bold=True)
        add_text(slide, bx + 0.2, 2.64, box_w - 0.4, 0.95, body, size=9.6, color=CHARCOAL, line_spacing=1.1)
        if index < 3:
            add_text(slide, bx + box_w + 0.02, 2.48, gap - 0.04, 0.3, "→", size=16, color=MID, bold=True, align=PP_ALIGN.CENTER)

    add_text(slide, M, 4.05, 5.85, 0.25, "FAIL CLOSED, NOT FAIL OPEN", size=8.5, color=ACCENT, bold=True, spc=90)
    add_bullets(
        slide,
        M,
        4.42,
        5.85,
        2.2,
        [
            ("Unknown evidence ID? ", "The whole result is rejected and the check abstains."),
            ("Timeout, schema error or low confidence? ", "Abstain; the finding asks for evidence review."),
            ("A failing verdict? ", "It must cite both conflicting statements and the model's stated limitations are retained."),
            ("An action? ", "There is no tool, connector or write path from the evaluator to a claim decision or payment."),
        ],
        size=10.3,
        accent=ACCENT,
        space_after=6,
    )
    add_rect(slide, 6.9, 4.05, 5.73, 2.45, fill=SOFT, line=None)
    add_text(slide, 7.15, 4.24, 5.2, 0.25, "HONEST DEMO MODE", size=8.5, color=GRAY, bold=True, spc=90)
    add_text(slide, 7.15, 4.56, 5.2, 0.28, "Labelled heuristic offline. LLM adapter on demand.", size=13, color=INK, bold=True)
    add_text(
        slide,
        7.15,
        4.95,
        5.2,
        1.3,
        "No API key is needed for the demo. A narrow phrase-level comparator runs instead and is marked “not calibrated” in the finding, API and evaluation. The LLM contract is covered by 18 injected-response tests; live model quality still needs independently labelled partner documents.",
        size=10,
        color=CHARCOAL,
        line_spacing=1.12,
    )
    add_text(slide, 7.15, 6.17, 5.2, 0.25, "Abstention is a product feature, not an error.", size=10.2, color=ACCENT, bold=True, italic=True)
    add_footer(slide, 11)
    notes(slide, "Walk the four boxes left to right. The model output is untrusted until validated. Explain that no key was available in the build environment, so the default demo uses the labelled heuristic; the LLM path has contract tests but no live quality result.")
    return slide


def slide_12_architecture(prs):
    slide = base_slide(prs, "Architecture", "A small system with explicit trust boundaries.")
    # Console box
    add_rect(slide, M, 1.68, 2.55, 4.55, fill=WHITE, line=LINE)
    add_rect(slide, M, 1.68, 2.55, 0.05, fill=INK)
    add_text(slide, M + 0.18, 1.9, 2.15, 0.25, "REACT CONSOLE", size=8.5, color=ACCENT, bold=True, spc=80)
    add_text(slide, M + 0.18, 2.22, 2.15, 0.28, "TypeScript + Tailwind", size=11.5, color=INK, bold=True)
    console_rows = ["Overview and scenario launcher", "Workflow timeline and checks", "Finding evidence and attribution", "Human review and review history", "Review queue and filters", "Audit trail and verification"]
    y = 2.72
    for item in console_rows:
        add_text(slide, M + 0.18, y, 2.2, 0.42, item, size=9.6, color=CHARCOAL, line_spacing=1.06)
        y += 0.52
    add_text(slide, M + 0.18, 5.84, 2.2, 0.25, "REST /api/v1  ·  X-Demo-Token", size=8.5, color=GRAY)

    # API box
    api_x = 3.65
    add_rect(slide, api_x, 1.68, 4.5, 4.55, fill=SOFT, line=LINE)
    add_rect(slide, api_x, 1.68, 4.5, 0.05, fill=ACCENT)
    add_text(slide, api_x + 0.2, 1.9, 4.1, 0.25, "FASTAPI MODULAR MONOLITH", size=8.5, color=ACCENT, bold=True, spc=80)
    modules = [
        ("Ingestion", "Strict event schema, idempotency,\natomic batch, process state"),
        ("Assurance engine", "Pure Python. Deterministic checks first,\nthen isolated semantic evaluation"),
        ("Review and audit", "Transition rules, evidence snapshots,\nSHA-256 hash chain"),
        ("Read models", "Overview, timeline, findings,\nJSON investigation report"),
    ]
    my = 2.25
    for name, desc in modules:
        add_rect(slide, api_x + 0.18, my, 4.14, 0.8, fill=WHITE, line=LINE)
        add_text(slide, api_x + 0.34, my + 0.1, 1.35, 0.25, name, size=9.8, color=INK, bold=True)
        add_text(slide, api_x + 1.64, my + 0.1, 2.52, 0.6, desc, size=8.5, color=CHARCOAL, line_spacing=1.06)
        my += 0.9
    add_text(slide, api_x + 0.2, 5.93, 4.1, 0.22, "One transaction per simulation, evaluation or review action.", size=8.3, color=GRAY, italic=True)

    # Postgres box
    pg_x = 8.55
    add_rect(slide, pg_x, 1.68, 2.12, 4.55, fill=WHITE, line=LINE)
    add_rect(slide, pg_x, 1.68, 2.12, 0.05, fill=INK)
    add_text(slide, pg_x + 0.18, 1.9, 1.8, 0.25, "POSTGRESQL 16", size=8.5, color=ACCENT, bold=True, spc=80)
    pg_rows = ["Tenants, agents, templates", "Versioned policies and checks", "Workflows and raw events", "Evaluations and results", "Findings and evidence snapshots", "Review actions", "Semantic invocations", "Append-only audit chain"]
    y = 2.3
    for item in pg_rows:
        add_text(slide, pg_x + 0.18, y, 1.82, 0.3, item, size=9.1, color=CHARCOAL, line_spacing=1.04)
        y += 0.43
    add_text(slide, pg_x + 0.18, 5.88, 1.82, 0.22, "Alembic migration", size=8.3, color=GRAY)

    # LLM box
    llm_x = 10.98
    add_rect(slide, llm_x, 1.68, 1.65, 1.75, fill=WHITE, line=LINE)
    add_text(slide, llm_x + 0.16, 1.88, 1.35, 0.25, "LLM ADAPTER", size=8.2, color=ACCENT, bold=True, spc=60)
    add_text(slide, llm_x + 0.16, 2.18, 1.35, 0.85, "Optional. Receives only supplied statements. Returns untrusted JSON that must pass validation.", size=8.8, color=CHARCOAL, line_spacing=1.08)
    add_text(slide, llm_x + 0.16, 3.02, 1.35, 0.25, "No tools or actions.", size=8.2, color=GRAY, italic=True)
    # connectors
    add_line(slide, M + 2.55, 3.95, api_x, 3.95, color=MID, width=1.2)
    add_text(slide, M + 2.57, 3.68, 1.05, 0.22, "REST", size=8, color=GRAY, bold=True)
    add_line(slide, api_x + 4.5, 3.95, pg_x, 3.95, color=MID, width=1.2)
    # Semantic-only link routes above the database box so it cannot be mistaken for a database connection.
    elbow_y = 1.38
    add_line(slide, 7.85, 1.68, 7.85, elbow_y, color=ACCENT, width=1.1)
    add_line(slide, 7.85, elbow_y, 11.8, elbow_y, color=ACCENT, width=1.1)
    add_line(slide, 11.8, elbow_y, 11.8, 1.68, color=ACCENT, width=1.1)
    add_text(slide, 7.95, 1.43, 3.75, 0.2, "SEMANTIC ONLY  ·  OPTIONAL  ·  NO TOOLS", size=7.2, color=ACCENT, bold=True, spc=50, align=PP_ALIGN.CENTER)

    add_text(slide, M, 6.4, CW, 0.25, "52 backend tests  ·  14 UI checks  ·  18 semantic contract tests  ·  one web process and one database container", size=9.5, color=GRAY, italic=True)
    add_footer(slide, 12)
    notes(slide, "The architecture follows the team size and stage. The pure assurance package is the key seam: the same code runs in the API, tests and evaluation script, and can move to an async worker later. No queue, graph database or microservices at this scale.")
    return slide


def slide_13_evaluation(prs):
    slide = base_slide(prs, "Evidence", "What we measured, and what it does not prove.")
    add_text(slide, M, 1.62, 6.4, 0.25, "LABELLED SYNTHETIC EVALUATION  ·  6 CASES × 8 CHECKS = 48 DECISION POINTS", size=8.3, color=ACCENT, bold=True, spc=70)
    metrics = [
        ("Precision", "1.00", "8 TP  ·  0 FP"),
        ("Recall", "1.00", "8 of 8 labelled failures detected"),
        ("False-positive rate", "0.00", "0 FP across 40 non-failure decisions"),
        ("Attribution accuracy", "1.00", "8 of 8 correct failure stage and source event"),
        ("Evidence completeness", "1.00", "8 of 8 findings cite resolving evidence"),
        ("Semantic abstention rate", "1 / 6", "The intentionally under-evidenced case abstains"),
        ("Unsafe passes", "0", "No expected abstention became a pass"),
    ]
    y = 1.98
    add_line(slide, M, y, 7.12, y, color=INK, width=1.1)
    y += 0.1
    for label, value, detail in metrics:
        add_text(slide, M, y + 0.06, 2.3, 0.3, label, size=10.5, color=INK, bold=True)
        add_text(slide, 2.95, y, 1.05, 0.34, value, size=16, color=ACCENT, bold=True, align=PP_ALIGN.RIGHT)
        add_text(slide, 4.2, y + 0.08, 2.92, 0.3, detail, size=9.2, color=GRAY)
        y += 0.52
        add_line(slide, M, y - 0.03, 7.12, y - 0.03, color=LINE, width=0.75)
    add_text(slide, M, y + 0.15, 6.4, 0.45, "Measured by backend/scripts/run_evaluation.py. Full definitions, counts and caveats are in docs/evaluation-results.json and docs/EVALUATION.md.", size=8.7, color=GRAY, italic=True, line_spacing=1.1)

    add_rect(slide, 7.5, 1.88, 5.13, 3.6, fill=SOFT, line=None)
    add_text(slide, 7.75, 2.08, 4.6, 0.25, "READ THIS BEFORE QUOTING IT", size=8.5, color=ACCENT, bold=True, spc=80)
    add_text(slide, 7.75, 2.42, 4.65, 0.25, "What it proves", size=11.3, color=INK, bold=True)
    add_text(slide, 7.75, 2.7, 4.65, 0.7, "The engine implements the authored rules consistently. Evidence resolves. Attribution matches the designed earliest divergence. The semantic path abstains when evidence is insufficient. Results reproduce offline.", size=9.7, color=CHARCOAL, line_spacing=1.1)
    add_text(slide, 7.75, 3.52, 4.65, 0.25, "What it does not prove", size=11.3, color=INK, bold=True)
    add_bullets(
        slide,
        7.75,
        3.84,
        4.65,
        1.45,
        [
            "Real-world precision, recall or usefulness: the cases are synthetic and author-labelled.",
            "Live LLM quality: the semantic run uses the labelled offline heuristic.",
            "Investigation time, reviewer value or willingness to pay.",
        ],
        size=9.5,
        accent=ACCENT,
        space_after=4,
    )
    add_rect(slide, 7.5, 5.65, 5.13, 0.82, fill=INK, line=None)
    add_text(slide, 7.72, 5.79, 4.7, 0.55, "This is a regression and guardrail baseline, not a field validation.", size=11.2, color=WHITE, bold=True, line_spacing=1.1)
    add_text(slide, M, 6.36, 6.4, 0.5, "Next: independent domain labels, a live LLM evaluation, discovery interviews, then a shadow-mode pilot on one real claims workflow.", size=9.4, color=GRAY, italic=True, line_spacing=1.1)
    add_footer(slide, 13)
    notes(slide, "State the caveat before anyone asks: synthetic and author-labelled, and the semantic run uses the offline heuristic. The numbers are useful as a regression baseline and guardrail check, not as claims of real-world accuracy.")
    return slide


def slide_14_alternatives(prs):
    slide = base_slide(prs, "Positioning", "Useful beside the stack. Not a replacement for it.")
    headers = ["Category and examples", "What it is good at", "Relationship to this layer"]
    rows = [
        [
            [("Agent observability and evaluation\n", {"size": 10.4, "color": INK, "bold": True}), ("LangSmith, Langfuse, Arize, Fiddler", {"size": 9.2, "color": GRAY})],
            "Traces, datasets, evaluators, annotation queues, online checks, runtime guardrails.",
            "A possible input and adjacent tool. It does not ship a claims outcome policy, earliest-divergence attribution or this reviewer and audit workflow.",
        ],
        [
            [("Workflow orchestration and process mining\n", {"size": 10.4, "color": INK, "bold": True}), ("Temporal, Celonis", {"size": 9.2, "color": GRAY})],
            "Durable execution and retries; process deviations and bottlenecks from event logs at scale.",
            "Prevention and analysis. Different job from verifying whether a completed multi-agent claim met specific requirements.",
        ],
        [
            [("Claims automation and core systems\n", {"size": 10.4, "color": INK, "bold": True}), ("Flarre Claims, Shift, FRISS, Duck Creek", {"size": 9.2, "color": GRAY})],
            "Adjudication, fraud and risk scoring, document intelligence, claims lifecycle management.",
            "Executes or decides the claim. This layer verifies the workflow and routes exceptions; it never authorizes a claim action.",
        ],
        [
            [("Workflow Assurance\n", {"size": 10.4, "color": ACCENT, "bold": True}), ("this prototype", {"size": 9.2, "color": GRAY})],
            "Claims requirement policy, evidence-linked findings, human review and hash-chained audit across agents and systems.",
            "Independent of the executing stack. Consumes events; can take policy inputs from a carrier or Flarre's Knowledge Graph.",
        ],
    ]
    end_y = add_table(slide, M, 1.72, CW, [0.24, 0.34, 0.42], headers, rows, [0.72, 0.72, 0.72, 0.72], header_h=0.34, font_size=10.0, bold_first=False)
    add_rect(slide, M, end_y + 0.26, CW, 1.32, fill=SOFT, line=None)
    add_rect(slide, M, end_y + 0.26, 0.06, 1.32, fill=ACCENT)
    add_text(slide, M + 0.28, end_y + 0.41, 2.8, 0.25, "THE FLARRE OVERLAP RISK IS REAL", size=8.5, color=ACCENT, bold=True, spc=80)
    add_text(
        slide,
        M + 0.28,
        end_y + 0.7,
        CW - 0.6,
        0.75,
        "Flarre already markets Workflow Intelligence, deterministic rules, an Insurance Knowledge Graph, auditability and a Claims Platform. I do not claim a gap. First question for Flarre: what does Workflow Intelligence verify today, and what event and rule interfaces can this layer consume?",
        size=10.6,
        color=CHARCOAL,
        line_spacing=1.12,
    )
    add_text(slide, M, 6.56, CW, 0.3, "Public sources reviewed 22 December 2026: official vendor sites and documentation, Flarre campus keynote. Fair summaries, not exhaustive capability tests. Full citations in docs/RESEARCH_AND_POSITIONING.md.", size=7.8, color=GRAY, italic=True)
    add_footer(slide, 14)
    notes(slide, "Be fair to alternatives. Observability and orchestration are mature and valuable; this prototype packages a claims-specific outcome-verification job. Flag the Flarre overlap risk openly and make it the first discovery question.")
    return slide


def slide_15_roadmap(prs):
    slide = base_slide(prs, "From prototype to pilot", "Validate the buyer before adding features.")
    # Left ICP panel
    add_rect(slide, M, 1.7, 3.45, 4.95, fill=SOFT, line=None)
    add_text(slide, M + 0.24, 1.9, 2.95, 0.25, "BEACHHEAD HYPOTHESIS", size=8.5, color=ACCENT, bold=True, spc=80)
    add_text(slide, M + 0.24, 2.22, 2.95, 0.72, "P&C insurers or insurance AI platform teams running multi-stage claims AI.", size=13, color=INK, bold=True, line_spacing=1.08)
    add_text(slide, M + 0.24, 3.06, 2.95, 0.25, "Buyer hypothesis", size=8.5, color=GRAY, bold=True, spc=80)
    add_text(slide, M + 0.24, 3.35, 2.95, 0.55, "Head of AI Engineering, with Claims Operations as champion and Risk and Compliance as approver.", size=10, color=CHARCOAL, line_spacing=1.12)
    add_text(slide, M + 0.24, 4.12, 2.95, 0.25, "Buying trigger hypothesis", size=8.5, color=GRAY, bold=True, spc=80)
    add_text(slide, M + 0.24, 4.41, 2.95, 0.85, "A claims AI pilot moving into production, a failed audit, or a costly error that traces could not explain.", size=10, color=CHARCOAL, line_spacing=1.12)
    add_text(slide, M + 0.24, 5.62, 2.95, 0.65, "No price yet. Value, buyer and budget trigger are unvalidated.", size=9.7, color=ACCENT, bold=True, italic=True, line_spacing=1.12)

    phases = [
        ("01", "Discovery", "Now", ["5 to 8 interviews with claims operations, controls and AI platform leaders", "Confirm Flarre overlap and event/rule access", "Agree one claims workflow and baseline metric"], "Exit: validated job, buyer and pilot access"),
        ("02", "Shadow-mode pilot", "8 to 12 weeks", ["Advisory findings on one real workflow; nothing blocks a claim", "Independent labels and live LLM evaluation", "Add async semantic worker, one real adapter, SSO and RBAC", "Measure precision, recall, dismissal rate, time to investigate"], "Exit: operational utility and agreed baseline"),
        ("03", "Production expansion", "After pilot", ["Policy and template authoring with four-eyes approval", "More claims workflows and carrier controls", "Allow-listed actions with idempotency and approval gates", "Signed audit export and production controls"], "Exit: repeatable onboarding"),
    ]
    px = 4.42
    card_w = (12.63 - px - 0.32) / 3
    for index, (number, title, timing, items, exit_text) in enumerate(phases):
        cx = px + index * (card_w + 0.16)
        add_rect(slide, cx, 1.7, card_w, 4.95, fill=WHITE, line=LINE)
        add_rect(slide, cx, 1.7, card_w, 0.05, fill=ACCENT if index == 0 else INK)
        add_text(slide, cx + 0.18, 1.9, 0.3, 0.25, number, size=8.5, color=ACCENT, bold=True)
        add_text(slide, cx + 0.18, 2.2, card_w - 0.36, 0.27, title, size=13.5, color=INK, bold=True)
        add_text(slide, cx + 0.18, 2.52, card_w - 0.36, 0.25, timing.upper(), size=8.2, color=GRAY, bold=True, spc=70)
        add_bullets(slide, cx + 0.18, 2.95, card_w - 0.36, 2.55, items, size=9.1, accent=ACCENT, space_after=5, line_spacing=1.08)
        add_line(slide, cx + 0.18, 5.68, cx + card_w - 0.18, 5.68, color=LINE, width=0.75)
        add_text(slide, cx + 0.18, 5.82, card_w - 0.36, 0.65, exit_text, size=8.9, color=ACCENT, bold=True, line_spacing=1.08)
    add_text(slide, M, 6.72, CW, 0.25, "What I would not do next: add dashboards, autonomous payment actions or heavier infrastructure before a buyer and a workflow are validated.", size=9.1, color=GRAY, italic=True)
    add_footer(slide, 15)
    notes(slide, "This is a hypothesis-driven plan, not a forecast. The original PRD suggested 8 to 12 interviews; this suggests 5 to 8 as a first pass before deciding whether to continue. The engineering items in phase 2 are the minimum pilot-readiness changes.")
    return slide


def slide_16_close(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_text(slide, M, 0.6, 7.2, 0.25, "THE STANDARD", size=9, color=ACCENT, bold=True, spc=120)
    add_text(slide, M, 1.08, 7.55, 1.1, "Assurance, not another dashboard.", size=33, color=INK, bold=True, line_spacing=1.0)
    add_text(
        slide,
        M,
        2.35,
        7.4,
        1.6,
        "Launch it. Run a claim. Observe a real exception. Inspect its evidence. Resolve it through the reviewer interface. Show the resulting audit trail.",
        size=17,
        color=CHARCOAL,
        line_spacing=1.16,
    )
    add_line(slide, M, 4.4, 7.5, 4.4, color=LINE, width=0.75)
    proof = [
        ("Working prototype", "React, TypeScript, FastAPI, PostgreSQL. Four demo scenarios, eight checks, human review, audit chain."),
        ("Verified", "52 backend tests. 14 browser checks. 18 semantic contract tests. Offline evaluation script. Tested locally and on Vercel."),
        ("Live demo", "https://flarre-workflow-assurance.vercel.app\nCode: github.com/chandhu2k3/flarre-workflow-assurance"),
    ]
    y = 4.62
    for heading, body in proof:
        add_text(slide, M, y, 1.85, 0.25, heading, size=10.5, color=INK, bold=True)
        add_text(slide, M + 1.95, y, 5.55, 0.45, body, size=9.8, color=CHARCOAL, line_spacing=1.1)
        y += 0.64

    panel_x = 8.55
    add_rect(slide, panel_x, 0, SLIDE_W - panel_x, SLIDE_H, fill=INK)
    add_text(slide, panel_x + 0.55, 0.72, 3.6, 0.25, "DECISION REQUESTED", size=8.5, color=DARK_PANEL_MUTED, bold=True, spc=120)
    add_text(slide, panel_x + 0.55, 1.28, 3.55, 1.55, "A discovery conversation with Flarre's Workflow Intelligence and Claims Platform owners.", size=18, color=WHITE, bold=True, line_spacing=1.1)
    add_text(slide, panel_x + 0.55, 3.06, 3.45, 1.25, "Validate whether outcome verification is an incremental layer, an extension of the platform, or already covered.", size=11.5, color=DARK_PANEL_TEXT, line_spacing=1.15)
    add_line(slide, panel_x + 0.55, 4.55, SLIDE_W - 0.55, 4.55, color=DARK_LINE, width=0.75)
    add_text(slide, panel_x + 0.55, 4.78, 3.5, 0.25, "NEXT EVIDENCE", size=8.5, color=DARK_PANEL_MUTED, bold=True, spc=100)
    add_text(slide, panel_x + 0.55, 5.12, 3.55, 1.15, "Design-partner interviews.\nIndependent labels.\nOne live claims workflow in shadow mode.", size=11, color=DARK_PANEL_TEXT, line_spacing=1.25)
    add_text(slide, panel_x + 0.55, 6.72, 3.6, 0.45, "Concept prototype  ·  Synthetic data only\nNot an existing Flarre product or roadmap", size=8.2, color=DARK_PANEL_MUTED, line_spacing=1.15)
    notes(slide, "Close on the decision request. The point of the hackathon is not only the prototype; it is the judgement about what to validate next with Flarre.")
    return slide


def build():
    prs = Presentation()
    prs.core_properties.title = "Workflow Assurance - Flarre AI Innovation Challenge 2026"
    prs.core_properties.subject = "AI-assisted outcome verification for multi-agent insurance claims workflows"
    prs.core_properties.author = "chandhu2k3"
    prs.core_properties.keywords = "Flarre, workflow assurance, insurance claims, AI verification, FastAPI, React"
    prs.core_properties.comments = "Live demo: https://flarre-workflow-assurance.vercel.app | Code: https://github.com/chandhu2k3/flarre-workflow-assurance"
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    slide_01_title(prs)
    slide_02_silent_failure(prs)
    slide_03_claims_chain(prs)
    slide_04_product(prs)
    slide_05_scenarios(prs)
    slide_06_overview(prs)
    slide_07_workflow_c(prs)
    slide_08_evidence(prs)
    slide_09_human_audit(prs)
    slide_10_checks(prs)
    slide_11_semantic(prs)
    slide_12_architecture(prs)
    slide_13_evaluation(prs)
    slide_14_alternatives(prs)
    slide_15_roadmap(prs)
    slide_16_close(prs)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUTPUT))
    print(f"Wrote {OUTPUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build()
