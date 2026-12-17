"""Render the three most recent published blog posts as linked, themed SVG cards."""
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlparse, urljoin
from urllib.request import Request, urlopen
import re
import unicodedata
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
FEED = "https://zisu17.github.io/feed.xml"
NS = {"a": "http://www.w3.org/2005/Atom"}
START = "<!-- BLOG-POST-LIST:START -->"
END = "<!-- BLOG-POST-LIST:END -->"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
FONT = "Pretendard, -apple-system, BlinkMacSystemFont, 'Apple SD Gothic Neo', 'Malgun Gothic', 'Segoe UI', sans-serif"
THEMES = {
    "light": ("#FAFAFA", "#E5E7EB", "#1F2328", "#6B7280", "#E86A16"),
    "dark": ("#161B22", "#30363D", "#F0F6FC", "#9198A1", "#F0883E"),
}

def get_posts():
    with urlopen(Request(FEED, headers={"User-Agent": "zisu17-profile-feed/1.0"}), timeout=30) as response:
        root = ET.fromstring(response.read(8 * 1024 * 1024))
    items = []
    seen = set()
    for entry in root.findall("a:entry", NS):
        title = " ".join((entry.findtext("a:title", default="", namespaces=NS)).split())
        date = entry.findtext("a:published", namespaces=NS) or entry.findtext("a:updated", namespaces=NS)
        link = next((n.get("href") for n in entry.findall("a:link", NS) if n.get("rel", "alternate") == "alternate" and n.get("href")), "")
        link = urljoin(FEED, link)
        loc = urlparse(link)
        if not title or not date or loc.scheme != "https" or loc.hostname != "zisu17.github.io" or link in seen:
            continue
        published = datetime.fromisoformat(date.replace("Z", "+00:00"))
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if published > datetime.now(timezone.utc):
            continue
        seen.add(link)
        items.append((published, title, link))
    items.sort(key=lambda item: item[0], reverse=True)
    if not items:
        raise ValueError("No valid posts returned; preserving existing cards")
    return items[:3]

def units(text):
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text)

def wrap(text, limit=72):
    lines, line = [], ""
    for word in text.split():
        while units(word) > limit:
            if line:
                lines.append(line)
                line = ""
            pos = 0
            while pos < len(word) and units(word[:pos + 1]) <= limit:
                pos += 1
            lines.append(word[:pos])
            word = word[pos:]
        candidate = (line + " " + word).strip()
        if units(candidate) > limit and line:
            lines.append(line)
            line = word
        else:
            line = candidate
    if line:
        lines.append(line)
    return lines or [""]

def render(theme, date, title):
    bg, border, fg, muted, accent = THEMES[theme]
    cat = re.match(r"^\[([^\]]+)\]\s*", title)
    category = cat.group(1) if cat else ""
    visible = title[cat.end():] if cat else title
    lines = wrap(visible)
    h = 64 + 25 * len(lines)
    labels = "".join(f'<text x="28" y="{55+i*25}" font-family="{FONT}" font-size="19" font-weight="600" fill="{fg}">{escape(line)}</text>' for i,line in enumerate(lines))
    date_line = escape(date + ("   /   " + category if category else ""))
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="880" height="{h}" viewBox="0 0 880 {h}" role="img" aria-label="{escape(date+" "+title, quote=True)}">'
        f'<rect x=".5" y=".5" width="879" height="{h-1}" rx="12" fill="{bg}" stroke="{border}"/>'
        f'<rect x="14" y="18" width="3" height="{h-36}" rx="1.5" fill="{accent}"/>'
        f'<text x="28" y="29" font-family="{MONO}" font-size="14" fill="{accent}">{date_line}</text>'
        f'{labels}<path d="M838 27 H851 V40 M851 27 L836 42" fill="none" stroke="{accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
        '</svg>\n'
    )

def main():
    posts = get_posts()
    readme = ROOT / "README.md"
    content = readme.read_text(encoding="utf-8")
    if content.count(START) != 1 or content.count(END) != 1:
        raise ValueError("README markers missing or duplicated")
    cards = []
    outputs = {}
    for index, (date, title, link) in enumerate(posts, 1):
        d = date.strftime("%Y.%m.%d")
        for theme in THEMES:
            outputs[ROOT / "assets" / f"post-{index}-{theme}.svg"] = render(theme, d, title)
        alt = escape(d + " — " + title, quote=True)
        cards.append(
            f'<a href="{escape(link, quote=True)}">\n'
            '  <picture>\n'
            f'    <source media="(prefers-color-scheme: dark)" srcset="./assets/post-{index}-dark.svg" />\n'
            f'    <img src="./assets/post-{index}-light.svg" width="100%" alt="{alt}" />\n'
            '  </picture>\n'
            '</a>'
        )
    begin, rest = content.split(START, 1)
    _, end = rest.split(END, 1)
    updated = begin + START + "\n" + "\n\n".join(cards) + "\n" + END + end
    for path, value in outputs.items():
        if not path.exists() or path.read_text(encoding="utf-8") != value:
            path.write_text(value, encoding="utf-8")
    if updated != content:
        readme.write_text(updated, encoding="utf-8")

if __name__ == "__main__":
    main()
