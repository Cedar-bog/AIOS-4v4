"""将项目 Markdown 报告转换为可由 XeLaTeX 编译的 LaTeX 源码。

设计目标：
- 使用 ctexart（fontset=windows），支持中文、表格、代码块、图片与目录；
- 标题保留 Markdown 中已有的编号（如“一、”“1.1”），不重复自动编号；
- 宽表自动缩放到版心，长文本表格使用 tabularx 自动换行；
- 仅依赖 TeX Live / TinyTeX 常见宏包。

用法：
    python -m benchmark.report_latex docs-4v4/面向混合负载的AIOS请求调度优化（长版）.md docs-4v4/面向混合负载的AIOS请求调度优化（长版）.tex
"""

import argparse
import re
from pathlib import Path
from typing import List, Optional, Tuple

INLINE_RE = re.compile(r"(\*\*.+?\*\*|`[^`]+`|(?<!\*)\*(?!\*)[^*\n]+\*(?!\*))")
TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$")
ORDERED_RE = re.compile(r"^(\d+)\.\s+(.*)$")
BRACKET_RE = re.compile(r"^\[(\d+)\]\s+(.*)$")
BULLET_RE = re.compile(r"^[-*+]\s+(.*)$")
IMAGE_RE = re.compile(r"^!\[(.*?)\]\((.*?)\)\s*$")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
HEADING_RE = re.compile(r"^(#{1,4})\s+(.*)$")

LATEX_SPECIALS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}

MATH_SYMBOLS = {
    "±": r"$\pm$",
    "×": r"$\times$",
    "→": r"$\rightarrow$",
    "≥": r"$\geq$",
    "≤": r"$\leq$",
    "−": r"$-$",
    "≈": r"$\approx$",
    "≠": r"$\neq$",
    "ρ": r"$\rho$",
    "λ": r"$\lambda$",
    "μ": r"$\mu$",
    "σ": r"$\sigma$",
    "Δ": r"$\Delta$",
}


def escape_text(text: str) -> str:
    out: List[str] = []
    for ch in text:
        if ch in LATEX_SPECIALS:
            out.append(LATEX_SPECIALS[ch])
        elif ch in MATH_SYMBOLS:
            out.append(MATH_SYMBOLS[ch])
        else:
            out.append(ch)
    return "".join(out)


def escape_code(text: str) -> str:
    out: List[str] = []
    for ch in text:
        if ch in LATEX_SPECIALS:
            out.append(LATEX_SPECIALS[ch])
        else:
            out.append(ch)
        if ch in ("/", "_", "."):
            out.append(r"\allowbreak{}")
    return "".join(out)


def render_inline(text: str) -> str:
    text = LINK_RE.sub(lambda m: f"{m.group(1)}（{m.group(2)}）", text)
    parts: List[str] = []
    for piece in INLINE_RE.split(text):
        if not piece:
            continue
        if piece.startswith("**") and piece.endswith("**") and len(piece) >= 4:
            parts.append(r"\textbf{" + render_inline(piece[2:-2]) + "}")
        elif piece.startswith("`") and piece.endswith("`") and len(piece) >= 2:
            parts.append(r"\texttt{" + escape_code(piece[1:-1]) + "}")
        elif piece.startswith("*") and piece.endswith("*") and len(piece) >= 2:
            parts.append(r"\textit{" + render_inline(piece[1:-1]) + "}")
        else:
            parts.append(escape_text(piece))
    return "".join(parts)


def parse_table_row(line: str) -> List[str]:
    text = line.strip()
    if text.startswith("|"):
        text = text[1:]
    if text.endswith("|"):
        text = text[:-1]
    return [cell.strip() for cell in text.split("|")]


def display_len(text: str) -> int:
    return sum(2 if ord(ch) > 0x2E80 else 1 for ch in text)


def render_table(header: List[str], rows: List[List[str]], caption: str = "") -> List[str]:
    ncols = len(header)
    max_lens = []
    for col in range(ncols):
        cells = [header[col]] + [row[col] if col < len(row) else "" for row in rows]
        max_lens.append(max(display_len(cell) for cell in cells))
    has_long_text = any(length > 26 for length in max_lens) and ncols <= 6
    out: List[str] = [r"\begin{table}[H]\centering"]
    if caption:
        out.append(r"\caption*{" + render_inline(caption) + "}")

    def cell_row(cells: List[str]) -> str:
        rendered = [render_inline(cell) for cell in cells]
        return " & ".join(rendered) + r" \\"

    if has_long_text:
        spec = "".join(
            r">{\raggedright\arraybackslash}X" if length > 14 else "c"
            for length in max_lens
        )
        out.append(r"\small")
        out.append(r"\begin{tabularx}{\linewidth}{" + spec + "}")
        out.append(r"\toprule")
        out.append(cell_row(header))
        out.append(r"\midrule")
        for row in rows:
            out.append(cell_row(row))
        out.append(r"\bottomrule")
        out.append(r"\end{tabularx}")
        out.append(r"\end{table}")
        return out

    tab = [
        r"\begin{tabular}{" + "c" * ncols + "}",
        r"\toprule",
        cell_row(header),
        r"\midrule",
        *[cell_row(row) for row in rows],
        r"\bottomrule",
        r"\end{tabular}",
    ]
    if ncols >= 7 or max(max_lens) > 22:
        # 包在 resizebox 里，避免超出 A4 版心
        out.append(r"\resizebox{\linewidth}{!}{%")
        out.extend(tab)
        out.append("}")
    else:
        out.append(r"\small")
        out.extend(tab)
    out.append(r"\end{table}")
    return out


def render_heading(level: int, title: str) -> List[str]:
    cmd = {2: "section", 3: "subsection", 4: "subsubsection"}[level]
    rendered = render_inline(title)
    return [
        r"\phantomsection",
        f"\\{cmd}*{{{rendered}}}",
        f"\\addcontentsline{{toc}}{{{cmd}}}{{{rendered}}}",
    ]


def render_paragraph(lines: List[str]) -> str:
    return render_inline(" ".join(line.strip() for line in lines))


def convert(md_path: Path, out_path: Path, toc: bool = True) -> None:
    lines = md_path.read_text(encoding="utf-8").splitlines()
    base_dir = md_path.parent
    title = ""
    front: List[str] = []
    body: List[str] = []
    pending_caption: Optional[str] = None

    i = 0
    in_front = True
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if in_front:
            heading = HEADING_RE.match(stripped)
            if heading and len(heading.group(1)) == 1 and not title:
                title = heading.group(2).strip()
                i += 1
                continue
            if TABLE_SEP_RE.match(stripped) or stripped in ("---", "***", "___"):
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
                front.extend(render_table(header, rows))
                continue
            if stripped and not stripped.startswith("##") and not stripped.startswith("<!--"):
                front.append(render_inline(stripped) + r" \\[4pt]")
                i += 1
                continue
            if stripped.startswith("## ") or stripped.startswith("<!--"):
                in_front = False
            else:
                i += 1
                continue

        if not stripped:
            i += 1
            continue

        if stripped.startswith("**表") and stripped.endswith("**"):
            pending_caption = stripped[2:-2]
            i += 1
            continue

        if stripped.startswith("```"):
            code_lines: List[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            body.append(r"\begin{codeblock}")
            body.extend(code_lines)
            body.append(r"\end{codeblock}")
            body.append("")
            continue

        if stripped.startswith("<!--"):
            while i < len(lines) and "-->" not in lines[i]:
                i += 1
            i += 1
            continue

        heading = HEADING_RE.match(stripped)
        if heading:
            level = len(heading.group(1))
            title_text = heading.group(2).strip()
            if level == 1:
                # 仅可能出现在附录/正文中的一级标题，按 section 处理
                level = 2
            body.extend(render_heading(level, title_text))
            body.append("")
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
            body.extend(render_table(header, rows, pending_caption or ""))
            pending_caption = None
            body.append("")
            continue

        image = IMAGE_RE.match(stripped)
        if image:
            alt, target = image.group(1), image.group(2)
            image_path = Path(target)
            if not image_path.is_absolute():
                image_path = (base_dir / image_path).resolve()
            if image_path.exists():
                body.extend([
                    r"\begin{figure}[H]",
                    r"\centering",
                    f"\\includegraphics[width=0.96\\linewidth]{{{target}}}",
                    f"\\caption*{{{render_inline(alt)}}}",
                    r"\end{figure}",
                ])
            else:
                body.append(
                    r"\begin{center}\fcolorbox{gray}{gray!10}{" +
                    escape_text(f"图片缺失：{alt or target}") + r"}\end{center}"
                )
            body.append("")
            i += 1
            continue

        if stripped in ("---", "***", "___"):
            body.append(r"\par\noindent\rule{\linewidth}{0.4pt}\par")
            body.append("")
            i += 1
            continue

        if stripped.startswith(">"):
            quote_lines: List[str] = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            body.extend([
                r"\begin{quote}",
                render_paragraph(quote_lines),
                r"\end{quote}",
            ])
            body.append("")
            continue

        bullet = BULLET_RE.match(stripped)
        if bullet:
            items: List[List[str]] = []
            while i < len(lines):
                current = lines[i].strip()
                m = BULLET_RE.match(current)
                if m:
                    items.append([m.group(1)])
                    i += 1
                elif current and lines[i].startswith((" ", "\t")):
                    if items:
                        items[-1].append(current)
                    i += 1
                else:
                    break
            body.append(r"\begin{itemize}")
            for item in items:
                body.append(r"\item " + render_paragraph(item))
            body.append(r"\end{itemize}")
            body.append("")
            continue

        ordered = ORDERED_RE.match(stripped)
        if ordered:
            start = int(ordered.group(1))
            items = []
            while i < len(lines):
                current = lines[i].strip()
                m = ORDERED_RE.match(current)
                if m:
                    items.append([m.group(2)])
                    i += 1
                elif current and lines[i].startswith((" ", "\t")):
                    if items:
                        items[-1].append(current)
                    i += 1
                else:
                    break
            body.append(f"\\begin{{enumerate}}[label=\\arabic*., start={start}]")
            for item in items:
                body.append(r"\item " + render_paragraph(item))
            body.append(r"\end{enumerate}")
            body.append("")
            continue

        bracketed = BRACKET_RE.match(stripped)
        if bracketed:
            start = int(bracketed.group(1))
            items = []
            while i < len(lines):
                current = lines[i].strip()
                m = BRACKET_RE.match(current)
                if m:
                    items.append([m.group(2)])
                    i += 1
                elif current and lines[i].startswith((" ", "\t")):
                    if items:
                        items[-1].append(current)
                    i += 1
                else:
                    break
            body.append(r"{\raggedright")
            body.append(f"\\begin{{enumerate}}[label={{[\\arabic*]}}, start={start}, leftmargin=3em]")
            for item in items:
                body.append(r"\item " + render_paragraph(item))
            body.append(r"\end{enumerate}}")
            body.append("")
            continue

        paragraph = [line]
        i += 1
        while i < len(lines):
            nxt = lines[i]
            ns = nxt.strip()
            if not ns:
                break
            if HEADING_RE.match(ns) or ns.startswith("```") or ns.startswith("|") \
                    or ns.startswith("<!--") or ns.startswith(">") \
                    or IMAGE_RE.match(ns) or BULLET_RE.match(ns) or ORDERED_RE.match(ns) \
                    or BRACKET_RE.match(ns) \
                    or ns in ("---", "***", "___") or TABLE_SEP_RE.match(ns):
                break
            paragraph.append(nxt)
            i += 1
        body.append(render_paragraph(paragraph))
        body.append("")

    metadata_tex = "\n".join(front)
    title_tex = escape_text(title)
    preamble = rf"""\documentclass[UTF8,fontset=windows,11pt,a4paper]{{ctexart}}
\usepackage[margin=2.4cm,top=2.3cm,bottom=2.3cm]{{geometry}}
\usepackage{{graphicx}}
\usepackage{{booktabs}}
\usepackage{{tabularx}}
\usepackage{{array}}
\usepackage{{float}}
\usepackage{{xcolor}}
\usepackage{{fancyhdr}}
\usepackage{{caption}}
\usepackage{{titlesec}}
\usepackage{{enumitem}}
\usepackage{{fancyvrb}}
\usepackage{{amsmath,amssymb}}
\usepackage{{hyperref}}
\hypersetup{{colorlinks=true,linkcolor=blue!45!black,urlcolor=blue!45!black,citecolor=blue!45!black,
  pdftitle={{{title_tex}}},pdfauthor={{顶尖 4v4}}}}
\setlength{{\parindent}}{{2em}}
\setlength{{\parskip}}{{0.35em}}
\linespread{{1.22}}
\setlength{{\emergencystretch}}{{3em}}
\sloppy
\DefineVerbatimEnvironment{{codeblock}}{{Verbatim}}{{fontsize=\small,frame=single,framesep=4pt,rulecolor=\color{{gray!50}}}}
\captionsetup{{font=small,labelfont=bf}}
\titleformat{{\section}}{{\Large\bfseries\color{{blue!35!black}}}}{{}}{{0em}}{{}}[\vspace{{-0.4em}}\rule{{\linewidth}}{{0.5pt}}]
\titleformat{{\subsection}}{{\large\bfseries\color{{blue!35!black}}}}{{}}{{0em}}{{}}[\vspace{{-0.4em}}]
\titleformat{{\subsubsection}}{{\normalsize\bfseries\color{{black}}}}{{}}{{0em}}{{}}[\vspace{{-0.4em}}]
\titlespacing*{{\section}}{{0pt}}{{1.2em}}{{0.7em}}
\titlespacing*{{\subsection}}{{0pt}}{{0.9em}}{{0.5em}}
\titlespacing*{{\subsubsection}}{{0pt}}{{0.7em}}{{0.4em}}
\pagestyle{{fancy}}
\fancyhf{{}}
\fancyhead[L]{{\small {title_tex}}}
\fancyhead[R]{{\small 顶尖 4v4}}
\fancyfoot[C]{{\small\thepage}}
\renewcommand{{\headrulewidth}}{{0.4pt}}
\fancypagestyle{{plain}}{{\fancyhf{{}}\fancyfoot[C]{{\small\thepage}}\renewcommand{{\headrulewidth}}{{0pt}}}}
\setlist[itemize]{{leftmargin=2.2em,itemsep=0.15em,topsep=0.25em}}
\setlist[enumerate]{{leftmargin=2.2em,itemsep=0.15em,topsep=0.25em}}
\begin{{document}}
\begin{{titlepage}}
\centering
\vspace*{{3.2cm}}
{{\Huge\bfseries\color{{blue!35!black}} {title_tex}\par}}
\vspace{{1.3cm}}
{{\large {metadata_tex}\par}}
\vfill
\end{{titlepage}}
""" + ("\\tableofcontents\n\\clearpage\n" if toc else "")
    footer = "\n\\end{document}\n"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(preamble + "\n".join(body) + footer, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--no-toc", action="store_true", help="不生成目录页")
    args = parser.parse_args()
    convert(args.input, args.output, toc=not args.no_toc)
    print(f"written {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
