# -*- coding: utf-8 -*-
"""Render the HTML abstract to PDF with headless Chrome, then preview pages with PyMuPDF."""
import shutil, subprocess, sys, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
HTML = HERE / "messmode_abstract.html"
PDF = REPO / "MessMode_Abstract.pdf"
DOWNLOADS_PDF = Path(r"C:\Users\omsud\Downloads\MessMode_Abstract.pdf")
PREVIEW = Path(r"C:\Users\omsud\AppData\Local\Temp\opencode\mm_preview")
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")

def render():
    import build_report
    build_report.build()
    if PREVIEW.exists():
        shutil.rmtree(PREVIEW)
    PREVIEW.mkdir(parents=True, exist_ok=True)
    url = HTML.as_uri()
    cmd = [
        str(CHROME), "--headless=new", "--disable-gpu", "--hide-scrollbars",
        "--no-pdf-header-footer", "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=5000",
        f"--user-data-dir={PREVIEW / 'profile'}",
        f"--print-to-pdf={PDF}", url,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    print("chrome rc", r.returncode)
    if r.stderr.strip():
        print(r.stderr.strip()[-600:])
    if not PDF.exists():
        sys.exit("PDF not produced")
    # Stamp document metadata, then distribute identical copies.
    import pymupdf
    doc = pymupdf.open(PDF)
    doc.set_metadata({
        "title": "Mess Mode — Business Case & Concept Abstract | Swiggy Food for Thought 2.0",
        "author": "Team Mess Mode · CMRCET, Hyderabad",
        "subject": "Mess Mode: a 6 PM nudge that turns the hostel mess-skip into a one-tap Swiggy order",
        "keywords": "Mess Mode, Swiggy, Food for Thought 2.0, campus, hostel mess, prototype, business case",
        "creator": "Mess Mode abstract builder",
    })
    tmp_pdf = PREVIEW / "final.pdf"
    doc.save(tmp_pdf, garbage=3, deflate=True)
    doc.close()
    shutil.copy2(tmp_pdf, PDF)
    shutil.copy2(PDF, DOWNLOADS_PDF)
    doc = pymupdf.open(PDF)
    print("pages:", doc.page_count, "size(pt):", doc[0].rect)
    for i, page in enumerate(doc):
        pix = page.get_pixmap(dpi=110)
        out = PREVIEW / f"page-{i+1}.png"
        pix.save(out)
    print("previews in", PREVIEW)
    print("pdf:", PDF, f"{PDF.stat().st_size/1024:.0f} KB")
    print("downloads:", DOWNLOADS_PDF, f"{DOWNLOADS_PDF.stat().st_size/1024:.0f} KB")

if __name__ == "__main__":
    render()
