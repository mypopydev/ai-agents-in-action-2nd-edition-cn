#!/usr/bin/env python3
"""培训材料构建器：以 course.json 为唯一章序来源，生成课件/实验/议程/讲师版 PDF。

用法（在 training/ 下执行）：
    python3 scripts/build.py sample
    python3 scripts/build.py slides
    python3 scripts/build.py chapter --chapter 3
    python3 scripts/build.py labs
    python3 scripts/build.py agenda
    python3 scripts/build.py instructor
    python3 scripts/build.py all
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
COURSE = json.loads((ROOT / "course.json").read_text(encoding="utf-8"))
BUILD = ROOT / "build"
DIST = ROOT / "dist"


def ensure_dirs() -> None:
    BUILD.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)


def compile_tex(name: str, tex: str, notes: bool = False) -> pathlib.Path:
    """写主 tex 到 build/，用 latexmk 编译，把 PDF 复制到 dist/。"""
    ensure_dirs()
    main = BUILD / f"{name}.tex"
    main.write_text(tex, encoding="utf-8")
    cmd = [
        "latexmk", "-xelatex", "-interaction=nonstopmode",
        "-halt-on-error", "-file-line-error",
        f"-outdir={BUILD}", f"-jobname={name}", str(main),
    ]
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    pdf = BUILD / f"{name}.pdf"
    if proc.returncode != 0 or not pdf.exists():
        print(f"[FAIL] {name}", file=sys.stderr)
        print(proc.stdout[-3000:], file=sys.stderr)
        print(proc.stderr[-1000:], file=sys.stderr)
        raise SystemExit(1)
    out = DIST / f"{name}.pdf"
    shutil.copyfile(pdf, out)
    print(f"[OK]   {out.relative_to(ROOT)}")
    return out


def slides_preamble(notes: bool = False) -> str:
    note_opt = "\\setbeameroption{show notes}\n" if notes else ""
    return (
        "\\documentclass[aspectratio=169]{beamer}\n"
        "\\input{common/preamble.tex}\n"
        "\\input{common/slides-style.tex}\n"
        + note_opt
        + "\\begin{document}\n"
    )


def title_frame(subtitle: str = "") -> str:
    c = COURSE["course"]
    sub = subtitle or c["subtitle"]
    return (
        "\\titleframe{" + c["title"] + "}{" + sub + "}\n"
    )


def toc_frame() -> str:
    """合订版目录页（章级）：列 11 章，与章过渡页一一对应。"""
    return "\\begin{frame}[allowframebreaks]{课程目录}\\small\\tableofcontents\\end{frame}\n"


def chapter_section(ch: dict) -> str:
    r"""在 \input 前发出章级 \section，使 Beamer 写入目录项与 PDF 书签。"""
    return f"\\section{{第 {ch['num']} 章　{ch['title']}}}\n"


def build_slides(chapters: list[dict], name: str, notes: bool = False) -> pathlib.Path:
    tex = slides_preamble(notes) + title_frame() + toc_frame()
    for ch in chapters:
        tex += chapter_section(ch) + f"\\input{{{ch['slides']}}}\n"
    tex += "\\end{document}\n"
    return compile_tex(name, tex, notes)


def build_chapter(ch_num: int, notes: bool = False) -> pathlib.Path:
    ch = next((c for c in COURSE["chapters"] if c["num"] == ch_num), None)
    if ch is None:
        raise SystemExit(f"未找到第 {ch_num} 章（course.json）")
    tex = slides_preamble(notes) + title_frame(f"第 {ch['num']} 章　{ch['title']}")
    tex += f"\\input{{{ch['slides']}}}\n\\end{{document}}\n"
    return compile_tex(f"slides-ch{ch_num:02d}", tex, notes)


def build_labs(ids: list[str] | None = None) -> list[pathlib.Path]:
    labs = COURSE["labs"]
    if ids is not None:
        labs = [l for l in labs if l["id"] in ids]
    else:
        labs = [l for l in labs if (ROOT / l["file"]).exists()]
    outs = []
    for lab in labs:
        src = ROOT / lab["file"]
        if not src.exists():
            print(f"[SKIP] {lab['id']}（尚未编写）")
            continue
        tex = (
            "\\documentclass[UTF8]{ctexbook}\n"
            "\\input{common/preamble.tex}\n"
            "\\input{common/docs-style.tex}\n"
            f"\\begin{{document}}\n\\input{{{lab['file']}}}\n\\end{{document}}\n"
        )
        outs.append(compile_tex(lab["id"], tex))
    return outs


def build_agenda() -> pathlib.Path:
    tex = (
        "\\documentclass[UTF8]{ctexart}\n"
        "\\input{common/preamble.tex}\n"
        "\\input{common/docs-style.tex}\n"
        "\\begin{document}\n\\input{agenda/agenda.tex}\n\\end{document}\n"
    )
    return compile_tex("agenda", tex)


def build_instructor(chapters: list[dict]) -> pathlib.Path:
    tex = slides_preamble(notes=True) + title_frame("讲师备注版") + toc_frame()
    for ch in chapters:
        tex += chapter_section(ch) + f"\\input{{{ch['slides']}}}\n"
    tex += "\\end{document}\n"
    return compile_tex("instructor", tex)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", choices=["sample", "slides", "chapter", "labs", "agenda", "instructor", "all"])
    ap.add_argument("--chapter", type=int, help="chapter 目标使用的章号")
    args = ap.parse_args()

    chapters = COURSE["chapters"]
    sample_chapters = [c for c in chapters if c["sample"]]
    ready_chapters = [c for c in chapters if (ROOT / c["slides"]).exists()]
    sample_labs = [l["id"] for l in COURSE["labs"] if l["stage"] == 1]

    if args.target == "sample":
        build_slides(sample_chapters, "slides-sample")
        build_labs(sample_labs)
        build_agenda()
        build_instructor(sample_chapters)
    elif args.target == "slides":
        build_slides(ready_chapters, "slides-full")
        for ch in ready_chapters:
            build_chapter(ch["num"])
    elif args.target == "chapter":
        if args.chapter is None:
            raise SystemExit("chapter 目标需要 --chapter N")
        build_chapter(args.chapter)
    elif args.target == "labs":
        build_labs()
    elif args.target == "agenda":
        build_agenda()
    elif args.target == "instructor":
        build_instructor(ready_chapters)
    elif args.target == "all":
        build_slides(ready_chapters, "slides-full")
        for ch in ready_chapters:
            build_chapter(ch["num"])
        build_labs()
        build_agenda()
        build_instructor(ready_chapters)


if __name__ == "__main__":
    main()
