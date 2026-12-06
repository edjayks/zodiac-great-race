#!/usr/bin/env python3
"""Rebuild the two Chinese font subsets after adding or changing Chinese text.

The game ships small subsets of two large fonts so the web build stays light.
Any Chinese character used in the game must be inside both subsets, or it
shows as an empty box in the browser.

Usage:
    pip install fonttools
    python3 tools/subset_fonts.py --noto /path/to/NotoSansCJK-Bold.ttc --mashan /path/to/MaShanZheng-Regular.ttf

Where to get the full fonts (both SIL Open Font License 1.1):
    Noto Sans CJK:  https://github.com/notofonts/noto-cjk (NotoSansCJK-Bold.ttc, face 2 = Simplified Chinese)
                    or the Noto Sans SC download on Google Fonts
    Ma Shan Zheng:  https://fonts.google.com/specimen/Ma+Shan+Zheng

The script collects every CJK character from scripts/, assets/ (.gd, .tscn,
.tres, .json) and writes:
    assets/fonts/NotoSansSC-Sub.otf     UI text, name tags, pinyin
    assets/fonts/MaShanZheng-Sub.ttf    brush calligraphy for greetings and couplets
"""
import argparse
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
CJK = re.compile(r"[　-鿿＀-￯]")
LATIN = "U+0020-007E,U+00B7,U+00D7,U+2022,U+2026,U+2190-2193,U+2605-2606,U+25B6,U+25C0,U+0100-017F,U+01CD-01DC,U+0300-0304"


def collect() -> str:
    chars = set()
    for ext in ("*.gd", "*.tscn", "*.tres", "*.json"):
        for f in list(ROOT.joinpath("scripts").rglob(ext)) + list(ROOT.joinpath("assets").rglob(ext)):
            chars.update(CJK.findall(f.read_text(encoding="utf-8")))
    return "".join(sorted(chars))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--noto", required=True, help="NotoSansCJK-Bold.ttc or NotoSansSC-Bold.otf")
    ap.add_argument("--noto-face", default="2", help="face index inside a .ttc (2 = SC)")
    ap.add_argument("--mashan", required=True, help="MaShanZheng-Regular.ttf")
    a = ap.parse_args()
    text = collect()
    print(f"{len(text)} unique Chinese characters")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as t:
        t.write(text)
    out = ROOT / "assets" / "fonts"
    noto = ["pyftsubset", a.noto, f"--text-file={t.name}", f"--unicodes={LATIN}", f"--output-file={out / 'NotoSansSC-Sub.otf'}"]
    if a.noto.endswith(".ttc"):
        noto.insert(2, f"--font-number={a.noto_face}")
    for cmd in (noto, ["pyftsubset", a.mashan, f"--text-file={t.name}", f"--output-file={out / 'MaShanZheng-Sub.ttf'}"]):
        if subprocess.call(cmd) != 0:
            sys.exit("pyftsubset failed")
    print("Done. Re-open the project in Godot so it re-imports the fonts.")


if __name__ == "__main__":
    main()
