"""将项目 Markdown 报告转换为排版良好的 DOCX（使用系统 Python 的 python-docx）。

支持本项目报告用到的子集：标题、段落、行内粗体/代码、无序/有序列表、引用、
表格、围栏代码块、图片与分隔线。仅做确定性转换，不修改内容。
"""

import argparse
import re
from pathlib import Path
from typing import List, Optional

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")
ORDERED_RE = re.compile(r"^(\d+)\.\s+(.*)$")
BULLET_RE = re.compile(r"^[-*+]\s+(.*)$")
IMAGE_RE = re.compile(r"^!\[(.*?)\]\((.*?)\)\s*$")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")


def set_cell_shading(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def set_run_font(run, name: str = "Microsoft YaHei", size: Optional[float] = None,
                 bold: Optional[bool] = None, color: Optional[RGBColor] = None) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    rfonts.set(qn("w:eastAsia"), name)
    rfonts.set(qn("w:ascii"), name)
    rfonts.set(qn("w:hAnsi"), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def add_inline(paragraph, text: str, size: float = 10.5, bold: bool = False,
               color: Optional[RGBColor] = None) -> None:
    text = LINK_RE.sub(lambda m: f"{m.group(1)}（{m.group(2)}）", text)
    for part in INLINE_RE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) >= 4:
            run = paragraph.add_run(part[2:-2])
            set_run_font(run, size=size, bold=True, color=color)
        elif part.startswith("`") and part.endswith("`") and len(part) >= 2:
            run = paragraph.add_run(part[1:-1])
            set_run_font(run, name="Consolas", size=size - 0.5, bold=bold, color=color)
        else:
            run = paragraph.add_run(part)
            set_run_font(run, size=size, bold=bold, color=color)


def add_page_number_footer(section) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    set_run_font(run, size=9, color=RGBColor(0x66, 0x66, 0x66))
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)


def configure_document() -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.2)
    sec.left_margin = Cm(2.4)
    sec.right_margin = Cm(2.4)
    add_page_number_footer(sec)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Microsoft YaHei"
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    normal.paragraph_format.line_spacing = 1.3
    normal.paragraph_format.space_after = Pt(4)

    heading_specs = {
        "Heading 1": (18, RGBColor(0x11, 0x2B, 0x4A)),
        "Heading 2": (14, RGBColor(0x1B, 0x4F, 0x72)),
        "Heading 3": (12, RGBColor(0x1B, 0x4F, 0x72)),
        "Heading 4": (11, RGBColor(0x33, 0x33, 0x33)),
    }
    for name, (size, color) in heading_specs.items():
        style = styles[name]
        style.font.name = "Microsoft YaHei"
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = color
        style.element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
        style.paragraph_format.space_before = Pt(10 if name != "Heading 1" else 0)
        style.paragraph_format.space_after = Pt(5)
    return doc


def add_code_block(doc: Document, lines: List[str]) -> None:
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = table.cell(0, 0)
    set_cell_shading(cell, "F4F6F8")
    cell.text = ""
    first = True
    for line in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        run = p.add_run(line if line else " ")
        set_run_font(run, name="Consolas", size=8.5, color=RGBColor(0x22, 0x22, 0x22))
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def parse_table_row(line: str) -> List[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def add_table(doc: Document, header: List[str], rows: List[List[str]]) -> None:
    table = doc.add_table(rows=1 + len(rows), cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for col, text in enumerate(header):
        cell = table.cell(0, col)
        set_cell_shading(cell, "DCE6F1")
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        add_inline(p, text, size=8.5, bold=True)
    for r_index, row in enumerate(rows, start=1):
        for col in range(len(header)):
            cell = table.cell(r_index, col)
            text = row[col] if col < len(row) else ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            add_inline(p, text, size=8.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)


def add_image(doc: Document, alt: str, target: str, base_dir: Path) -> None:
    image_path = Path(target)
    if not image_path.is_absolute():
        image_path = (base_dir / image_path).resolve()
    if not image_path.exists():
        p = doc.add_paragraph()
        add_inline(p, f"[图片缺失：{alt or target}]", size=9, color=RGBColor(0x99, 0x33, 0x33))
        return
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.add_picture(str(image_path), width=Inches(6.1))
    if alt:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_inline(cap, alt, size=8.5, color=RGBColor(0x55, 0x55, 0x55))


def convert(md_path: Path, out_path: Path) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    doc = configure_document()
    base_dir = md_path.parent
    i = 0
    seen_title = False
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("```"):
            code_lines = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            add_code_block(doc, code_lines)
            continue
        if stripped.startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue
        heading = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if heading:
            level = len(heading.group(1))
            text = heading.group(2).strip()
            if level == 1 and not seen_title:
                seen_title = True
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(6)
                p.paragraph_format.space_after = Pt(8)
                run = p.add_run(text)
                set_run_font(run, size=20, bold=True, color=RGBColor(0x11, 0x2B, 0x4A))
            else:
                p = doc.add_heading("", level=level)
                add_inline(p, text, size={1: 18, 2: 14, 3: 12, 4: 11}[level], bold=True,
                           color={1: RGBColor(0x11, 0x2B, 0x4A), 2: RGBColor(0x1B, 0x4F, 0x72),
                                  3: RGBColor(0x1B, 0x4F, 0x72), 4: RGBColor(0x33, 0x33, 0x33)}[level])
            i += 1
            continue
        if TABLE_SEP_RE.match(stripped):
            i += 1
            continue
        if stripped.startswith("|") and stripped.endswith("|"):
            header = parse_table_row(stripped)
            rows: List[List[str]] = []
            i += 1
            if i < len(lines) and TABLE_SEP_RE.match(lines[i].strip()):
                i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(parse_table_row(lines[i]))
                i += 1
            add_table(doc, header, rows)
            continue
        image = IMAGE_RE.match(stripped)
        if image:
            add_image(doc, image.group(1), image.group(2), base_dir)
            i += 1
            continue
        if stripped in ("---", "***", "___"):
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(2)
            i += 1
            continue
        if stripped.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            add_inline(p, " ".join(quote_lines), size=10, color=RGBColor(0x44, 0x44, 0x44))
            continue
        bullet = BULLET_RE.match(stripped)
        ordered = ORDERED_RE.match(stripped)
        if bullet:
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, bullet.group(1))
            i += 1
            continue
        if ordered:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.first_line_indent = Cm(-0.55)
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, f"{ordered.group(1)}.  {ordered.group(2)}")
            i += 1
            continue
        p = doc.add_paragraph()
        add_inline(p, stripped)
        i += 1
    doc.core_properties.title = lines[0].lstrip("# ").strip() if lines else ""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    convert(args.input, args.output)
    print(f"written {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
