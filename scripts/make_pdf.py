# -*- coding: utf-8 -*-
"""Convert a drawing SVG to PDF using a local browser when available.

This is an optional delivery step. If no browser converter is available the
runner records NOT_VERIFIED instead of inventing a PDF.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
from evidence import NOT_VERIFIED, PASS, FAIL, write_json  # noqa: E402


def chrome_candidates():
    found = []
    for name in ("chrome", "chrome.exe"):
        p = shutil.which(name)
        if p:
            found.append(p)
    for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"):
        if os.path.isfile(p) and p not in found:
            found.append(p)
    return found


def mm_value(text):
    return float(re.sub(r"[^0-9.]", "", text) or 0)


def check_pdf_size(pdf, width, height):
    """Verify the PDF MediaBox matches the requested paper size."""
    if not os.path.isfile(pdf) or os.path.getsize(pdf) == 0:
        return False, "no PDF produced"
    with open(pdf, "rb") as f:
        data = f.read()
    match = re.search(rb"/MediaBox\s*\[\s*([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s+([0-9.]+)\s*\]", data)
    if not match:
        return False, "PDF has no readable MediaBox"
    actual = (float(match.group(3)), float(match.group(4)))
    expected = (mm_value(width) * 72.0 / 25.4, mm_value(height) * 72.0 / 25.4)
    if abs(actual[0] - expected[0]) > 2 or abs(actual[1] - expected[1]) > 2:
        return False, "paper %.1fx%.1f pt, expected %.1fx%.1f pt" % (
            actual[0], actual[1], expected[0], expected[1])
    return True, "paper %gx%g mm verified" % (mm_value(width), mm_value(height))


def via_agent_browser(uri, pdf, width, height):
    cli = shutil.which("agent-browser")
    if not cli:
        return None
    opened = False
    try:
        subprocess.run([cli, "open", uri], capture_output=True, text=True,
                       timeout=180, check=True)
        opened = True
        subprocess.run([cli, "pdf", pdf], capture_output=True, text=True,
                       timeout=180, check=True)
        ok, detail = check_pdf_size(pdf, width, height)
        return {"status": PASS if ok else FAIL, "tool": "agent-browser", "detail": detail}
    except Exception as exc:
        return {"status": FAIL, "tool": "agent-browser", "detail": str(exc)[:300]}
    finally:
        if opened:
            try:
                subprocess.run([cli, "close"], capture_output=True, text=True, timeout=60)
            except Exception:
                pass


def via_chrome(uri, pdf, width, height):
    for exe in chrome_candidates():
        try:
            proc = subprocess.run(
                [exe, "--headless=new", "--disable-gpu", "--no-sandbox",
                 "--print-to-pdf=" + pdf, uri],
                capture_output=True, text=True, timeout=180)
            if proc.returncode == 0:
                ok, detail = check_pdf_size(pdf, width, height)
                if ok:
                    return {"status": PASS, "tool": os.path.basename(exe), "detail": detail}
        except Exception:
            continue
    return None


def svg_size(svg_path):
    with open(svg_path, encoding="utf-8") as f:
        text = f.read()
    mw = re.search(r'width="([^"]+)"', text)
    mh = re.search(r'height="([^"]+)"', text)
    return (mw.group(1) if mw else "297mm",
            mh.group(1) if mh else "210mm")


def via_cdp(svg_path, pdf, width, height):
    """Exact paper size through Chrome DevTools; needs Node.js 18+."""
    node = shutil.which("node")
    script = os.path.join(HERE, "pdf_chrome.js")
    if not node or not os.path.isfile(script):
        return None
    chrome = os.environ.get("CHROME_BIN") or (chrome_candidates() or [None])[0]
    if not chrome:
        return None
    w_mm, h_mm = mm_value(width), mm_value(height)
    env = os.environ.copy()
    env["CHROME_BIN"] = chrome
    try:
        proc = subprocess.run(
            [node, script, os.path.abspath(svg_path), os.path.abspath(pdf),
             str(w_mm), str(h_mm)],
            env=env, capture_output=True, text=True, timeout=180)
        if proc.returncode == 0:
            ok, detail = check_pdf_size(pdf, width, height)
            return {"status": PASS if ok else FAIL, "tool": "chrome-cdp", "detail": detail}
        return {"status": FAIL, "tool": "chrome-cdp", "detail": (proc.stderr or "")[:300]}
    except Exception as exc:
        return {"status": FAIL, "tool": "chrome-cdp", "detail": str(exc)[:300]}


def print_wrapper(svg_path):
    """Wrap the SVG in an HTML page with an explicit @page size for Chrome."""
    with open(svg_path, encoding="utf-8") as f:
        svg = f.read()
    width, height = svg_size(svg_path)
    html = (
        '<!DOCTYPE html><html><head><meta charset="utf-8"><style>'
        '@page { size: %s %s; margin: 0; }'
        'html, body { margin: 0; padding: 0; }'
        'svg { display: block; width: %s; height: %s; }'
        '</style></head><body>%s</body></html>' % (width, height, width, height, svg))
    fd, path = tempfile.mkstemp(prefix=".print-", suffix=".html",
                                dir=os.path.dirname(os.path.abspath(svg_path)))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(html)
    return path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--svg", required=True)
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out-json", required=True)
    args = ap.parse_args()

    result = {"status": NOT_VERIFIED, "tool": None, "detail": "no browser converter available"}
    width, height = "297mm", "210mm"
    if os.path.isfile(args.svg):
        width, height = svg_size(args.svg)
        exact = via_cdp(args.svg, args.pdf, width, height)
        if exact and exact["status"] == PASS:
            result = exact
    wrapper = print_wrapper(args.svg) if os.path.isfile(args.svg) and result["status"] != PASS else None
    try:
        if wrapper:
            uri = Path(os.path.abspath(wrapper)).as_uri()
            attempts = [via_agent_browser(uri, args.pdf, width, height),
                        via_chrome(uri, args.pdf, width, height)]
            for item in attempts:
                if item is None:
                    continue
                result = item
                if item["status"] == PASS:
                    break
        elif result["status"] != PASS:
            result = {"status": FAIL, "tool": None, "detail": "SVG missing"}
    finally:
        if wrapper and os.path.isfile(wrapper):
            os.unlink(wrapper)

    write_json(args.out_json, result)
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["status"] in (PASS, NOT_VERIFIED) else 1


if __name__ == "__main__":
    sys.exit(main())
