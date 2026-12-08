#!/usr/bin/env python3
"""
Fills the website's changelog (docs/index.html, between the changelog:start/end markers) from CHANGELOG.md.
Run it after editing the changelog:  python3 tools/build_site.py
The newest release is shown open; older ones are folded into a "Earlier versions" section.
"""
import html
import os
import re

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
START, END = "<!-- changelog:start", "<!-- changelog:end -->"


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def releases(markdown):
    """[(title, [(heading, [item, ...]), ...]), ...] in file order."""
    out = []
    for line in markdown.splitlines():
        if m := re.match(r"^## \[?([^\]]+)\]?(?:\s*-\s*(\S+))?", line):
            title = f"Version {m.group(1)}" + (f", {m.group(2)}" if m.group(2) else "")
            out.append((title, []))
        elif (m := re.match(r"^### (.+)", line)) and out:
            out[-1][1].append((m.group(1).strip(), []))
        elif (m := re.match(r"^[-*] (.+)", line)) and out and out[-1][1]:
            out[-1][1][-1][1].append(m.group(1).strip())
        elif line.startswith("  ") and line.strip() and out and out[-1][1] and out[-1][1][-1][1]:
            out[-1][1][-1][1][-1] += " " + line.strip()   # a wrapped bullet
    return out


def render(release):
    title, groups = release
    parts = [f"<h3>{html.escape(title)}</h3>"]
    for heading, items in groups:
        parts.append(f"<h4>{html.escape(heading)}</h4>")
        parts.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
    return "\n".join(parts)


def main():
    with open(os.path.join(ROOT, "CHANGELOG.md")) as f:
        rel = releases(f.read())
    body = render(rel[0]) if rel else "<p>No releases yet.</p>"
    if len(rel) > 1:
        body += ('\n<details class="older"><summary>Earlier versions</summary><div>'
                 + "\n".join(render(r) for r in rel[1:]) + "</div></details>")
    page_path = os.path.join(ROOT, "docs", "index.html")
    with open(page_path) as f:
        page = f.read()
    a = page.index(START)
    a = page.index("-->", a) + 3
    b = page.index(END)
    page = page[:a] + "\n" + body + "\n" + page[b:]
    with open(page_path, "w") as f:
        f.write(page)
    print(f"Changelog: {len(rel)} releases written to docs/index.html")


if __name__ == "__main__":
    main()
