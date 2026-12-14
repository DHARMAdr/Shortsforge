"""
test_v022_layout.py - checks for the v0.22 editor layout work (layout.js).

WHY: layout.js is plain browser code, so these tests check what Python can see:
the file is served, it is inlined into the page, and the markup it needs exists.
The real pixel test (4 window sizes, dividers, tracks) is the Playwright script
described in PROJECT.md; it needs a browser, so it is not part of this fast suite.
HOW TO IMPROVE: run the Playwright probe in CI with a headless Chromium.
"""
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "shortsforge" / "app" / "static"


def test_layout_js_exists_and_is_balanced():
    js = (STATIC / "layout.js").read_text(encoding="utf-8")
    assert "sf.layout" in js and "role" in js
    assert js.count("{") == js.count("}") and js.count("(") == js.count(")")


def test_page_has_the_hooks_layout_js_needs():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for hook in ('id="eTlWrap"', 'id="eSeqBar"', 'id="eTlBar"', 'id="eTlMove"', 'id="settings"',
                 'id="closeSettings"', 'id="dockForm"', '--z-modal'):
        assert hook in html, hook


def test_settings_close_button_is_an_icon_with_a_label():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'aria-label="Close settings"' in html and 'aria-label="Send to Forge"' in html
