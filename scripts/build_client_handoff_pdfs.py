"""Build branded client handoff PDFs from repository Markdown documents."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
OUTPUT_DIR = DOCS_DIR / "pdf"
LOGO_PATH = Path(r"C:\Madi\00 Мой Бизнес\AI SoulFabrica\Логотипы\Основной\logo_без фона.png")

ACCENT_COLOR = colors.HexColor("#74d8c4")
HEADER_LINE_COLOR = colors.HexColor("#d7e6e1")
LOGO_CARD_COLOR = colors.HexColor("#f4f8f7")
PANEL_FILL = colors.HexColor("#f7faf9")
DARK_TEXT = colors.HexColor("#16211f")
BODY_TEXT = colors.HexColor("#232b2a")
MUTED_TEXT = colors.HexColor("#5c726d")

FOOTER_FONT_NAME = "Helvetica"


@dataclass(frozen=True)
class DocumentJob:
    """Describe one markdown-to-pdf build input and output."""

    source_path: Path
    output_path: Path
    title: str
    cover_label: str
    audience: str
    summary: str
    handoff_points: tuple[str, ...]


def register_font() -> str:
    """Register a Unicode-safe font available on Windows hosts."""

    candidate_paths = (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("C:/Windows/Fonts/tahoma.ttf"),
    )
    for font_path in candidate_paths:
        if font_path.exists():
            font_name = f"handoff_{font_path.stem.lower()}"
            pdfmetrics.registerFont(TTFont(font_name, str(font_path)))
            global FOOTER_FONT_NAME
            FOOTER_FONT_NAME = font_name
            return font_name
    raise FileNotFoundError("No suitable Windows font found for PDF generation.")


def build_styles(font_name: str) -> dict[str, ParagraphStyle]:
    """Create the paragraph styles used by the PDF renderer."""

    base = getSampleStyleSheet()
    styles: dict[str, ParagraphStyle] = {}
    styles["title"] = ParagraphStyle(
        "handoff_title",
        parent=base["Title"],
        fontName=font_name,
        fontSize=20.5,
        leading=25,
        textColor=DARK_TEXT,
        spaceBefore=3 * mm,
        spaceAfter=7 * mm,
        alignment=TA_LEFT,
    )
    styles["h1"] = ParagraphStyle(
        "handoff_h1",
        parent=base["Heading1"],
        fontName=font_name,
        fontSize=15.2,
        leading=18.5,
        textColor=colors.HexColor("#20312e"),
        spaceBefore=5 * mm,
        spaceAfter=2.5 * mm,
        underlineWidth=0.7,
        underlineOffset=-3.5,
        underlineColor=ACCENT_COLOR,
    )
    styles["h2"] = ParagraphStyle(
        "handoff_h2",
        parent=base["Heading2"],
        fontName=font_name,
        fontSize=12.4,
        leading=15,
        textColor=colors.HexColor("#29413d"),
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    )
    styles["body"] = ParagraphStyle(
        "handoff_body",
        parent=base["BodyText"],
        fontName=font_name,
        fontSize=10.35,
        leading=14,
        textColor=BODY_TEXT,
        spaceAfter=1.8 * mm,
    )
    styles["bullet"] = ParagraphStyle(
        "handoff_bullet",
        parent=styles["body"],
        leftIndent=6 * mm,
        bulletIndent=0,
    )
    styles["code"] = ParagraphStyle(
        "handoff_code",
        parent=styles["body"],
        fontName=font_name,
        fontSize=8.9,
        leading=11.2,
        backColor=colors.HexColor("#f3f5f7"),
        borderPadding=5,
        leftIndent=1 * mm,
        rightIndent=1 * mm,
        spaceBefore=1.5 * mm,
        spaceAfter=2.5 * mm,
    )
    styles["cover_kicker"] = ParagraphStyle(
        "handoff_cover_kicker",
        parent=styles["body"],
        fontName=font_name,
        fontSize=9.2,
        leading=11,
        textColor=MUTED_TEXT,
        spaceAfter=3.5 * mm,
    )
    styles["cover_title"] = ParagraphStyle(
        "handoff_cover_title",
        parent=styles["title"],
        fontName=font_name,
        fontSize=25,
        leading=29,
        textColor=DARK_TEXT,
        spaceBefore=0,
        spaceAfter=4 * mm,
    )
    styles["cover_subtitle"] = ParagraphStyle(
        "handoff_cover_subtitle",
        parent=styles["body"],
        fontName=font_name,
        fontSize=11.1,
        leading=15.3,
        textColor=colors.HexColor("#334847"),
        spaceAfter=8 * mm,
    )
    styles["cover_meta_label"] = ParagraphStyle(
        "handoff_cover_meta_label",
        parent=styles["body"],
        fontName=font_name,
        fontSize=8.3,
        leading=10.2,
        textColor=MUTED_TEXT,
        spaceAfter=0,
    )
    styles["cover_meta_value"] = ParagraphStyle(
        "handoff_cover_meta_value",
        parent=styles["body"],
        fontName=font_name,
        fontSize=10.1,
        leading=13.2,
        textColor=DARK_TEXT,
        spaceAfter=0,
    )
    styles["cover_summary"] = ParagraphStyle(
        "handoff_cover_summary",
        parent=styles["body"],
        fontName=font_name,
        fontSize=10.55,
        leading=14.6,
        textColor=colors.HexColor("#253634"),
        spaceAfter=0,
    )
    return styles


def escape_text(value: str) -> str:
    """Escape text for reportlab paragraphs and preserve monospace fragments."""

    value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", value)


def color_to_hex(color: colors.Color) -> str:
    """Convert reportlab color to HTML hex string."""

    return f"#{color.hexval()[2:]}"


def styled_span(text: str, style: ParagraphStyle) -> str:
    """Return a styled inline fragment for Paragraph mini-layouts."""

    return (
        f"<font face='{style.fontName}' size='{style.fontSize}' "
        f"color='{color_to_hex(style.textColor)}'>{escape_text(text)}</font>"
    )


def build_cover(job: DocumentJob, styles: dict[str, ParagraphStyle]) -> list:
    """Build a more formal company-style cover page."""

    generated_on = datetime.now().strftime("%d.%m.%Y")
    story: list = [Spacer(1, 26 * mm)]
    story.append(Paragraph("AI SoulFabrica Project Delivery Package", styles["cover_kicker"]))
    story.append(Paragraph(escape_text(job.cover_label), styles["cover_kicker"]))
    story.append(Paragraph(escape_text(job.title), styles["cover_title"]))
    story.append(Paragraph(escape_text(job.summary), styles["cover_subtitle"]))

    meta_table = Table(
        [
            [
                meta_panel("Проект", "GeoProperty Scout QLD", styles),
                meta_panel("Клиентская инфраструктура", "geo-project-498406", styles),
            ],
            [
                meta_panel("Аудитория", job.audience, styles),
                meta_panel("Дата подготовки", generated_on, styles),
            ],
        ],
        colWidths=[82 * mm, 82 * mm],
        hAlign="LEFT",
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), PANEL_FILL),
                ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#dbe8e4")),
                ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#dbe8e4")),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 11),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 9 * mm))

    summary_box = Table(
        [[Paragraph(escape_text(job.summary), styles["cover_summary"])]],
        colWidths=[164 * mm],
        hAlign="LEFT",
    )
    summary_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("LINEBEFORE", (0, 0), (0, 0), 2.2, ACCENT_COLOR),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#e3efeb")),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(summary_box)
    story.append(Spacer(1, 18 * mm))
    story.append(PageBreak())
    return story


def build_handoff_summary(job: DocumentJob, styles: dict[str, ParagraphStyle]) -> list:
    """Build the final formal handoff summary page."""

    story: list = [PageBreak(), Spacer(1, 18 * mm)]
    story.append(Paragraph("Передаваемый комплект", styles["title"]))
    story.append(
        Paragraph(
            "Эта страница фиксирует состав документации и текущее состояние проекта на момент его передачи Клиенту.",
            styles["cover_subtitle"],
        )
    )

    handoff_items = [ListItem(Paragraph(escape_text(item), styles["bullet"])) for item in job.handoff_points]
    story.append(
        ListFlowable(
            handoff_items,
            bulletType="bullet",
            start="circle",
            leftIndent=4 * mm,
        )
    )
    story.append(Spacer(1, 8 * mm))

    note_box = Table(
        [[Paragraph(
            "Статус проекта: решение документировано, клиентская инфраструктура подключена, комплект PDF-материалов подготовлен для передачи Клиенту и последующего рабочего использования.",
            styles["cover_summary"],
        )]],
        colWidths=[164 * mm],
        hAlign="LEFT",
    )
    note_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.white),
                ("LINEBEFORE", (0, 0), (0, 0), 2.2, ACCENT_COLOR),
                ("BOX", (0, 0), (-1, -1), 0.4, colors.HexColor("#e3efeb")),
                ("LEFTPADDING", (0, 0), (-1, -1), 12),
                ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
            ]
        )
    )
    story.append(note_box)
    return story


def meta_panel(label: str, value: str, styles: dict[str, ParagraphStyle]) -> Paragraph:
    """Render one cover-page metadata cell."""

    text = (
        f"{styled_span(label, styles['cover_meta_label'])}<br/>"
        f"{styled_span(value, styles['cover_meta_value'])}"
    )
    return Paragraph(text, styles["body"])


def add_page_number(canvas, doc) -> None:
    """Render footer page number."""

    canvas.saveState()
    canvas.setFont(FOOTER_FONT_NAME, 8)
    canvas.setFillColor(colors.HexColor("#666666"))
    canvas.drawRightString(doc.pagesize[0] - 18 * mm, 12 * mm, f"Стр. {doc.page}")
    canvas.restoreState()


def draw_page_frame(canvas, doc) -> None:
    """Draw shared branded header visuals including the client logo."""

    canvas.saveState()
    page_width, page_height = doc.pagesize

    header_top = page_height - 12 * mm
    card_x = 18 * mm
    card_y = page_height - 31 * mm
    card_size = 16 * mm

    canvas.setFillColor(LOGO_CARD_COLOR)
    canvas.roundRect(card_x, card_y, card_size, card_size, 2.3 * mm, stroke=0, fill=1)

    if LOGO_PATH.exists():
        canvas.drawImage(
            ImageReader(str(LOGO_PATH)),
            card_x + 1.5 * mm,
            card_y + 1.5 * mm,
            width=card_size - 3 * mm,
            height=card_size - 3 * mm,
            mask="auto",
            preserveAspectRatio=True,
            anchor="c",
        )

    canvas.setStrokeColor(HEADER_LINE_COLOR)
    canvas.setLineWidth(0.8)
    canvas.line(18 * mm, header_top - 16 * mm, page_width - 18 * mm, header_top - 16 * mm)

    canvas.setFont(FOOTER_FONT_NAME, 8.5)
    canvas.setFillColor(MUTED_TEXT)
    canvas.drawString(39 * mm, page_height - 19 * mm, "AI SoulFabrica")
    canvas.drawString(39 * mm, page_height - 23.2 * mm, "Client Project Documentation")
    canvas.restoreState()


def parse_markdown(markdown_text: str, styles: dict[str, ParagraphStyle]) -> list:
    """Convert the constrained project markdown format into flowables."""

    flowables: list = []
    lines = markdown_text.splitlines()
    in_code_block = False
    code_buffer: list[str] = []
    bullet_buffer: list[str] = []
    paragraph_buffer: list[str] = []

    def flush_paragraph() -> None:
        if not paragraph_buffer:
            return
        text = " ".join(item.strip() for item in paragraph_buffer).strip()
        paragraph_buffer.clear()
        if text:
            flowables.append(Paragraph(escape_text(text), styles["body"]))

    def flush_bullets() -> None:
        if not bullet_buffer:
            return
        items = [ListItem(Paragraph(escape_text(item), styles["bullet"])) for item in bullet_buffer]
        bullet_buffer.clear()
        flowables.append(
            ListFlowable(
                items,
                bulletType="bullet",
                start="circle",
                leftIndent=4 * mm,
            )
        )
        flowables.append(Spacer(1, 1.2 * mm))

    def flush_code() -> None:
        if not code_buffer:
            return
        text = "\n".join(code_buffer).strip("\n")
        code_buffer.clear()
        if text:
            flowables.append(Preformatted(text, styles["code"]))

    for raw_line in lines:
        stripped = raw_line.strip()

        if stripped.startswith("```"):
            flush_paragraph()
            flush_bullets()
            if in_code_block:
                flush_code()
                in_code_block = False
            else:
                in_code_block = True
            continue

        if in_code_block:
            code_buffer.append(raw_line)
            continue

        if not stripped:
            flush_paragraph()
            flush_bullets()
            continue

        if stripped.startswith("# "):
            flush_paragraph()
            flush_bullets()
            flowables.append(Paragraph(escape_text(stripped[2:]), styles["title"]))
            continue

        if stripped.startswith("## "):
            flush_paragraph()
            flush_bullets()
            flowables.append(Paragraph(escape_text(stripped[3:]), styles["h1"]))
            continue

        if stripped.startswith("### "):
            flush_paragraph()
            flush_bullets()
            flowables.append(Paragraph(escape_text(stripped[4:]), styles["h2"]))
            continue

        if stripped.startswith("- "):
            flush_paragraph()
            bullet_buffer.append(stripped[2:].strip())
            continue

        if re.match(r"^\d+\.\s+", stripped):
            flush_paragraph()
            flush_bullets()
            flowables.append(Paragraph(escape_text(stripped), styles["body"]))
            continue

        paragraph_buffer.append(stripped)

    flush_paragraph()
    flush_bullets()
    flush_code()
    return flowables


def build_pdf(job: DocumentJob, styles: dict[str, ParagraphStyle]) -> None:
    """Build one PDF from a markdown source file."""

    markdown_text = job.source_path.read_text(encoding="utf-8")
    story = build_cover(job, styles) + parse_markdown(markdown_text, styles) + build_handoff_summary(job, styles)
    doc = SimpleDocTemplate(
        str(job.output_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=33 * mm,
        bottomMargin=18 * mm,
        title=job.title,
        author="OpenAI Codex",
    )

    def first_page(canvas, built_doc) -> None:
        draw_page_frame(canvas, built_doc)
        add_page_number(canvas, built_doc)

    def later_pages(canvas, built_doc) -> None:
        draw_page_frame(canvas, built_doc)
        add_page_number(canvas, built_doc)

    doc.build(story, onFirstPage=first_page, onLaterPages=later_pages)


def main() -> None:
    """Build all client handoff PDF deliverables."""

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    font_name = register_font()
    styles = build_styles(font_name)
    jobs = (
        DocumentJob(
            source_path=DOCS_DIR / "CLIENT_TECHNICAL_HANDOFF_RU.md",
            output_path=OUTPUT_DIR / "CLIENT_TECHNICAL_HANDOFF_RU.pdf",
            title="Техническая документация проекта GeoProperty Scout QLD",
            cover_label="Technical Handoff Document",
            audience="Новый разработчик, интегратор, технический подрядчик",
            summary="Полный технический пакет по архитектуре, структуре, интеграциям, клиентской инфраструктуре и сопровождению проекта после передачи.",
            handoff_points=(
                "Исходный код проекта и структура репозитория.",
                "Техническая архитектура backend, AI-агентов, use cases и adapters.",
                "Клиентская GCP-инфраструктура: Cloud Run, Firestore, Pub/Sub, Secret Manager.",
                "Интеграции Google Sheets, Google Drive и Telegram.",
                "Конфигурационная поверхность runtime и handoff-контекст для нового разработчика.",
            ),
        ),
        DocumentJob(
            source_path=DOCS_DIR / "CLIENT_PROJECT_DESCRIPTION_RU.md",
            output_path=OUTPUT_DIR / "CLIENT_PROJECT_DESCRIPTION_RU.pdf",
            title="Полное описание проекта GeoProperty Scout QLD для клиента",
            cover_label="Документ передачи проекта",
            audience="Клиент",
            summary="Клиенту передается понятное описание назначения системы, рабочего сценария, состава переданного решения и его текущего эксплуатационного состояния.",
            handoff_points=(
                "Рабочий контур проекта на инфраструктуре Клиента.",
                "Пользовательский сценарий через Telegram, Google Sheets и Google Drive.",
                "Описание функций системы и формируемого результата.",
                "Состав решения, которое передается Клиенту.",
                "Текущее эксплуатационное состояние проекта на момент передачи.",
            ),
        ),
    )
    for job in jobs:
        build_pdf(job, styles)
        print(f"Built: {job.output_path}")


if __name__ == "__main__":
    main()
