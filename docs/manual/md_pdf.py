"""Turns one of our Markdown docs into a styled PDF (same look as the manual), with no extra packages.

    python docs/manual/md_pdf.py docs/13-HOW-SWASYA-WORKS.md docs/manual/Swasya_How_It_Works.pdf

Handles what our docs use: headings, paragraphs, lists, tables, code blocks, inline code, bold and links.
"""
import html
import os
import re
import subprocess
import sys

from build_manual import BROWSERS, CSS, PULSE_ICON


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<span class="lnk">\1</span>', t)   # links are file paths: show the text
    return t


def convert(md):
    lines, out, i = md.splitlines(), [], 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
        elif m := re.match(r"(#{1,4}) (.*)", ln):
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2))}</h{n}>")
            i += 1
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            head = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
        elif re.match(r"(- |\d+\. )", ln):
            tag = "ol" if ln[0].isdigit() else "ul"
            items = []
            while i < len(lines) and re.match(r"(- |\d+\. )", lines[i]):
                items.append(re.sub(r"^(- |\d+\. )", "", lines[i]))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        elif ln.strip():
            para = [ln]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||```|- |\d+\. )", lines[i]):
                para.append(lines[i])
                i += 1
            out.append(f"<p>{inline(' '.join(para))}</p>")
        else:
            i += 1
    return "\n".join(out)


EXTRA = """
body { font-size: 9.8pt; }
.doc { padding: 0 2mm; }
h1 { font-size: 20pt; } h2 { font-size: 13.5pt; margin-top: 7mm; border-bottom: 1px solid var(--line); padding-bottom: 1mm; }
h3 { font-size: 11pt; margin-top: 5mm; } h2, h3 { break-after: avoid; }
table { font-size: 8.4pt; break-inside: auto; } tr { break-inside: avoid; } td, th { padding: 1.5mm 2mm; }
td code, th code { font-size: 7.8pt; }
pre { background:#15151c; color:#e9e4ff; padding:3mm 4mm; border-radius:2.5mm; font: 8.4pt Consolas, monospace; white-space: pre-wrap; break-inside: avoid; }
ul, ol { margin: 0 0 3mm 5mm; padding-left: 4mm; } li { margin-bottom: 1mm; }
.lnk { color: var(--brand); }
.top { display:flex; align-items:center; gap:2.5mm; color: var(--brand); font-weight:700; margin-bottom: 4mm; }
@page { size: A4; margin: 14mm 15mm 16mm; }
"""


def main(src, dst):
    with open(src, encoding="utf-8") as f:
        body = convert(f.read())
    css = CSS.replace("FONT", '"Segoe UI", "Nirmala UI", sans-serif').replace("@page { size: A4; margin: 0; }", "") + EXTRA
    doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Swasya</title><style>{css}</style></head>'
           f'<body><div class="doc"><div class="top">{PULSE_ICON} Swasya, Team B4ARC</div>{body}</div></body></html>')
    tmp = os.path.splitext(dst)[0] + ".html"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(doc)
    browser = next(b for b in BROWSERS if b and os.path.exists(b))
    subprocess.run([browser, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={os.path.abspath(dst)}",
                    "file:///" + os.path.abspath(tmp).replace("\\", "/")], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    print(os.path.getsize(dst) // 1024, "KB", dst)


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main(sys.argv[1], sys.argv[2])
