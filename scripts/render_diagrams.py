"""Render docs/diagrams/*.svg to 2x PNGs with the Geist fonts loaded."""
import pathlib, sys
from playwright.sync_api import sync_playwright
D = pathlib.Path(__file__).resolve().parents[1] / "docs" / "diagrams"
FONTS = '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">'
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 1200, "height": 675}, device_scale_factor=2)
    for svg in sorted(D.glob("*.svg")):
        pg.set_content(f"<html><head>{FONTS}<style>body{{margin:0}}</style></head><body>{svg.read_text(encoding='utf-8')}</body></html>", wait_until="networkidle")
        pg.evaluate("document.fonts.ready")
        pg.locator("svg").first.screenshot(path=str(svg.with_suffix(".png")))
        print("png", svg.stem)
    b.close()
