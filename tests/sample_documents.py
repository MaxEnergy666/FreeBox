from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw
from pypdf import PdfWriter


def write_pdf(path: Path, widths: tuple[int, ...], *, password: str | None = None) -> None:
    writer = PdfWriter()
    for width in widths:
        writer.add_blank_page(width=width, height=800)
    if password is not None:
        writer.encrypt(password)
    with path.open("wb") as stream:
        writer.write(stream)


def write_sample(path: Path) -> None:
    """Create a two-page test document using only synthetic content."""
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(11)
    normal.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    for level in ("Title", "Heading 1"):
        style = document.styles[level]
        style.font.name = "Microsoft YaHei"
        style.font.color.rgb = RGBColor.from_string("16574F")
        style.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    section = document.sections[0]
    section.header.paragraphs[0].text = "FreeBox 离线转换验证"
    section.footer.paragraphs[0].text = "版式检查 · Layout reference"

    document.add_heading("项目进展简报", level=0)
    document.add_paragraph("中文内容保留。 English text stays readable.")
    document.add_paragraph("这份样张用于检查文字、表格、插图、页眉、页脚和分页。")
    table = document.add_table(rows=0, cols=3)
    table.style = "Light Shading Accent 1"
    for row in (
        ("工具", "状态", "样本数"),
        ("Word 转 PDF", "验证中", "2"),
        ("文件保留", "已检查", "2"),
    ):
        for cell, text in zip(table.add_row().cells, row, strict=True):
            cell.text = text

    document.add_heading("插图", level=1)
    graphic = Image.new("RGB", (860, 290), "#e8f4ef")
    draw = ImageDraw.Draw(graphic)
    for index, (width, color) in enumerate(((450, "#167b6e"), (620, "#42a492"), (335, "#07574e"))):
        y = 44 + 75 * index
        draw.rounded_rectangle((62, y, 798, y + 44), radius=13, fill="#ffffff")
        draw.rounded_rectangle((62, y, 62 + width, y + 44), radius=13, fill=color)
    image = BytesIO()
    graphic.save(image, format="PNG")
    image.seek(0)
    document.add_picture(image, width=Inches(5.5))
    document.add_paragraph("图 1  格式转换样张")

    document.add_page_break()
    document.add_heading("第二页校验", level=1)
    document.add_paragraph("Second page. 这是一段跨页验证文本。")
    document.save(path)
