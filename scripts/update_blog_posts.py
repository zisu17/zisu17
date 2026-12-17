"""Render the three most recent published blog posts as a linked three-column SVG panel."""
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
    "light": ("#FAFAFA", "#E5E7EB", "#1F2328", "#6B7280", "#E86A16", "#FDEBDD", "#B4500B"),
    "dark": ("#161B22", "#30363D", "#F0F6FC", "#9198A1", "#F0883E", "#3A2416", "#F5A26B"),
}
COL_W = 293          # one column of the 880px-wide panel
TITLE_UNITS = 29     # wrap width in east-asian-width units (CJK = 2)
MAX_LINES = 4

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

def split_title(title):
    cat = re.match(r"^\[([^\]]+)\]\s*", title)
    category = cat.group(1) if cat else ""
    visible = title[cat.end():] if cat else title
    lines = wrap(visible, TITLE_UNITS)
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES]
        last = lines[-1]
        while last and units(last + "…") > TITLE_UNITS:
            last = last[:-1]
        lines[-1] = last.rstrip() + "…"
    return category, lines

def panel_height(posts):
    return max(90 + 22 * (len(split_title(t)[1]) - 1) + 24 for _, t, _ in posts)

def render(theme, position, date, title, height):
    """position: 0 = left, 1 = middle, 2 = right. The three columns join into one rounded panel."""
    bg, border, fg, muted, accent, tint, accent_text = THEMES[theme]
    w, h = COL_W, height
    if position == 0:
        frame = f'<rect x=".5" y=".5" width="{w + 40}" height="{h - 1}" rx="12" fill="{bg}" stroke="{border}"/>'
    elif position == 1:
        frame = f'<rect x="-40" y=".5" width="{w + 80}" height="{h - 1}" rx="12" fill="{bg}" stroke="{border}"/>'
    else:
        frame = f'<rect x="-40" y=".5" width="{w + 39.5}" height="{h - 1}" rx="12" fill="{bg}" stroke="{border}"/>'
    if position < 2:
        frame += f'<line x1="{w - .5}" x2="{w - .5}" y1="20" y2="{h - 20}" stroke="{border}"/>'
    category, lines = split_title(title)
    x = 22
    parts = [frame,
             f'<text x="{x}" y="32" font-family="{MONO}" font-size="13" fill="{accent}">{escape(date)}</text>',
             f'<path d="M{w - 36} 20 H{w - 24} V32 M{w - 24} 20 L{w - 38} 34" fill="none" stroke="{accent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>']
    title_y = 90
    if category:
        cw = units(category) * 7 + 20
        parts.append(f'<rect x="{x}" y="44" width="{cw}" height="22" rx="11" fill="{tint}"/>'
                     f'<text x="{x + cw / 2}" y="59" text-anchor="middle" font-family="{MONO}" font-size="11.5" font-weight="600" fill="{accent_text}">{escape(category)}</text>')
    else:
        title_y = 64
    parts += [f'<text x="{x}" y="{title_y + i * 22}" font-family="{FONT}" font-size="16" font-weight="600" fill="{fg}">{escape(line)}</text>'
              for i, line in enumerate(lines)]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(date + " " + title, quote=True)}">'
        + "".join(parts) + '</svg>\n'
    )

def main():
    posts = get_posts()
    readme = ROOT / "README.md"
    content = readme.read_text(encoding="utf-8")
    if content.count(START) != 1 or content.count(END) != 1:
        raise ValueError("README markers missing or duplicated")
    cards = []
    outputs = {}
    height = panel_height(posts)
    for index, (date, title, link) in enumerate(posts, 1):
        d = date.strftime("%Y.%m.%d")
        for theme in THEMES:
            outputs[ROOT / "assets" / f"post-{index}-{theme}.svg"] = render(theme, 0 if index == 1 else (2 if index == len(posts) else 1), d, title, height)
        alt = escape(d + " — " + title, quote=True)
        # no whitespace between the anchors: three 33.33% images must sit on one line
        cards.append(
            f'<a href="{escape(link, quote=True)}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="./assets/post-{index}-dark.svg" />'
            f'<img src="./assets/post-{index}-light.svg" width="33.33%" alt="{alt}" />'
            '</picture></a>'
        )
    begin, rest = content.split(START, 1)
    _, end = rest.split(END, 1)
    updated = begin + START + "\n<p>" + "".join(cards) + "</p>\n" + END + end
    for path, value in outputs.items():
        if not path.exists() or path.read_text(encoding="utf-8") != value:
            path.write_text(value, encoding="utf-8")
    if updated != content:
        readme.write_text(updated, encoding="utf-8")

if __name__ == "__main__":
    main()
