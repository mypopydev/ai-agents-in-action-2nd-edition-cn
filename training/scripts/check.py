#!/usr/bin/env python3
"""培训材料静态与 PDF 质量检查；并回归原书 47 项基线。

用法（在 training/ 下执行）：
    python3 scripts/check.py refs
    python3 scripts/check.py pdf
    python3 scripts/check.py baseline
    python3 scripts/check.py all
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT.parent
COURSE = json.loads((ROOT / "course.json").read_text(encoding="utf-8"))
BUILD = ROOT / "build"
DIST = ROOT / "dist"


def check_refs() -> int:
    bad = []
    for ch in COURSE["chapters"]:
        f = ch["figures"]
        for i in range(1, f["count"] + 1):
            p = REPO / "images" / f"{f['prefix']}{i:02d}_Lanham4.png"
            if not p.exists():
                bad.append(f"缺图：{p.relative_to(REPO)}")
        if ch["code_dir"]:
            for cf in ch["code_files"]:
                p = REPO / "code" / ch["code_dir"] / cf
                if not p.exists():
                    bad.append(f"缺代码：{p.relative_to(REPO)}")
        if not (REPO / "cn-book" / ch["source"]).exists():
            bad.append(f"缺书稿：{ch['source']}")
        if not (ROOT / ch["slides"]).exists():
            bad.append(f"缺课件源：{ch['slides']}（尚未编写属预期）")
    for a in COURSE["appendices"]:
        if not (REPO / "cn-book" / a["source"]).exists():
            bad.append(f"缺书稿：{a['source']}")
    # 缺课件源对阶段 0-1 属预期，单独分类
    missing_slides = [b for b in bad if b.startswith("缺课件源")]
    hard = [b for b in bad if b not in missing_slides]
    for line in hard:
        print("[FAIL]", line)
    for line in missing_slides:
        print("[PENDING]", line)
    print(f"refs: 硬错误 {len(hard)}，未编写课件 {len(missing_slides)}")
    return 1 if hard else 0


def check_logs() -> list[str]:
    issues = []
    pats = [
        ("缺字形", re.compile(r"Missing character:.*")),
        ("未定义引用", re.compile(r"LaTeX Warning: Reference .* undefined")),
        ("未定义控制序列", re.compile(r"Undefined control sequence")),
    ]
    for log in sorted(BUILD.glob("*.log")):
        text = log.read_text(encoding="utf-8", errors="replace")
        for label, pat in pats:
            hits = pat.findall(text)
            if hits:
                issues.append(f"[FAIL] {log.name}: {label} {len(hits)} 处，首例 {hits[0][:120]}")
    return issues


def check_pdf_overflow(pdf: pathlib.Path) -> list[str]:
    """用 pdftotext -bbox 检查每个 word 是否越出页面（裁切/顶出纸面）。"""
    issues = []
    proc = subprocess.run(
        ["pdftotext", "-bbox", str(pdf), "-"],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        issues.append(f"[FAIL] {pdf.name}: pdftotext 失败")
        return issues
    try:
        root = ET.fromstring(proc.stdout)
    except ET.ParseError as e:
        issues.append(f"[WARN] {pdf.name}: bbox XML 解析失败 {e}")
        return issues
    ns = {"x": "http://www.w3.org/1999/xhtml"}
    for page in root.findall(".//x:page", ns):
        pw, ph = float(page.attrib["width"]), float(page.attrib["height"])
        pno = page.attrib.get("number", "?")
        for w in page.findall(".//x:word", ns):
            x0, y0 = float(w.attrib["xMin"]), float(w.attrib["yMin"])
            x1, y1 = float(w.attrib["xMax"]), float(w.attrib["yMax"])
            # 容差 2pt
            if x0 < -2 or x1 > pw + 2 or y0 < -2 or y1 > ph + 2:
                issues.append(
                    f"[FAIL] {pdf.name} p.{pno}: 越界词 {w.text!r} "
                    f"({x0:.1f},{y0:.1f})-({x1:.1f},{y1:.1f}) 页面 {pw:.0f}x{ph:.0f}"
                )
                break
    return issues


def check_code_copy(pdf: pathlib.Path) -> list[str]:
    proc = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True)
    if proc.returncode != 0:
        return []
    issues = []
    for pat, label in [(r"(?m)^\$ ", "shell 提示符"), (r">>>", "Python 提示符"), (r"↪", "折行箭头")]:
        hits = re.findall(pat, proc.stdout)
        if hits:
            issues.append(f"[WARN] {pdf.name}: {label} {len(hits)} 处")
    return issues


def check_pdf() -> int:
    issues = check_logs()
    pdfs = sorted(DIST.glob("*.pdf"))
    if not pdfs:
        print("[FAIL] dist/ 下无 PDF")
        return 1
    for pdf in pdfs:
        issues += check_pdf_overflow(pdf)
        issues += check_code_copy(pdf)
    for line in issues:
        print(line)
    fails = [i for i in issues if i.startswith("[FAIL]")]
    print(f"pdf: 检查 {len(pdfs)} 份，失败 {len(fails)}，警告 {len(issues) - len(fails)}")
    return 1 if fails else 0


def check_baseline() -> int:
    script = REPO / "tools" / "check_baseline.py"
    proc = subprocess.run([sys.executable, str(script)], cwd=REPO, capture_output=True, text=True)
    print(proc.stdout.strip())
    if proc.returncode != 0:
        print(proc.stderr.strip(), file=sys.stderr)
        return 1
    return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("target", choices=["refs", "pdf", "baseline", "all"])
    args = ap.parse_args()
    rc = 0
    if args.target in ("refs", "all"):
        rc |= check_refs()
    if args.target in ("pdf", "all"):
        rc |= check_pdf()
    if args.target in ("baseline", "all"):
        rc |= check_baseline()
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
