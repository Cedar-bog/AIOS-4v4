"""把 `docs-4v4/figures-v2/*.png` 按图题所在页插入 office-pdf 生成的报告 PDF。

**为什么需要这个脚本**：office-pdf 的 `convert_to_pdf` 在本环境下会静默丢弃 Markdown 图片
（已用单图 `_imgtest.md` → `_imgtest.pdf` 验证：引用 69 KB 的 PNG，产物 0 个 `/Subtype /Image`），
而 office-pdf 的编辑类工具（`place_image` / `insert_blank_pages` / `start_pdf_draft`）在本会话
一律返回 `QODER_OFFICE_PDF_DRAFT_CONTEXT_REQUIRED`。因此图版页由本脚本离线生成并按页插入。

做法：为每张图生成一个与正文页面同尺寸的单页 PDF（图像以 Flate 压缩的 DeviceRGB XObject 嵌入），
再用 `pypdf` 把该页插到「含该图题文字的页」之后。不修改正文页，不重排任何文字。

用法（在仓库根目录）：

```bash
PYTHONUTF8=1 python -m benchmark.report_pdf_figures \
  --pdf build_report/最终报告_v8.pdf --out build_report/最终报告_v9.pdf
```
"""

from __future__ import annotations

import argparse
import zlib
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from PIL import Image
from pypdf import PdfReader, PdfWriter

FIGURES: Tuple[Tuple[str, str], ...] = (
    ("图 5-1", "mechanism_ablation.png"),
    ("图 5-2", "policy_tradeoff.png"),
    ("图 5-3", "sensitivity.png"),
    ("图 5-4", "trace_code_tradeoff.png"),
    ("图 5-5", "trace_conv_tradeoff.png"),
)
DEFAULT_FIGURES_DIR = Path("docs-4v4/figures-v2")
MARGIN = 54.0
RASTER_SCALE = 2.0


def _num(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return text or "0"


def _single_page_pdf(payload: bytes, px_w: int, px_h: int, disp_w: float, disp_h: float,
                     x0: float, y0: float, page_w: float, page_h: float) -> bytes:
    content = f"q\n{_num(disp_w)} 0 0 {_num(disp_h)} {_num(x0)} {_num(y0)} cm\n/Im0 Do\nQ\n".encode("ascii")
    image_obj = (
        f"<< /Type /XObject /Subtype /Image /Width {px_w} /Height {px_h} "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /FlateDecode /Length {len(payload)} >>"
    ).encode("ascii") + b"\nstream\n" + payload + b"\nendstream"
    content_obj = f"<< /Length {len(content)} >>".encode("ascii") + b"\nstream\n" + content + b"endstream"
    objects: List[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {_num(page_w)} {_num(page_h)}] "
         f"/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>").encode("ascii"),
        image_obj,
        content_obj,
    ]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: List[int] = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode("ascii") + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode("ascii")
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode("ascii")
    return bytes(out)


def build_figure_page(png_path: Path, page_w: float, page_h: float) -> bytes:
    image = Image.open(png_path).convert("RGB")
    disp_w = page_w - 2.0 * MARGIN
    disp_h = disp_w * image.height / image.width
    px_w = max(1, int(round(disp_w * RASTER_SCALE)))
    px_h = max(1, int(round(disp_w * RASTER_SCALE * image.height / image.width)))
    resized = image.resize((px_w, px_h), Image.LANCZOS)
    payload = zlib.compress(resized.tobytes(), 9)
    x0 = MARGIN
    y0 = page_h - MARGIN - disp_h
    return _single_page_pdf(payload, px_w, px_h, disp_w, disp_h, x0, y0, page_w, page_h)


def _page_text(page) -> str:
    try:
        text = page.extract_text() or ""
    except Exception:  # 提取失败时交由调用方报错
        return ""
    return "".join(text.split())


def find_anchor_pages(reader: PdfReader) -> Dict[str, int]:
    texts = [_page_text(page) for page in reader.pages]
    anchors: Dict[str, int] = {}
    for caption, _ in FIGURES:
        needle = "".join(caption.split())
        hits = [index for index, text in enumerate(texts) if needle in text]
        if not hits:
            raise SystemExit(f"未能在 PDF 中定位图题「{caption}」，请改用 --anchor-map 显式指定页码")
        anchors[caption] = hits[0]
    return anchors


def parse_anchor_map(raw: Optional[str]) -> Dict[str, int]:
    if not raw:
        return {}
    mapping: Dict[str, int] = {}
    for item in raw.split(","):
        caption, _, page = item.partition("=")
        mapping[caption.strip()] = int(page) - 1
    return mapping


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True, help="office-pdf 生成的正文 PDF")
    parser.add_argument("--out", type=Path, required=True, help="插入图版页后的输出 PDF（不得与 --pdf 相同）")
    parser.add_argument("--figures-dir", type=Path, default=DEFAULT_FIGURES_DIR)
    parser.add_argument("--anchor-map", default=None,
                        help="可选：形如 '图 5-1=9,图 5-2=12' 的 1-based 可见页码映射，用于自动定位失败时兜底")
    args = parser.parse_args(argv)
    if args.pdf.resolve() == args.out.resolve():
        raise SystemExit("--out 不得与 --pdf 相同")

    reader = PdfReader(str(args.pdf))
    anchors = find_anchor_pages(reader)
    anchors.update(parse_anchor_map(args.anchor_map))

    first = reader.pages[0]
    page_w = float(first.mediabox.width)
    page_h = float(first.mediabox.height)

    figure_pages: Dict[int, List[str]] = {}
    for caption, filename in FIGURES:
        png_path = args.figures_dir / filename
        if not png_path.exists():
            raise SystemExit(f"缺少图片 {png_path}")
        anchor = anchors[caption]
        figure_pages.setdefault(anchor, []).append(str(png_path))

    writer = PdfWriter()
    inserted: List[Tuple[str, int]] = []
    for index, page in enumerate(reader.pages):
        writer.add_page(page)
        for png_path in figure_pages.get(index, []):
            data = build_figure_page(Path(png_path), page_w, page_h)
            tmp = args.out.parent / (Path(png_path).stem + ".figpage.pdf")
            tmp.write_bytes(data)
            figure_reader = PdfReader(str(tmp))
            writer.add_page(figure_reader.pages[0])
            tmp.unlink()
            inserted.append((png_path, index + 1))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("wb") as fh:
        writer.write(fh)

    check = PdfReader(str(args.out))
    n_images = sum(1 for page in check.pages if page.images)
    print(f"[report_pdf_figures] 正文页 {len(reader.pages)} → 输出页 {len(check.pages)}，"
          f"含图像的页 {n_images}")
    for png_path, page_number in inserted:
        print(f"[report_pdf_figures] {png_path} 插入在原第 {page_number} 页之后")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
