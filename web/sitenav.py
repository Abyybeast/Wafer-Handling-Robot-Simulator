"""Navigation bar shared by the four published pages (docs/index.html, agent.html, showcase.html, sim.html).

Each page builder calls nav(current) and puts the result where its source has <!--NAV-->. The bar is plain links
with its own small stylesheet, so it works in the MATLAB-style pages and in the product-style pages alike.
"""
from __future__ import annotations

REPO_URL = "https://github.com/Abyybeast/Wafer-Handling-Robot-Simulator"

PAGES = [
    ("start", "index.html", "Start"),
    ("story", "agent.html#story", "Guided story"),
    ("play", "agent.html#play", "You decide"),
    ("break", "agent.html#break", "Break it yourself"),
    ("replay", "agent.html", "Replay"),
    ("showcase", "showcase.html", "3D showcase"),
    ("sim", "sim.html", "Physics simulator"),
    ("code", REPO_URL, "Code"),
]

CSS = (".sitenav{display:flex;flex-wrap:wrap;gap:2px;align-items:center;font:12px/1.3 Helvetica,Arial,sans-serif}"
       ".sitenav a{padding:3px 8px;border-radius:3px;color:#0062a3;text-decoration:none;white-space:nowrap}"
       ".sitenav a:hover{text-decoration:underline}"
       ".sitenav a:focus-visible{outline:2px solid #0062a3;outline-offset:1px}"
       ".sitenav a[aria-current=page]{background:#0072bd;color:#fff}"
       ".sitenav.prod{font-size:14px;gap:4px}"
       ".sitenav.prod a{color:var(--acc-t,#b84a0c);border-radius:6px;padding:4px 10px}"
       ".sitenav.prod a:focus-visible{outline-color:var(--acc,#f26a1b)}"
       ".sitenav.prod a[aria-current=page]{background:var(--acc,#f26a1b);color:#fff}")


def nav(current: str, style: str = "matlab") -> str:
    """HTML for the bar, with `current` (a key of PAGES) marked as the page the reader is on."""
    links = []
    for key, href, label in PAGES:
        cur = ' aria-current="page"' if key == current else ""
        ext = ' rel="noopener"' if href.startswith("http") else ""
        links.append(f'<a href="{href}"{cur}{ext}>{label}</a>')
    cls = "sitenav prod" if style == "prod" else "sitenav"
    # a div with the navigation role, not <nav>: the showcase page styles every <nav> as its own tab bar
    return f'<style>{CSS}</style><div class="{cls}" role="navigation" aria-label="Project pages">{"".join(links)}</div>'


def insert(html: str, current: str, style: str = "matlab") -> str:
    if "<!--NAV-->" not in html:
        raise SystemExit("page source has no <!--NAV--> marker")
    return html.replace("<!--NAV-->", nav(current, style), 1)
