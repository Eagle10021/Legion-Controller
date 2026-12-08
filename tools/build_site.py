#!/usr/bin/env python3
"""
Copies CHANGELOG.md into the website (docs/index.html) as JSON between the changelog:start/end markers.
The page's script turns it into the version picker in the Updates section.

It also stamps site.css and site.js with a fingerprint of their contents (site.css?v=...). GitHub Pages lets
browsers keep files for four hours, so without the stamp a visitor can get the new page with an old stylesheet.
Run it after editing the changelog:  python3 tools/build_site.py
"""
import hashlib
import html
import json
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
START, END = "<!-- changelog:start", "<!-- changelog:end -->"


def inline(text):
    """The Markdown used in the changelog (code, bold, links) as HTML; everything else escaped."""
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s\"]+)\)", r'<a href="\2">\1</a>', text)
    return text


def releases(markdown):
    """[{"version", "date", "groups": [{"name", "items": [html, ...]}]}] in file order (newest first)."""
    out = []
    for line in markdown.splitlines():
        if m := re.match(r"^## \[?([^\]\s]+)\]?(?:\s*-\s*(\S+))?", line):
            out.append({"version": m.group(1), "date": m.group(2) or "", "groups": []})
        elif (m := re.match(r"^### (.+)", line)) and out:
            out[-1]["groups"].append({"name": m.group(1).strip(), "items": []})
        elif (m := re.match(r"^[-*] (.+)", line)) and out and out[-1]["groups"]:
            out[-1]["groups"][-1]["items"].append(m.group(1).strip())
        elif line.startswith("  ") and line.strip() and out and out[-1]["groups"] and out[-1]["groups"][-1]["items"]:
            out[-1]["groups"][-1]["items"][-1] += " " + line.strip()   # a wrapped bullet
    for release in out:
        for group in release["groups"]:
            group["items"] = [inline(i) for i in group["items"]]
    return out


def main():
    with open(os.path.join(ROOT, "CHANGELOG.md")) as f:
        rel = releases(f.read())
    data = json.dumps(rel, ensure_ascii=False).replace("</", "<\\/")
    block = f'<script type="application/json" id="changelog-data">{data}</script>'
    page_path = os.path.join(ROOT, "docs", "index.html")
    with open(page_path) as f:
        page = f.read()
    a = page.index("-->", page.index(START)) + 3
    b = page.index(END)
    page = page[:a] + "\n" + block + "\n" + page[b:]
    for name in ("site.css", "site.js"):
        with open(os.path.join(ROOT, "docs", name), "rb") as f:
            stamp = hashlib.sha1(f.read()).hexdigest()[:10]
        page = re.sub(rf'(["\']){re.escape(name)}(\?v=[0-9a-f]*)?(["\'])', rf'\g<1>{name}?v={stamp}\g<3>', page)
    with open(page_path, "w") as f:
        f.write(page)
    print(f"Changelog: {len(rel)} releases written to docs/index.html")


if __name__ == "__main__":
    main()
