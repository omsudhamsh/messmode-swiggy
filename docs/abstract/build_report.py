# -*- coding: utf-8 -*-
"""
Mess Mode - Business Case & Concept Abstract (Swiggy Food for Thought 2.0)
Generates docs/abstract/messmode_abstract.html from survey-verified figures.
All statistics below were recomputed from the raw 50-response CSV (13 Dec 2026).
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_HTML = HERE / "messmode_abstract.html"

# ----------------------------------------------------------------------------
# Palette
# ----------------------------------------------------------------------------
ORANGE = "#EE5A12"
ORANGE2 = "#FF9B54"
ORANGE_SOFT = "#FFE3D0"
FOREST = "#1F5C49"
FOREST_SOFT = "#DBEBE3"
GOLD = "#E9B949"
GOLD_SOFT = "#FBF0D2"
INK = "#1D1712"
INK2 = "#463B32"
MUTED = "#84776A"
LINE = "#E5D9C9"
LINE2 = "#EFE6D9"
TRACK = "#EFE5D6"
SAND = "#C9B8A6"
BERRY = "#B23A2E"
CREAM = "#F7EFE3"
CREAM_MUT = "#B9AD9F"

# ----------------------------------------------------------------------------
# SVG chart helpers
# ----------------------------------------------------------------------------
def hbar(items, width, label_w, row_h=26, bar_h=11, maxv=None, suffix="",
         value_w=32, track=TRACK, label_color=INK2, val_color=INK,
         lsize=11.2, vsize=11.5):
    """Horizontal pill bars. items = [(label, value, color), ...]"""
    n = len(items)
    H = n * row_h
    maxv = maxv or max(v for _, v, _ in items)
    x0 = label_w
    x1 = width - value_w
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{H}" viewBox="0 0 {width} {H}" font-family="Segoe UI, sans-serif">']
    for i, (label, v, color) in enumerate(items):
        cy = i * row_h + row_h / 2
        o.append(f'<text x="0" y="{cy:.1f}" dominant-baseline="central" font-size="{lsize}" fill="{label_color}">{label}</text>')
        o.append(f'<rect x="{x0}" y="{cy - bar_h/2:.1f}" width="{x1 - x0}" height="{bar_h}" rx="{bar_h/2}" fill="{track}"/>')
        bw = max(bar_h, (x1 - x0) * v / maxv) if v > 0 else 2
        o.append(f'<rect x="{x0}" y="{cy - bar_h/2:.1f}" width="{bw:.1f}" height="{bar_h}" rx="{bar_h/2}" fill="{color}"/>')
        o.append(f'<text x="{x1 + 7}" y="{cy:.1f}" dominant-baseline="central" font-family="Bahnschrift, Segoe UI, sans-serif" font-weight="700" font-size="{vsize}" fill="{val_color}">{v:g}{suffix}</text>')
    o.append('</svg>')
    return "".join(o)


def vbar(items, width, height, bottom=30, top=24, bar_max=46, slot_pad=0.34,
         suffix="", lsize=10.5, vsize=12, baseline=True, baseline_color=LINE,
         label_color=INK2, val_color=INK, lh=12.5, rx=5):
    """Vertical columns. items = [(label(may contain \\n), value, color), ...]"""
    n = len(items)
    maxv = max(v for _, v, _ in items)
    base_y = height - bottom
    plot_h = base_y - top
    slot = width / n
    bw = min(bar_max, slot * (1 - slot_pad))
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Segoe UI, sans-serif">']
    if baseline:
        o.append(f'<line x1="0" y1="{base_y}" x2="{width}" y2="{base_y}" stroke="{baseline_color}" stroke-width="1"/>')
    for i, (label, v, color) in enumerate(items):
        cx = slot * i + slot / 2
        bh = plot_h * v / maxv
        y = base_y - bh
        o.append(f'<rect x="{cx - bw/2:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="{rx}" fill="{color}"/>')
        o.append(f'<text x="{cx:.1f}" y="{y - 6:.1f}" text-anchor="middle" font-family="Bahnschrift, Segoe UI, sans-serif" font-weight="700" font-size="{vsize}" fill="{val_color}">{v:g}{suffix}</text>')
        for j, ln in enumerate(label.split("\n")):
            o.append(f'<text x="{cx:.1f}" y="{base_y + 15 + j * lh:.1f}" text-anchor="middle" font-size="{lsize}" fill="{label_color}">{ln}</text>')
    o.append('</svg>')
    return "".join(o)


def dotplot(items, width, label_w=108, row_h=30, vmin=1, vmax=5, track=TRACK,
            label_color=INK2, val_color=INK, lsize=10.8, vsize=12, suffix=""):
    """Lollipop / dot plot on a 1-5 mean scale. items = [(label, value, color), ...]"""
    n = len(items)
    H = n * row_h + 4
    x0 = label_w
    x1 = width - 42
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{H}" viewBox="0 0 {width} {H}" font-family="Segoe UI, sans-serif">']
    for i, (label, v, color) in enumerate(items):
        cy = i * row_h + row_h / 2
        o.append(f'<text x="0" y="{cy:.1f}" dominant-baseline="central" font-size="{lsize}" fill="{label_color}">{label}</text>')
        o.append(f'<rect x="{x0}" y="{cy - 3.5}" width="{x1 - x0}" height="7" rx="3.5" fill="{track}"/>')
        px = x0 + (x1 - x0) * (v - vmin) / (vmax - vmin)
        o.append(f'<rect x="{x0}" y="{cy - 3.5}" width="{px - x0:.1f}" height="7" rx="3.5" fill="{color}" opacity="0.28"/>')
        o.append(f'<circle cx="{px:.1f}" cy="{cy:.1f}" r="7.2" fill="{color}" stroke="#FFFDF9" stroke-width="2.4"/>')
        o.append(f'<text x="{x1 + 10}" y="{cy:.1f}" dominant-baseline="central" font-family="Bahnschrift, Segoe UI, sans-serif" font-weight="700" font-size="{vsize}" fill="{val_color}">{v:.2f}{suffix}</text>')
    o.append('</svg>')
    return "".join(o)


def stacked(parts, width=200, height=8):
    """Tiny stacked bar. parts = [(share_float, color), ...]"""
    x = 0
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">']
    for share, color in parts:
        w = width * share
        o.append(f'<rect x="{x:.1f}" y="0" width="{max(w - 1.5, 1):.1f}" height="{height}" rx="{height/2}" fill="{color}"/>')
        x += w
    o.append('</svg>')
    return "".join(o)


def stackbar(parts):
    """Tiny CSS stacked bar. parts = [(share_float, color), ...]"""
    spans = "".join(f'<i style="flex:{s};background:{c}"></i>' for s, c in parts)
    return f'<div class="stackbar">{spans}</div>'


def mark(size=22, bg=ORANGE, fg="#FFFFFF"):
    inner = int(round(size * 0.66))
    return (f'<span class="mark" style="width:{size}px;height:{size}px;background:{bg}">'
            f'<svg viewBox="0 0 24 24" width="{inner}" height="{inner}" fill="none">'
            f'<path d="M12 3.2a5.4 5.4 0 0 0-5.4 5.4v3.1c0 .85-.32 1.66-.9 2.3l-.78.84c-.55.6-.13 1.56.68 1.56h12.8c.81 0 1.23-.96.68-1.56l-.78-.84a3.4 3.4 0 0 1-.9-2.3V8.6A5.4 5.4 0 0 0 12 3.2Z" fill="{fg}"/>'
            f'<path d="M9.9 18.5a2.3 2.3 0 0 0 4.2 0" stroke="{fg}" stroke-width="2" stroke-linecap="round"/>'
            f'</svg></span>')


# ----------------------------------------------------------------------------
# Reusable blocks
# ----------------------------------------------------------------------------
def phead(section):
    return (f'<div class="phead"><div class="brand">{mark(22)}<span class="brandname">MESS MODE</span></div>'
            f'<div class="phead-right">{section}</div></div>')


def pfoot(n, total=7):
    return (f'<div class="pfoot"><span>SWIGGY FOOD FOR THOUGHT 2.0 &nbsp;·&nbsp; BUSINESS CASE &amp; CONCEPT ABSTRACT</span>'
            f'<span><b>{n:02d}</b> / {total:02d}</span></div>')


def sechead(num, label, title, sub=None):
    s = (f'<div class="sechead"><div class="eyebrow"><span class="eyn">{num}</span>{label}</div>'
         f'<h2>{title}</h2>')
    if sub:
        s += f'<p class="sub">{sub}</p>'
    s += '</div>'
    return s


def phone():
    meals = [
        ("FR", "Fried Rice + Manchurian", "★ 4.2 · 22 min · Veg", "₹99", "Cheapest", "tile-y", "tag-o"),
        ("KR", "Paneer Kathi Roll", "★ 4.3 · 16 min · Veg", "₹115", "Fastest", "tile-g", "tag-f"),
        ("TH", "Mini Thali + Curd Rice", "★ 4.1 · 26 min · Veg", "₹109", "Best value", "tile-p", "tag-g"),
    ]
    meal_html = ""
    for mono, name, meta, price, tag, tile, tagc in meals:
        meal_html += (
            f'<div class="meal"><div class="mtile {tile}">{mono}</div>'
            f'<div class="mmid"><div class="mname">{name}</div><div class="mmeta">{meta}</div></div>'
            f'<div class="mright"><div class="mprice">{price}</div><div class="mtag {tagc}">{tag}</div></div></div>'
        )
    return f'''<div class="phone">
  <div class="screen">
    <div class="sbar"><span class="stime">6:00</span><span class="sicons"><i></i><i></i><i></i><b></b></span></div>
    <div class="apphead">{mark(21)}<span class="appname">Mess Mode</span><span class="appchip">CMRCET · Block A</span></div>
    <div class="alertcard">
      <div class="ac-top"><span class="ac-chip">6:00 PM &nbsp;·&nbsp; DINNER IN 90 MIN</span><span class="ac-bell"><svg viewBox="0 0 24 24" width="13" height="13" fill="none"><path d="M12 3.2a5.4 5.4 0 0 0-5.4 5.4v3.1c0 .85-.32 1.66-.9 2.3l-.78.84c-.55.6-.13 1.56.68 1.56h12.8c.81 0 1.23-.96.68-1.56l-.78-.84a3.4 3.4 0 0 1-.9-2.3V8.6A5.4 5.4 0 0 0 12 3.2Z" fill="#F7EFE3"/><path d="M9.9 18.5a2.3 2.3 0 0 0 4.2 0" stroke="#F7EFE3" stroke-width="2" stroke-linecap="round"/></svg></span></div>
      <div class="ac-title">Tonight's mess has a dish you usually skip.</div>
      <div class="ac-sub">Bitter gourd &amp; ridge gourd &nbsp;·&nbsp; served 7:30–9:00 PM</div>
    </div>
    <div class="mlabel"><b>3 meals under ₹120</b> that can reach you before mess closes</div>
    <div class="meals">{meal_html}</div>
    <div class="skipstrip"><div class="ssl">Your skip list · learned from your taps</div><div class="ssrow"><span>Bitter gourd ✓</span><span>Gourd &amp; pumpkin ✓</span><span>+ 4 more</span></div></div>
    <div class="mnote">Only sent when tonight’s menu matches your skip list &nbsp;·&nbsp; Edit</div>
    <div class="cta">Order in one tap <span>→</span></div>
    <div class="ctasub">Arrives by 7:12 PM &nbsp;·&nbsp; powered by Swiggy MCP</div>
  </div>
</div>'''


# ----------------------------------------------------------------------------
# CSS
# ----------------------------------------------------------------------------
CSS = r"""
@page { size: A4; margin: 0; }
:root{
  --paper:#FAF4EA; --card:#FFFDF9; --card2:#F3EADC; --ink:#1D1712; --ink2:#463B32;
  --muted:#84776A; --line:#E5D9C9; --line2:#EFE6D9; --orange:#EE5A12; --orange2:#FF9B54;
  --orangeSoft:#FFE3D0; --forest:#1F5C49; --forestSoft:#DBEBE3; --gold:#E9B949;
  --goldSoft:#FBF0D2; --berry:#B23A2E; --dark:#17120E; --cream:#F7EFE3; --creamMut:#B9AD9F;
}
*{ box-sizing:border-box; }
html, body{ margin:0; padding:0; }
body{ font-family:'Segoe UI','Segoe UI Variable Text',sans-serif; color:var(--ink); background:#cfc5b6;
  -webkit-print-color-adjust:exact; print-color-adjust:exact; }
.page{ position:relative; width:210mm; height:297mm; background:var(--paper); overflow:hidden;
  break-after:page; page-break-after:always; }
.page:last-child{ break-after:auto; page-break-after:auto; }
@media screen{
  body{ padding:26px 0; }
  .page{ margin:0 auto 26px; box-shadow:0 14px 48px rgba(20,14,10,.28); }
}
.pw{ position:absolute; inset:0; padding:38px 48px 30px 48px; display:flex; flex-direction:column; }
.pw.cover{ padding:40px 48px 34px 48px; }

/* ---------- header / footer ---------- */
.phead{ flex:none; display:flex; align-items:center; justify-content:space-between;
  padding-bottom:10px; border-bottom:1px solid var(--line); margin-bottom:16px; height:39px; }
.brand{ display:flex; align-items:center; gap:8px; }
.brandname{ font-family:'Bahnschrift','Segoe UI',sans-serif; font-weight:700; font-size:13.5px; letter-spacing:.14em; color:var(--ink); }
.phead-right{ font-family:Consolas,monospace; font-size:9px; letter-spacing:.16em; text-transform:uppercase; color:var(--muted); }
.mark{ display:inline-flex; align-items:center; justify-content:center; border-radius:7px; flex:none; }
.pfoot{ flex:none; display:flex; justify-content:space-between; align-items:center; padding-top:9px;
  border-top:1px solid var(--line); font-family:Consolas,monospace; font-size:8px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--muted); }
.pfoot b{ font-family:'Bahnschrift',sans-serif; font-size:11.5px; color:var(--orange); letter-spacing:.06em; }
.pbody{ flex:1 1 auto; min-height:0; display:flex; flex-direction:column; }

/* ---------- section heading ---------- */
.sechead{ flex:none; margin-bottom:14px; }
.eyebrow{ display:inline-flex; align-items:center; gap:8px; font-family:Consolas,monospace; font-size:9.5px;
  letter-spacing:.16em; text-transform:uppercase; color:var(--orange); font-weight:700; }
.eyn{ display:inline-flex; align-items:center; justify-content:center; background:var(--orange); color:#fff;
  font-family:'Bahnschrift',sans-serif; font-size:10px; letter-spacing:.04em; padding:2px 6px 1px; border-radius:5px; }
.sechead h2{ margin:8px 0 0; font-family:'Bahnschrift','Segoe UI',sans-serif; font-weight:700; font-size:30px;
  line-height:1.04; letter-spacing:-.012em; color:var(--ink); }
.sechead .sub{ margin:7px 0 0; font-size:12px; line-height:1.45; color:var(--ink2); max-width:672px; }

/* ---------- generic ---------- */
b, strong{ font-weight:700; color:var(--ink); }
.card{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:15px 16px; }
.darkcard{ background:var(--dark); color:var(--cream); border-radius:18px; padding:17px 18px; }
.blocklabel{ font-family:Consolas,monospace; font-size:9.5px; letter-spacing:.16em; text-transform:uppercase;
  color:var(--orange); font-weight:700; margin-bottom:8px; display:flex; align-items:center; gap:8px; }
.blocklabel::after{ content:''; height:1px; flex:1; background:var(--line); }
.ctitle{ font-family:'Bahnschrift','Segoe UI',sans-serif; font-weight:700; font-size:13.5px; color:var(--ink); line-height:1.15; }
.csub{ font-family:Consolas,monospace; font-size:8.5px; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); margin-top:3px; }
.ccap{ font-size:10.8px; line-height:1.42; color:var(--ink2); margin-top:9px; }
.ccap b{ color:var(--ink); }

/* ---------- page 2 ---------- */
.two{ display:grid; grid-template-columns: minmax(0,1.2fr) minmax(0,.8fr); gap:24px; align-items:start; }
.abstract p{ margin:0 0 10px; font-size:12.5px; line-height:1.52; color:var(--ink2); }
.abstract p.lead{ font-size:13.4px; line-height:1.52; color:var(--ink); }
.abstract p:last-child{ margin-bottom:0; }
.abstract em{ font-family:Georgia,'Times New Roman',serif; color:var(--ink); }
.probs{ margin-top:14px; display:flex; flex-direction:column; gap:9px; }
.prob{ display:flex; gap:11px; align-items:flex-start; }
.probnum{ flex:none; width:28px; height:28px; border-radius:9px; background:var(--orangeSoft); color:var(--orange);
  font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:12px; display:flex; align-items:center; justify-content:center; }
.prob p{ margin:0; font-size:12px; line-height:1.48; color:var(--ink2); }
.prob p b{ color:var(--ink); }
.pipeline{ margin-top:auto; background:var(--card); border:1px solid var(--line); border-radius:15px; padding:11px 13px; display:flex; align-items:center; gap:6px; }
.pipeline .pl-label{ flex:none; font-family:Consolas,monospace; font-size:8px; letter-spacing:.12em; text-transform:uppercase; color:var(--muted); line-height:1.35; width:68px; }
.pipeline .pl-label b{ display:block; color:var(--orange); font-weight:700; font-size:8.6px; }
.pipe{ flex:1; display:flex; align-items:center; gap:5px; min-width:0; }
.pnode{ flex:1; background:var(--card2); border-radius:10px; padding:6px 8px; min-width:0; }
.pnode .pn{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10.4px; color:var(--ink); line-height:1.15; white-space:nowrap; }
.pnode .pd{ font-size:8.6px; color:var(--muted); line-height:1.25; margin-top:2px; white-space:nowrap; }
.pnode.o{ background:var(--orange); } .pnode.o .pn{ color:#fff; } .pnode.o .pd{ color:#FFD9C2; }
.pnode.d{ background:var(--dark); } .pnode.d .pn{ color:var(--cream); } .pnode.d .pd{ color:var(--creamMut); }
.parr{ flex:none; color:var(--orange); font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:12px; }
.stats2{ display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.stat{ background:var(--card); border:1px solid var(--line); border-radius:15px; padding:12px 13px 11px; }
.stat .num{ font-family:'Bahnschrift','Segoe UI',sans-serif; font-weight:700; font-size:36px; line-height:.95;
  color:var(--orange); letter-spacing:-.01em; }
.stat .num small{ font-size:19px; }
.stat .lbl{ font-size:10.8px; line-height:1.34; color:var(--ink2); margin-top:6px; font-weight:600; }
.stat .src{ font-family:Consolas,monospace; font-size:8px; letter-spacing:.09em; color:var(--muted); margin-top:5px; text-transform:uppercase; }
.quote{ font-family:Georgia,'Times New Roman',serif; font-size:14px; line-height:1.44; color:var(--cream); margin:6px 0 0; }
.quote b{ color:#fff; }
.quoteby{ font-family:Consolas,monospace; font-size:8.5px; letter-spacing:.14em; text-transform:uppercase; color:var(--orange2); font-weight:700; }
.why{ margin-top:10px; }
.why .ctitle{ font-size:12.5px; }
.why p{ margin:5px 0 0; font-size:11px; line-height:1.45; color:var(--ink2); }
.rcol{ display:flex; flex-direction:column; gap:10px; }

/* ---------- page 3 : insight ---------- */
.insrow{ display:grid; gap:10px; margin-bottom:10px; }
.insrow.a{ grid-template-columns: 262px minmax(0,1fr); }
.insrow.b{ grid-template-columns: minmax(0,1.05fr) minmax(0,.95fr); }
.insrow.c{ grid-template-columns: minmax(0,1fr); }
.insightcard{ display:flex; flex-direction:column; padding:13px 15px 12px; }
.insightcard .chart{ margin-top:7px; }
.insightcard .ccap{ margin-top:7px; font-size:10.5px; }
.insightcard .ctitle{ font-size:13px; }
.minisplit{ display:grid; grid-template-columns: 1fr 1fr; gap:14px; }
.bigcheck{ margin-top:10px; padding-top:10px; border-top:1px dashed var(--line); display:flex; align-items:center; gap:12px; }
.bigcheck .bcnum{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:28px; color:var(--forest); line-height:1; }
.bigcheck .bctxt{ font-size:10.6px; line-height:1.36; color:var(--ink2); }
.bigcheck .bctxt b{ display:block; color:var(--ink); font-size:11px; }
.widechart{ display:grid; grid-template-columns: 430px 1fr; gap:20px; align-items:center; }
.notes h4{ margin:0 0 6px; font-family:Consolas,monospace; font-size:8.8px; letter-spacing:.14em; text-transform:uppercase; color:var(--orange); }
.notes ul{ margin:0; padding:0; list-style:none; display:flex; flex-direction:column; gap:7px; }
.notes li{ font-size:10.8px; line-height:1.42; color:var(--ink2); padding-left:13px; position:relative; }
.notes li::before{ content:''; position:absolute; left:0; top:5px; width:5px; height:5px; border-radius:50%; background:var(--orange); }
.notes li b{ color:var(--ink); }
.sowhat{ display:grid; grid-template-columns: 84px repeat(3, minmax(0,1fr)); gap:10px; align-items:stretch; margin-top:auto; }
.sowhat .label{ background:var(--dark); color:var(--cream); border-radius:14px; display:flex; flex-direction:column;
  align-items:center; justify-content:center; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:13px;
  letter-spacing:.1em; line-height:1.15; text-align:center; padding:8px; }
.sowhat .label span{ color:var(--orange2); font-family:Consolas,monospace; font-size:7.6px; letter-spacing:.14em; font-weight:400; margin-bottom:3px; }
.sw{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:8px 11px; }
.sw .swh{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:11px; letter-spacing:.05em; color:var(--orange); text-transform:uppercase; }
.sw p{ margin:3px 0 0; font-size:10.2px; line-height:1.36; color:var(--ink2); }

/* ---------- cover ---------- */
.coverbg{ position:absolute; inset:0; background:
  radial-gradient(430px 430px at 78% 36%, rgba(238,90,18,.36), transparent 70%),
  radial-gradient(560px 560px at 4% 104%, rgba(31,92,73,.42), transparent 72%),
  #17120E; }
.covergrid{ position:absolute; inset:0; background-image:
  linear-gradient(rgba(247,239,227,.05) 1px, transparent 1px),
  linear-gradient(90deg, rgba(247,239,227,.05) 1px, transparent 1px);
  background-size:44px 44px; }
.coverring{ position:absolute; width:520px; height:520px; border-radius:50%; border:1px solid rgba(247,239,227,.12);
  right:12px; top:196px; }
.coverring.r2{ width:620px; height:620px; right:-38px; top:146px; border-color:rgba(247,239,227,.07); }
.cw{ position:relative; z-index:2; display:flex; flex-direction:column; height:100%; }
.ctop{ display:flex; justify-content:space-between; align-items:center; }
.ctop .brandname{ color:var(--cream); }
.ctop-right{ font-family:Consolas,monospace; font-size:8.8px; letter-spacing:.16em; text-transform:uppercase; color:var(--creamMut); text-align:right; line-height:1.5; }
.ctop-right b{ color:var(--cream); font-weight:400; }
.cmain{ flex:1 1 auto; display:grid; grid-template-columns: 1fr 300px; gap:14px; align-items:center; padding:10px 0 14px; }
.c-eyebrow{ display:inline-flex; align-items:center; gap:8px; font-family:Consolas,monospace; font-size:9.5px; letter-spacing:.16em;
  text-transform:uppercase; color:var(--orange2); font-weight:700; }
.c-eyebrow i{ width:22px; height:1px; background:var(--orange2); display:inline-block; }
.c-title{ margin:14px 0 0; font-family:'Bahnschrift','Segoe UI',sans-serif; font-weight:700; font-size:112px; line-height:.82;
  letter-spacing:-.018em; color:var(--cream); }
.c-title .o{ color:var(--orange); }
.c-tag{ margin:22px 0 0; font-family:Georgia,'Times New Roman',serif; font-style:italic; font-size:23px; line-height:1.24; color:var(--cream); max-width:400px; }
.c-lede{ margin:13px 0 0; font-size:12.6px; line-height:1.55; color:#D3C7B7; max-width:395px; }
.c-lede b{ color:var(--cream); }
.c-chips{ display:flex; flex-wrap:wrap; gap:7px; margin-top:16px; max-width:420px; }
.cchip{ font-family:Consolas,monospace; font-size:8.6px; letter-spacing:.09em; text-transform:uppercase; color:var(--cream);
  border:1px solid rgba(247,239,227,.24); border-radius:999px; padding:5px 10px; background:rgba(247,239,227,.05); }
.cchip b{ color:var(--orange2); font-weight:400; }
.ctoc{ display:grid; grid-template-columns: 1fr 1fr; gap:6px 18px; margin-top:42px; padding-top:10px; border-top:1px solid rgba(247,239,227,.16); max-width:390px; }
.ctoc span{ font-family:Consolas,monospace; font-size:8.2px; letter-spacing:.09em; text-transform:uppercase; color:var(--creamMut); }
.ctoc b{ color:var(--orange2); font-weight:400; margin-right:6px; }
.cph{ display:flex; flex-direction:column; align-items:center; justify-content:center; position:relative; }
.cph .phone{ transform:rotate(2.2deg); margin-bottom:2px; }
.cphone-note{ background:var(--cream); color:var(--ink); border-radius:12px;
  padding:8px 12px; font-size:9.6px; line-height:1.3; box-shadow:0 10px 26px rgba(0,0,0,.35); transform:rotate(-2deg); margin-top:-4px; position:relative; z-index:3; }
.cphone-note b{ display:block; font-family:'Bahnschrift',sans-serif; font-size:10.5px; }
.cphone-note span{ color:var(--orange); font-family:'Bahnschrift',sans-serif; font-weight:700; }
.cstats-label{ font-family:Consolas,monospace; font-size:8.4px; letter-spacing:.16em; text-transform:uppercase; color:var(--creamMut); margin-bottom:9px; }
.cstats-label b{ color:var(--orange2); font-weight:400; }
.cstats{ display:grid; grid-template-columns: 1.05fr 1.1fr 1.15fr 1fr; border-top:1px solid rgba(247,239,227,.2); padding-top:13px; }
.cstat{ padding-right:16px; border-right:1px solid rgba(247,239,227,.14); }
.cstat:last-child{ border-right:none; padding-right:0; }
.cstat + .cstat{ padding-left:16px; }
.cstat .n{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:29px; line-height:1; color:var(--cream); letter-spacing:-.01em; }
.cstat .n em{ font-style:normal; color:var(--orange2); }
.cstat .t{ font-size:10px; line-height:1.38; color:var(--creamMut); margin-top:5px; }
.cfoot{ display:flex; justify-content:space-between; margin-top:12px; font-family:Consolas,monospace; font-size:8px;
  letter-spacing:.14em; text-transform:uppercase; color:rgba(247,239,227,.45); }

/* ---------- phone mock ---------- */
.phone{ width:270px; height:568px; background:#0D0A08; border-radius:42px; padding:9px; flex:none;
  box-shadow:0 30px 60px rgba(0,0,0,.45), 0 0 0 1px rgba(255,255,255,.08) inset; position:relative; }
.phone::before{ content:''; position:absolute; top:17px; left:50%; transform:translateX(-50%); width:72px; height:16px;
  background:#0D0A08; border-radius:999px; z-index:5; }
.screen{ width:100%; height:100%; background:#FAF4EA; border-radius:34px; padding:13px 12px 12px; display:flex;
  flex-direction:column; overflow:hidden; position:relative; }
.sbar{ display:flex; justify-content:space-between; align-items:center; padding:0 6px 0 8px; height:16px; flex:none; }
.stime{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:11px; color:var(--ink); }
.sicons{ display:flex; align-items:center; gap:2px; }
.sicons i{ display:block; width:3px; background:var(--ink); border-radius:1px; }
.sicons i:nth-child(1){ height:4px; } .sicons i:nth-child(2){ height:6px; } .sicons i:nth-child(3){ height:8px; }
.sicons b{ display:block; width:16px; height:8px; border:1.2px solid var(--ink); border-radius:2.5px; margin-left:4px; position:relative; }
.sicons b::after{ content:''; position:absolute; left:1.5px; top:1.5px; right:4px; bottom:1.5px; background:var(--ink); border-radius:1px; }
.apphead{ display:flex; align-items:center; gap:6px; padding:9px 2px 8px; flex:none; }
.appname{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:13px; letter-spacing:.01em; color:var(--ink); }
.appchip{ margin-left:auto; font-family:Consolas,monospace; font-size:7.3px; letter-spacing:.05em; text-transform:uppercase; color:var(--ink2);
  background:#EFE5D6; padding:3px 6px; border-radius:999px; }
.alertcard{ background:var(--ink); border-radius:16px; padding:12px 12px 12px; flex:none; }
.ac-top{ display:flex; justify-content:space-between; align-items:center; margin-bottom:8px; }
.ac-chip{ font-family:Consolas,monospace; font-size:7.1px; letter-spacing:.1em; color:#FFB27E; font-weight:700; }
.ac-bell{ width:20px; height:20px; border-radius:50%; background:rgba(238,90,18,.28); display:flex; align-items:center; justify-content:center; }
.ac-title{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:15px; line-height:1.16; color:var(--cream); letter-spacing:.005em; }
.ac-sub{ font-size:8.8px; color:#B9AD9F; margin-top:6px; line-height:1.3; }
.mlabel{ font-size:9.1px; color:var(--ink2); line-height:1.3; margin:10px 2px 7px; flex:none; }
.mlabel b{ color:var(--ink); }
.meals{ display:flex; flex-direction:column; gap:6px; flex:none; }
.meal{ background:#FFFDF9; border:1px solid var(--line); border-radius:13px; padding:7px 8px; display:flex; align-items:center; gap:7px; }
.mtile{ width:36px; height:36px; border-radius:10px; flex:none; display:flex; align-items:center; justify-content:center;
  font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:11px; letter-spacing:.02em; }
.tile-y{ background:#F6DA98; color:#5B4310; } .tile-g{ background:#CFE4D6; color:#1F5C49; } .tile-p{ background:#FFD3B4; color:#8A3A12; }
.mmid{ min-width:0; flex:1; }
.mname{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10.4px; color:var(--ink); line-height:1.12; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.mmeta{ font-size:7.9px; color:var(--muted); margin-top:2px; white-space:nowrap; }
.mright{ flex:none; text-align:right; }
.mprice{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:12px; color:var(--ink); line-height:1; }
.mtag{ display:inline-block; font-family:Consolas,monospace; font-size:6.2px; letter-spacing:.05em; text-transform:uppercase;
  padding:2px 4px; border-radius:4px; margin-top:3px; white-space:nowrap; }
.tag-o{ background:var(--orangeSoft); color:#B8430A; } .tag-f{ background:var(--forestSoft); color:#174839; } .tag-g{ background:var(--goldSoft); color:#6E520E; }
.mnote{ font-size:7.6px; color:var(--muted); text-align:center; margin-top:7px; line-height:1.3; flex:none; }
.skipstrip{ margin-top:8px; padding:7px 8px 7px; background:#F1E7D8; border-radius:11px; flex:none; }
.skipstrip .ssl{ font-family:Consolas,monospace; font-size:6.6px; letter-spacing:.11em; text-transform:uppercase; color:var(--muted); font-weight:700; }
.ssrow{ display:flex; gap:4px; margin-top:4px; }
.ssrow span{ font-size:7.5px; font-weight:600; color:var(--ink2); background:#FFFDF9; border:1px solid var(--line); border-radius:999px; padding:2px 5px; white-space:nowrap; }
.ssrow span:first-child{ background:var(--orangeSoft); border-color:#F8C6A6; color:#8A3A12; }
.cta{ margin-top:auto; background:var(--orange); color:#fff; text-align:center; font-family:'Bahnschrift',sans-serif;
  font-weight:700; font-size:13px; letter-spacing:.01em; height:42px; line-height:42px; border-radius:13px; flex:none; }
.cta span{ margin-left:3px; }
.ctasub{ font-size:7.5px; color:var(--muted); text-align:center; margin-top:5px; flex:none; }

/* ---------- page 4 : solution ---------- */
.flow{ display:grid; grid-template-columns: repeat(5, minmax(0,1fr)); gap:8px; margin-bottom:11px; }
.fstep{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:10px 10px 9px; position:relative; }
.fstep .fn{ display:flex; align-items:center; gap:6px; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10.5px;
  letter-spacing:.08em; text-transform:uppercase; color:var(--orange); }
.fstep .fn i{ width:19px; height:19px; border-radius:50%; background:var(--orange); color:#fff; font-style:normal;
  display:inline-flex; align-items:center; justify-content:center; font-size:10px; letter-spacing:0; }
.fstep h4{ margin:6px 0 0; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:12.8px; color:var(--ink); line-height:1.12; }
.fstep p{ margin:4px 0 0; font-size:9.7px; line-height:1.4; color:var(--ink2); }
.solmid{ display:grid; grid-template-columns: 238px minmax(0,1fr); gap:20px; align-items:center; margin-bottom:10px; }
.phone-wrap{ display:flex; justify-content:center; align-items:center; }
.phone-wrap .phone{ zoom:.79; }
.anat{ display:flex; flex-direction:column; gap:1px; }
.anatomy{ display:grid; grid-template-columns: 70px 1fr; gap:3px 11px; align-items:baseline; padding:6px 0; border-bottom:1px solid var(--line2); }
.anatomy:last-child{ border-bottom:none; }
.anatomy .k{ font-family:Consolas,monospace; font-size:8.5px; letter-spacing:.12em; text-transform:uppercase; color:var(--orange); font-weight:700; }
.anatomy .v{ font-size:11.3px; line-height:1.4; color:var(--ink2); }
.anatomy .v b{ color:var(--ink); }
.principles{ display:flex; flex-wrap:wrap; gap:6px; margin-top:9px; }
.pr{ font-size:9.8px; line-height:1.25; color:var(--ink2); background:var(--card); border:1px solid var(--line);
  border-radius:999px; padding:5px 9px; }
.pr b{ color:var(--orange); }
.cmpwrap{ margin-top:auto; }
table.cmp{ width:100%; border-collapse:separate; border-spacing:0; font-size:10.4px; line-height:1.34; }
.cmp th{ text-align:left; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10.6px; color:var(--ink2);
  padding:6px 10px; border-bottom:1px solid var(--ink); }
.cmp th:first-child{ width:24%; }
.cmp th.hl{ background:var(--orange); color:#fff; border-radius:10px 10px 0 0; }
.cmp td{ padding:6px 10px; border-bottom:1px solid var(--line2); color:var(--ink2); vertical-align:middle; }
.cmp td:first-child{ font-weight:600; color:var(--ink); font-size:10.6px; }
.cmp td.hl{ background:var(--orangeSoft); color:#3B1A06; font-weight:600; }
.cmp tr:last-child td{ border-bottom:none; }
.cmp tr:last-child td.hl{ border-radius:0 0 10px 10px; }
.cmp .no{ color:var(--muted); }
.cmpnote{ font-size:9.6px; color:var(--muted); margin-top:7px; line-height:1.35; }

/* ---------- page 5 : validation ---------- */
.vstats{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:9px; margin-bottom:10px; }
.vstat{ background:var(--card); border:1px solid var(--line); border-radius:15px; padding:10px 12px 9px; min-width:0; }
.stackbar{ display:flex; gap:2px; height:6px; }
.stackbar i{ display:block; height:6px; border-radius:3px; min-width:2px; }
.vstat .n{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:31px; line-height:1; color:var(--orange); letter-spacing:-.01em; }
.vstat .n small{ font-size:15px; color:var(--ink2); font-weight:700; }
.vstat .t{ font-size:10.4px; line-height:1.32; color:var(--ink2); margin-top:5px; min-height:27px; }
.vstat .t b{ color:var(--ink); }
.vstat .sb{ margin-top:6px; }
.vchips{ display:flex; justify-content:space-between; margin-top:8px; font-family:Consolas,monospace; font-size:8.2px; letter-spacing:.06em; text-transform:uppercase; color:var(--muted); }
.vchips b{ font-weight:700; }
.vgrid{ display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap:10px; margin-bottom:10px; }
.vgrid2{ display:grid; grid-template-columns: minmax(0,1.04fr) minmax(0,.96fr); gap:10px; }
.vcard{ padding:12px 14px 11px; }
.vcard .chart{ margin-top:6px; }
.vcard .ccap{ margin-top:6px; font-size:10.4px; }
.kv{ display:flex; gap:10px; margin-top:8px; }
.kv .box{ flex:1; background:var(--card2); border-radius:11px; padding:8px 9px; }
.kv .box .n{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:19px; color:var(--ink); line-height:1; }
.kv .box .n em{ font-style:normal; color:var(--orange); }
.kv .box .t{ font-size:9.3px; line-height:1.32; color:var(--ink2); margin-top:3px; }
.evidence{ display:flex; flex-direction:column; gap:6px; margin-top:8px; }
.evrow{ display:flex; gap:8px; align-items:flex-start; font-size:10.5px; line-height:1.4; color:var(--ink2); }
.evrow .dot{ flex:none; width:7px; height:7px; border-radius:50%; background:var(--orange); margin-top:4px; }
.evrow b{ color:var(--ink); }
.caveat{ background:var(--goldSoft); border:1px solid #EBD9A9; border-radius:16px; padding:14px 15px; height:100%; }
.caveat .cl{ font-family:Consolas,monospace; font-size:9px; letter-spacing:.14em; text-transform:uppercase; color:#7A5A0C; font-weight:700; margin-bottom:6px; }
.caveat p{ margin:0 0 6px; font-size:10.6px; line-height:1.43; color:#4A3B17; }
.caveat p:last-child{ margin-bottom:0; }
.caveat b{ color:#2E2408; }
.caveat .nextlbl{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10.6px; color:#2E2408; margin-top:7px; }

/* ---------- page 6 : impact ---------- */
.impact{ display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:11px; margin-bottom:12px; }
.icard{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:14px 15px; }
.icard .who{ display:flex; align-items:center; gap:8px; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:13px; color:var(--ink); }
.icard .who .ic{ width:26px; height:26px; border-radius:8px; display:inline-flex; align-items:center; justify-content:center; font-size:13px; }
.ic-o{ background:var(--orangeSoft); color:var(--orange); } .ic-f{ background:var(--forestSoft); color:var(--forest); } .ic-g{ background:var(--goldSoft); color:#7A5A0C; }
.icard p{ margin:8px 0 0; font-size:10.9px; line-height:1.48; color:var(--ink2); }
.icard p b{ color:var(--ink); }
.icard .mini{ margin-top:8px; padding-top:8px; border-top:1px dashed var(--line); font-size:9.8px; color:var(--muted); line-height:1.38; }
.icard.darkic{ background:var(--dark); border-color:var(--dark); }
.icard.darkic .who{ color:var(--cream); }
.icard.darkic p{ color:#CFC3B3; } .icard.darkic p b{ color:var(--cream); }
.icard.darkic .mini{ border-top-color:rgba(247,239,227,.18); color:var(--creamMut); }
.assets{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:10px; margin-bottom:12px; }
.asset{ background:var(--card2); border-radius:13px; padding:10px 12px; }
.asset .an{ font-family:Consolas,monospace; font-size:8.2px; letter-spacing:.12em; text-transform:uppercase; color:var(--orange); font-weight:700; }
.asset .at{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:11.6px; color:var(--ink); margin-top:3px; line-height:1.18; }
.asset .ad{ font-size:9.4px; color:var(--ink2); line-height:1.36; margin-top:3px; }
.mathcard{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:14px 15px; margin-bottom:12px; }
.mathcard .mhead{ display:flex; justify-content:space-between; align-items:baseline; margin-bottom:10px; }
.mathcard .mhead .ctitle{ font-size:13px; }
.mathcard .mhead span{ font-family:Consolas,monospace; font-size:8px; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); }
.eq{ display:flex; align-items:stretch; gap:5px; }
.eq .e{ flex:1; background:var(--card2); border-radius:12px; padding:9px 10px 8px; position:relative; }
.eq .e .en{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:20px; line-height:1; color:var(--ink); letter-spacing:-.01em; }
.eq .e .en em{ font-style:normal; color:var(--orange); }
.eq .e .et{ font-size:9px; line-height:1.3; color:var(--ink2); margin-top:4px; }
.eq .e.res{ background:var(--dark); }
.eq .e.res .en{ color:var(--cream); } .eq .e.res .et{ color:var(--creamMut); }
.eq .op{ flex:none; display:flex; align-items:center; color:var(--orange); font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:15px; }
.mathnote{ font-size:9.9px; color:var(--ink2); line-height:1.42; margin-top:9px; }
.mathnote b{ color:var(--ink); }
.ladder{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:10px; margin-bottom:12px; }
.lad{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:11px 12px; position:relative; overflow:hidden; }
.lad .ln{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:11px; color:var(--orange); letter-spacing:.06em; }
.lad .lt{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:12.6px; color:var(--ink); margin-top:3px; line-height:1.15; }
.lad .ld{ font-size:9.6px; color:var(--ink2); line-height:1.38; margin-top:4px; }
.lad::after{ content:''; position:absolute; right:-14px; top:-14px; width:44px; height:44px; border-radius:50%; background:var(--orangeSoft); z-index:0; }
.lad .ln, .lad .lt, .lad .ld{ position:relative; z-index:1; }
.metrics{ background:var(--dark); border-radius:16px; padding:13px 15px; color:var(--cream); }
.metrics .mh{ display:flex; align-items:baseline; gap:10px; }
.metrics .mh b{ font-family:'Bahnschrift',sans-serif; font-size:12px; letter-spacing:.08em; text-transform:uppercase; color:var(--orange2); }
.metrics .mh span{ font-size:10px; color:var(--creamMut); }
.mchips{ display:flex; flex-wrap:wrap; gap:6px; margin-top:8px; }
.mchip{ font-size:9.8px; color:var(--cream); background:rgba(247,239,227,.09); border:1px solid rgba(247,239,227,.16);
  border-radius:999px; padding:4px 9px; }
.mchip i{ font-style:normal; color:var(--orange2); font-family:Consolas,monospace; font-size:8.5px; margin-right:4px; }

/* ---------- page 7 : execution & risks ---------- */
.timeline{ display:grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap:9px; margin-bottom:10px; }
.tl{ background:var(--card); border:1px solid var(--line); border-radius:15px; padding:11px 11px 10px; position:relative; }
.tl .td{ font-family:Consolas,monospace; font-size:8.5px; letter-spacing:.12em; text-transform:uppercase; color:var(--orange); font-weight:700; }
.tl h4{ margin:4px 0 0; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:13.2px; color:var(--ink); line-height:1.12; }
.tl p{ margin:4px 0 0; font-size:9.8px; line-height:1.4; color:var(--ink2); }
.tl .who{ display:inline-block; margin-top:6px; font-family:Consolas,monospace; font-size:7.4px; letter-spacing:.08em; text-transform:uppercase;
  color:var(--ink2); background:var(--card2); border-radius:999px; padding:2px 7px; }
.pilotrow{ display:grid; grid-template-columns: minmax(0,1.15fr) minmax(0,.85fr); gap:10px; margin-bottom:10px; }
.pilot{ background:var(--card); border:1px solid var(--line); border-radius:15px; padding:11px 13px; }
.pilot .ctitle{ font-size:12.6px; }
.wks{ display:flex; gap:8px; margin-top:9px; }
.wk{ flex:1; background:var(--card2); border-radius:10px; padding:7px 8px; }
.wk .wn{ font-family:Consolas,monospace; font-size:7.8px; letter-spacing:.1em; text-transform:uppercase; color:var(--orange); font-weight:700; }
.wk .wt{ font-size:9.5px; line-height:1.36; color:var(--ink2); margin-top:2px; }
.wk .wt b{ color:var(--ink); }
.split{ background:var(--dark); border-radius:15px; padding:12px 14px; color:var(--cream); }
.split .ctitle{ color:var(--cream); font-size:12.6px; }
.split .srow{ margin-top:8px; display:flex; gap:8px; align-items:flex-start; }
.split .srow .sicon{ flex:none; width:22px; height:22px; border-radius:7px; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10px;
  display:flex; align-items:center; justify-content:center; background:rgba(238,90,18,.28); color:var(--orange2); }
.split .srow .stxt{ font-size:9.8px; line-height:1.4; color:#CFC3B3; }
.split .srow .stxt b{ color:var(--cream); }
.stacknote{ font-size:9.6px; color:var(--muted); line-height:1.4; margin-top:8px; }
.risktable{ width:100%; border-collapse:collapse; margin-top:2px; }
.risktable th{ text-align:left; font-family:Consolas,monospace; font-size:8.2px; letter-spacing:.12em; text-transform:uppercase; color:var(--muted);
  padding:0 8px 6px 0; border-bottom:1px solid var(--ink); font-weight:700; }
.risktable td{ padding:5.5px 10px 5.5px 0; border-bottom:1px solid var(--line); vertical-align:top; font-size:9.9px; line-height:1.38; color:var(--ink2); }
.risktable tr:last-child td{ border-bottom:none; }
.risktable td.rk{ width:17%; }
.risktable td.rk b{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:11.2px; color:var(--ink); line-height:1.15; display:block; }
.risktable td.ev{ width:25%; color:var(--ink2); }
.risktable td.ev span{ display:block; font-family:Consolas,monospace; font-size:7.8px; letter-spacing:.06em; color:var(--muted); margin-top:2px; }
.risktable td.mt{ width:39%; }
.risktable td.sg{ width:19%; }
.risktable td.sg em{ font-style:normal; font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:10px; color:var(--orange); letter-spacing:.02em; }
.sources{ margin-top:10px; padding-top:8px; border-top:1px solid var(--line); font-size:8.6px; line-height:1.45; color:var(--muted); }
.sources b{ color:var(--ink2); }
.closing{ margin-top:8px; background:var(--dark); border-radius:15px; padding:10px 16px; display:flex; align-items:center; justify-content:space-between; }
.closing .cl1{ font-family:'Bahnschrift',sans-serif; font-weight:700; font-size:16px; color:var(--cream); letter-spacing:.005em; }
.closing .cl1 em{ font-style:normal; color:var(--orange2); }
.closing .cl2{ font-family:Consolas,monospace; font-size:8.4px; letter-spacing:.13em; text-transform:uppercase; color:var(--creamMut); }
"""


# ----------------------------------------------------------------------------
# PAGE 1 — COVER
# ----------------------------------------------------------------------------
def page_cover():
    return f'''<section class="page">
  <div class="coverbg"></div><div class="covergrid"></div>
  <div class="coverring"></div><div class="coverring r2"></div>
  <div class="pw cover"><div class="cw">
    <div class="ctop">
      <div class="brand">{mark(24)}<span class="brandname">MESS MODE</span></div>
      <div class="ctop-right"><b>Swiggy Food for Thought 2.0</b><br>Business case &amp; concept abstract · Dec 2026</div>
    </div>
    <div class="cmain">
      <div>
        <div class="c-eyebrow"><i></i>Swiggy Food for Thought 2.0 &nbsp;·&nbsp; Campus case study</div>
        <h1 class="c-title">MESS<br><span class="o">MODE</span></h1>
        <p class="c-tag">We know what’s for dinner before you decide to skip it.</p>
        <p class="c-lede">A nightly nudge that turns the hostel mess-skip into a <b>one-tap Swiggy order</b> — sent 90 minutes before service, only when tonight’s menu has a dish the student dislikes.</p>
        <div class="c-chips">
          <span class="cchip"><b>Campus</b> &nbsp;CMRCET, Hyderabad</span>
          <span class="cchip"><b>Primary research</b> &nbsp;n = 50 · 13 Dec 2026</span>
          <span class="cchip"><b>Prototype</b> &nbsp;5-day sprint · 2 builders</span>
        </div>
        <div class="ctoc">
          <span><b>01</b> Abstract &amp; problem</span>
          <span><b>02</b> Campus insight</span>
          <span><b>03</b> The solution</span>
          <span><b>04</b> Validation</span>
          <span><b>05</b> Business impact</span>
          <span><b>06</b> Execution &amp; risks</span>
        </div>
      </div>
      <div class="cph">
        {phone()}
        <div class="cphone-note"><b>The 6 PM nudge</b><span>₹99–₹115</span> · arrives before mess closes</div>
      </div>
    </div>
    <div>
      <div class="cstats-label">What 50 hostel students told us &nbsp;·&nbsp; <b>primary survey, CMRCET, 13 Dec 2026</b></div>
      <div class="cstats">
        <div class="cstat"><div class="n">72<em>%</em></div><div class="t">dislike 4+ mess meals a week (36/50)</div></div>
        <div class="cstat"><div class="n">66<em>%</em></div><div class="t">decide to skip &lt;30 min before mealtime (33/50)</div></div>
        <div class="cstat"><div class="n">3.48<em>/5</em></div><div class="t">mean stated likelihood to tap the 6 PM alert · 56% rate it 4–5</div></div>
        <div class="cstat"><div class="n">76<em>%</em></div><div class="t">would or might photograph the weekly menu in 30 sec (38/50)</div></div>
      </div>
      <div class="cfoot"><span>Abstract report · concept, campus validation, business case &amp; pilot plan</span><span>Team of 2 · CMRCET, Hyderabad</span></div>
    </div>
  </div></div>
</section>'''


# ----------------------------------------------------------------------------
# PAGE 2 — ABSTRACT & PROBLEM
# ----------------------------------------------------------------------------
def page_abstract():
    title = 'The skip is predictable. The nudge isn’t.'
    head = sechead("01", "Abstract &amp; problem", title)
    return f'''<section class="page"><div class="pw">
  {phead("01 &nbsp;·&nbsp; Abstract &amp; problem")}
  <div class="pbody">
    {head}
    <div class="two">
      <div class="abstract">
        <p class="lead">Every night, thousands of hostel students make the same small decision: look at the mess menu, find a dish they would rather avoid, ask friends what’s cooking instead, and decide — often minutes before service — whether tonight is worth skipping. In our survey of 50 hostel students at CMRCET, <b>72% dislike four or more mess meals a week</b>, <b>66% decide to skip less than 30 minutes before mealtime</b>, and <b>86% still learn the menu by asking friends</b>. No app owns this moment.</p>
        <p><b>Mess Mode gives it to Swiggy.</b> A campus rep photographs the weekly mess menu once; OCR turns it into a structured seven-day menu in about 30 seconds. Each student taps the dishes they would skip. Ninety minutes before dinner, if — and only if — tonight’s menu contains one of those dishes, the student gets one nudge: <em>“Tonight’s mess has a dish you usually skip. Here are three meals under ₹120 that can reach you before mess closes. Order in one tap.”</em> The tap builds the cart through Swiggy MCP.</p>
        <p><b>It is a context play, not a discount play.</b> Mess Mode reaches students at the highest-intent moment of their food day — so Swiggy spends less on incentives per order and earns a reason to be opened at 6 PM. In the survey, 56% rated the alert 4–5 on a 5-point scale (mean 3.5), 66% wanted it only on disliked-dish days, and 76% said they would or might help photograph the menu.</p>

        <div class="blocklabel" style="margin-top:15px">The problem</div>
        <div class="probs">
          <div class="prob"><div class="probnum">01</div><p><b>A menu-pattern trigger, not a bad-mood trigger.</b> Skip intent clusters around a few recurring dishes: bitter gourd &amp; ridge gourd (33/50), gourd &amp; pumpkin (31/50), the same dish twice a week (29/50) and mixed veg (26/50). 72% dislike 4+ mess meals a week, and 58% skipped 4+ meals in the last seven days.</p></div>
          <div class="prob"><div class="probnum">02</div><p><b>The menu is word-of-mouth.</b> 41/50 check what’s being served before deciding to skip, but 43/50 learn the menu from friends and only 6/50 from a WhatsApp group. There is no structured menu feed for an app to act on.</p></div>
          <div class="prob"><div class="probnum">03</div><p><b>The alternative is last-minute, local and cheap.</b> Canteen or campus shop (31/50) and snacks in the room (23/50) are the default replacements; delivery apps are the source for just 16/50 skips. “Too expensive” (23/50) and “slow delivery” (19/50) are the top objections to an alert.</p></div>
        </div>
      </div>

      <div class="rcol">
        <div class="stats2">
          <div class="stat"><div class="num">72%</div><div class="lbl">dislike 4+ mess meals a week</div><div class="src">Q3 · 36/50</div></div>
          <div class="stat"><div class="num">66%</div><div class="lbl">decide to skip &lt;30 min before mealtime</div><div class="src">Q8 · 33/50</div></div>
          <div class="stat"><div class="num">86%</div><div class="lbl">learn the menu from friends</div><div class="src">Q7 · 43/50</div></div>
          <div class="stat"><div class="num">4.2</div><div class="lbl">mess meals skipped per week, average</div><div class="src">Q4 · self-reported</div></div>
        </div>
        <div class="darkcard">
          <div class="quoteby">The bet</div>
          <div class="quote">“The mess fee is a <b>sunk cost</b>. Skipping is not a decision to save money — it is a decision to stop a bad dinner from happening. Mess Mode sells the <b>smallest possible upgrade</b> at the most obvious moment.”</div>
        </div>
        <div class="card why">
          <div class="ctitle">Why Swiggy, why now</div>
          <p>Swiggy already owns the rails — restaurant search, live ETAs, cart and checkout through MCP, and campus reach through Student Rewards. What it lacks are the two inputs only the hostel can give: <b>tonight’s mess menu</b> and <b>each student’s dish dislikes</b>. Mess Mode collects both in under a minute a week.</p>
        </div>
      </div>
    </div>
    <div class="pipeline">
      <div class="pl-label"><b>How it works</b>in one line</div>
      <div class="pipe">
        <div class="pnode"><div class="pn">Snap the menu</div><div class="pd">1 photo a week · 30 sec</div></div>
        <span class="parr">→</span>
        <div class="pnode"><div class="pn">Match dislikes</div><div class="pd">6-tap skip profile</div></div>
        <span class="parr">→</span>
        <div class="pnode o"><div class="pn">6 PM nudge</div><div class="pd">only on a match</div></div>
        <span class="parr">→</span>
        <div class="pnode"><div class="pn">3 options ≤ ₹120</div><div class="pd">ETA before mess closes</div></div>
        <span class="parr">→</span>
        <div class="pnode d"><div class="pn">One-tap order</div><div class="pd">cart via Swiggy MCP</div></div>
      </div>
    </div>
  </div>
  {pfoot(2)}
</div></section>'''


# ----------------------------------------------------------------------------
# PAGE 3 — CAMPUS INSIGHT
# ----------------------------------------------------------------------------
def page_insight():
    head = sechead("02", "Campus insight",
                   "What 50 hostel students told us.",
                   "About the skip moment — primary survey at CMRCET, 13 December 2026 · n = 50 · 48/50 live in hostels and eat mess food. Charts show counts out of 50; multi-select questions can sum above 50.")

    q4 = vbar([("0", 1, SAND), ("1", 2, SAND), ("2–3", 18, FOREST), ("4–6", 21, ORANGE), ("7+", 8, ORANGE)],
              width=218, height=128, bottom=22, top=22, bar_max=40, vsize=12, lsize=11)
    q8 = hbar([("Under 30 min", 33, ORANGE), ("30–60 min", 9, "#9A8D7F"), ("1–2 hours", 4, "#9A8D7F"), ("Earlier / day before", 4, "#9A8D7F")],
              width=356, label_w=120, row_h=26, bar_h=12, value_w=26, lsize=11, vsize=11.5)
    q5 = hbar([("Canteen / campus shop", 31, INK), ("Snacks in my room", 23, INK), ("Delivery app", 16, ORANGE), ("Restaurant / stall", 15, "#6E6258"), ("Didn’t skip", 1, SAND)],
              width=292, label_w=132, row_h=21.5, bar_h=10.5, value_w=26, lsize=10.8, vsize=11.3)
    q9 = hbar([("Bitter gourd &amp; ridge gourd", 33, ORANGE), ("Gourd &amp; pumpkin curries", 31, ORANGE), ("Same dish twice a week", 29, ORANGE), ("Mixed veg", 26, ORANGE), ("Plain dal or sambar", 19, "#7A8F84"), ("Egg curry", 10, "#7A8F84")],
              width=408, label_w=186, row_h=23.5, bar_h=12, value_w=28, lsize=11.2, vsize=12.3)
    q7 = hbar([("Friends tell me", 43, ORANGE), ("WhatsApp group", 6, INK), ("I don’t check", 5, "#9A8D7F")],
              width=286, label_w=112, row_h=22, bar_h=10.5, value_w=26, lsize=10.8, vsize=11.3)

    return f'''<section class="page"><div class="pw">
  {phead("02 &nbsp;·&nbsp; Campus insight")}
  <div class="pbody">
    {head}
    <div class="insrow a">
      <div class="card insightcard">
        <div class="ctitle">Skips in the last 7 days</div><div class="csub">Q4 · count of students</div>
        <div class="chart">{q4}</div>
        <div class="ccap"><b>58% skipped 4+ mess meals in one week</b> (29/50); only one student skipped none. Skipping is a weekly habit, not an occasional treat.</div>
      </div>
      <div class="card insightcard">
        <div class="ctitle">When the skip decision happens</div><div class="csub">Q8 · time before mealtime</div>
        <div class="chart">{q8}</div>
        <div class="ccap"><b>Two-thirds decide inside 30 minutes of eating</b> — too late to arrange alternatives calmly, and exactly why an earlier nudge with a pre-built cart can win the moment.</div>
      </div>
    </div>
    <div class="insrow b">
      <div class="card insightcard">
        <div class="ctitle">Where the replacement food comes from</div><div class="csub">Q5 · multi-select · count of students</div>
        <div class="chart">{q5}</div>
        <div class="ccap"><b>Canteen (62%) and room snacks (46%) are the real competitors.</b> A delivery app is the source for only 32% of skips today — Mess Mode has to beat “quick and nearby”, not just other apps, with price and ETA.</div>
      </div>
      <div class="card insightcard">
        <div class="ctitle">How students learn the menu today</div><div class="csub">Q7 · multi-select · count of students</div>
        <div class="chart">{q7}</div>
        <div class="bigcheck">
          <div class="bcnum">82%</div>
          <div class="bctxt"><b>check the menu before deciding to skip</b> (Always/Often · 41/50). The check ritual already exists — the channel is just word-of-mouth.</div>
        </div>
      </div>
    </div>
    <div class="insrow c">
      <div class="card">
        <div class="widechart">
          <div>
            <div class="ctitle">The dishes that trigger a skip</div><div class="csub">Q9 · multi-select · count of students</div>
            <div class="chart" style="margin-top:8px">{q9}</div>
          </div>
          <div class="notes">
            <h4>Why it matters</h4>
            <ul>
              <li><b>A small, mappable dislike set.</b> Six recurring dishes or patterns explain most skip intent — small enough for a tap-to-pick profile, not a long taste quiz.</li>
              <li><b>Repetition is itself a trigger.</b> 29/50 skip when the same dish repeats twice in a week — a pattern only a structured weekly menu can catch.</li>
              <li><b>Orange bars are the top four triggers.</b> A weekly OCR’d menu plus a student’s skip list is enough to flag which nights matter.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
    <div class="sowhat">
      <div class="label"><span>So what</span>3 REASONS<br>IT CAN WORK</div>
      <div class="sw"><div class="swh">Targetable</div><p>A handful of recurring dishes drives skips. One photo a week plus a six-tap profile is enough to predict who will want out tonight.</p></div>
      <div class="sw"><div class="swh">Ownable</div><p>Students already check the menu before deciding. Today that check is a friend’s reply — an open channel with no app in it.</p></div>
      <div class="sw"><div class="swh">Winnable</div><p>The skip is decided minutes before service. A 6 PM nudge lands before the decision hardens, with a cart that is one tap from checkout.</p></div>
    </div>
  </div>
  {pfoot(3)}
</div></section>'''


# ----------------------------------------------------------------------------
# PAGE 4 — SOLUTION
# ----------------------------------------------------------------------------
def page_solution():
    head = sechead("03", "The solution",
                   "One nudge at 6 PM. Three ways to skip smarter.",
                   "Mess Mode sits between the hostel mess menu and Swiggy’s ordering rails. Ninety minutes before service it answers tonight’s only question: <b>is it worth skipping mess, and what should I order instead?</b>")

    flow = [
        ("1", "Snap the week", "A rep photographs the weekly mess menu. OCR and dish matching make a structured 7-day menu in about 30 seconds."),
        ("2", "Learn dislikes", "Each student taps dishes they would skip. Starts from the survey’s top triggers; sharpens with every “did you skip?”."),
        ("3", "Nudge on a match", "90 minutes before service, if tonight’s menu has a disliked dish, one notification fires. No match, no ping."),
        ("4", "Offer three ≤ ₹120", "Cheapest, fastest and best value — each ranked by whether it arrives before mess closes."),
        ("5", "One tap to order", "The tap builds the cart through Swiggy MCP; one-tap feedback (“skipped / ate mess”) trains the next nudge."),
    ]
    kickers = ["SNAP", "LEARN", "NUDGE", "CHOOSE", "TAP"]
    flow_html = "".join(
        f'<div class="fstep"><div class="fn"><i>{n}</i>{k}</div><h4>{title}</h4><p>{body}</p></div>'
        for (n, title, body), k in zip(flow, kickers)
    )

    return f'''<section class="page"><div class="pw">
  {phead("03 &nbsp;·&nbsp; The solution")}
  <div class="pbody">
    {head}
    <div class="flow">{flow_html}</div>
    <div class="solmid">
      <div class="phone-wrap">{phone()}</div>
      <div>
        <div class="blocklabel">Anatomy of the nudge</div>
        <div class="anatomy"><div class="k">Who</div><div class="v">Only students whose dish-dislike profile matches tonight’s menu. <b>No match, no message.</b></div></div>
        <div class="anatomy"><div class="k">When</div><div class="v"><b>6:00 PM — 90 minutes before dinner service</b>, early enough to order and arrive before mess closes at 7:30.</div></div>
        <div class="anatomy"><div class="k">What</div><div class="v">Exactly <b>three meals under ₹120</b> — cheapest (₹99), fastest (16 min), best value (₹109) — each with an ETA against mess closing.</div></div>
        <div class="anatomy"><div class="k">How</div><div class="v"><b>One tap builds the cart</b> through Swiggy MCP — restaurant search, item match, cart and checkout — address and payment pre-filled.</div></div>
        <div class="anatomy"><div class="k">Loop</div><div class="v">A one-tap <b>“Did you skip?”</b> trains the dish profile and gives Swiggy clean incrementality data.</div></div>
        <div class="principles">
          <span class="pr"><b>Conditional</b> — not daily (66% want alerts only on disliked-dish days)</span>
          <span class="pr"><b>Price cap</b> as a feature (52% spend ≤ ₹120)</span>
          <span class="pr"><b>One nudge</b> + one reminder max</span>
          <span class="pr"><b>Rep-powered</b> 30-second menu upload</span>
          <span class="pr"><b>Privacy by design</b> — opt-in, editable, deletable</span>
        </div>
      </div>
    </div>
    <div class="cmpwrap">
      <div class="blocklabel" style="margin-bottom:8px">What makes it different</div>
      <table class="cmp">
        <tr><th></th><th>Swiggy today</th><th>Mess &amp; menu apps</th><th class="hl">Mess Mode</th></tr>
        <tr><td>Knows tonight’s mess menu</td><td class="no">No</td><td>Yes — display only</td><td class="hl">Yes — OCR’d weekly &amp; rep-verified</td></tr>
        <tr><td>Knows dish-level dislikes</td><td class="no">No</td><td class="no">No</td><td class="hl">Yes — declared + learned from skips</td></tr>
        <tr><td>Acts before the skip</td><td class="no">No</td><td class="no">No</td><td class="hl">Yes — 90 min before, only on a match</td></tr>
        <tr><td>Closes the loop with an order</td><td>Yes, if the student already knows what they want</td><td class="no">No</td><td class="hl">Yes — 3 options ≤ ₹120 + one-tap cart</td></tr>
      </table>
      <div class="cmpnote">Differentiation check (desk review): no existing Swiggy feature or previously published finalist concept we reviewed combines mess-menu ingestion, dish-level dislike matching and pre-service nudging. Mess apps show menus but don’t order; Swiggy orders but doesn’t know tonight’s mess or your skip list.</div>
    </div>
  </div>
  {pfoot(4)}
</div></section>'''


# ----------------------------------------------------------------------------
# PAGE 5 — VALIDATION
# ----------------------------------------------------------------------------
def page_validation():
    head = sechead("04", "Validation",
                   "Promising intent, clear objections.",
                   "We tested the exact 6 PM alert copy with all 50 respondents (Q11–Q15). The reaction separates cleanly into <b>high-intent, price-sensitive and not-for-me</b> — and the price ceiling does real work.")

    q11 = vbar([("1", 10, SAND), ("2", 2, SAND), ("3", 10, "#E7C378"), ("4", 10, ORANGE2), ("5", 18, ORANGE)],
               width=286, height=138, bottom=22, top=24, bar_max=40, vsize=12.5, lsize=11.5)
    q13 = hbar([("Too expensive", 23, ORANGE), ("Slow delivery", 19, ORANGE), ("Privacy of taste data", 10, "#6E6258"), ("Alerts are annoying", 7, "#6E6258"), ("I don’t skip mess", 5, "#9A8D7F"), ("Other", 5, "#9A8D7F")],
               width=286, label_w=128, row_h=23, bar_h=10, value_w=26, lsize=10.6, vsize=11.3)
    q10 = vbar([("Under\n₹80", 5, FOREST), ("₹80–120", 21, ORANGE), ("₹121–180", 12, "#9A8D7F"), ("Over\n₹180", 12, "#9A8D7F")],
               width=286, height=138, bottom=36, top=24, bar_max=44, vsize=12.5, lsize=10.6, lh=11.3)
    q3x11 = dotplot([("0–1  ·  n=2", 2.00, SAND), ("2–3  ·  n=12", 3.25, "#E7C378"), ("4–6  ·  n=17", 3.88, ORANGE), ("7+  ·  n=19", 3.42, FOREST)],
                    width=296, label_w=82, row_h=27, vmin=1, vmax=5, lsize=10.2, vsize=11.5)

    return f'''<section class="page"><div class="pw">
  {phead("04 &nbsp;·&nbsp; Validation")}
  <div class="pbody">
    {head}
    <div class="vstats">
      <div class="vstat"><div class="n">3.48<small>/5</small></div><div class="t"><b>mean tap likelihood</b> · median 4 · n = 50</div><div class="sb">{stackbar([(0.24, "#C9B8A6"), (0.20, "#E7C378"), (0.56, ORANGE)])}</div></div>
      <div class="vstat"><div class="n">56%</div><div class="t"><b>rated 4–5 “likely to tap”</b> (28/50); 20% are neutral at 3</div><div class="sb">{stackbar([(0.56, ORANGE), (0.20, "#E7C378"), (0.24, "#C9B8A6")])}</div></div>
      <div class="vstat"><div class="n">66%</div><div class="t"><b>want alerts only on disliked-dish days</b> (33/50)</div><div class="sb">{stackbar([(0.66, ORANGE), (0.20, FOREST), (0.14, "#C9B8A6")])}</div></div>
      <div class="vstat"><div class="n">76%</div><div class="t"><b>would or might photograph the menu</b> in 30 sec (38/50)</div><div class="sb">{stackbar([(0.34, ORANGE), (0.42, ORANGE2), (0.24, "#C9B8A6")])}</div></div>
    </div>
    <div class="vgrid">
      <div class="card vcard">
        <div style="display:flex;justify-content:space-between;align-items:flex-start"><div><div class="ctitle">How likely would you be to tap it?</div><div class="csub">Q11 · 1 = very unlikely · 5 = very likely · count of students</div></div></div>
        <div class="chart">{q11}</div>
        <div class="ccap"><b>56% sit at 4–5 and 20% at 3.</b> One in five is a hard no (rated 1) — and their reasons are price and speed, not the idea itself.</div>
      </div>
      <div class="card vcard">
        <div class="ctitle">What would stop you from using it?</div><div class="csub">Q13 · multi-select · count of students</div>
        <div class="chart">{q13}</div>
        <div class="ccap"><b>Price (46%) and delivery speed (38%) dominate.</b> Only 14% worry about annoying alerts and 20% about taste-data privacy — both addressable by design.</div>
      </div>
    </div>
    <div class="vgrid">
      <div class="card vcard">
        <div class="ctitle">Typical spend on a replacement meal</div><div class="csub">Q10 · count of students</div>
        <div class="chart">{q10}</div>
        <div class="ccap"><b>52% spend ₹120 or less; 48% spend more.</b> The under-₹120 promise speaks directly to half the campus — and still leaves room to trade the other half up.</div>
      </div>
      <div class="card vcard">
        <div class="ctitle">Does disliking more mess food make the alert more appealing?</div><div class="csub">Q3 dislike group × Q11 mean score (1–5)</div>
        <div class="chart">{q3x11}</div>
        <div class="ccap"><b>Interest peaks at 4–6 disliked meals a week (3.88)</b> and dips for the heaviest skippers (3.42) — they already have routines. The target is the student who dislikes enough to skip, not the one who has given up on mess entirely.</div>
      </div>
    </div>
    <div class="vgrid2" style="margin-bottom:0">
      <div class="card vcard">
        <div class="ctitle">Rejection is about price and speed — not the idea.</div>
        <div class="evidence">
          <div class="evrow"><span class="dot"></span><span>Of the <b>10 students who rated 1/5</b>: <b>7</b> cited “too expensive”, <b>5</b> “slow delivery”, <b>3</b> privacy. Just <b>1</b> said alerts are annoying and <b>1</b> said they don’t skip mess.</span></div>
          <div class="evrow"><span class="dot"></span><span>Among the <b>28 high-intent students (rated 4–5)</b>: <b>64%</b> already spend over ₹120 on a replacement meal, <b>20/28</b> would or might help photograph the menu, and <b>25/28</b> want alerts at least conditionally.</span></div>
          <div class="evrow"><span class="dot"></span><span>Students already using delivery apps to replace meals (16/50) are warmer: <b>mean 3.81</b> vs <b>3.32</b> among the rest. Familiarity with ordering helps — the 30-second onboarding has to carry the rest.</span></div>
        </div>
      </div>
      <div class="caveat">
        <div class="cl">What the sample is — and isn’t</div>
        <p><b>n = 50, one campus, one morning (13 Dec 2026).</b> 48/50 use the mess, but 44/50 are female and 18/50 are in third year — a convenience sample skewed toward one friend-group/floor. Read it as <b>directional texture, not campus-wide prevalence</b>.</p>
        <p><b>Next validation:</b> 200+ responses across hostels and colleges with balanced gender and year; 10–15 interviews with heavy skippers (7+); then a four-week pilot with a randomised holdout to measure real orders and incrementality.</p>
      </div>
    </div>
  </div>
  {pfoot(5)}
</div></section>'''


# ----------------------------------------------------------------------------
# PAGE 6 — BUSINESS IMPACT
# ----------------------------------------------------------------------------
def page_impact():
    head = sechead("05", "Business impact",
                   "A context play, not a discount play.",
                   "Mess Mode monetises a moment Swiggy does not currently see: the hostel student deciding, minutes before dinner, that tonight’s mess is not worth it — and turning that decision into a curated, price-capped order.")

    return f'''<section class="page"><div class="pw">
  {phead("05 &nbsp;·&nbsp; Business impact")}
  <div class="pbody">
    {head}
    <div class="impact">
      <div class="icard">
        <div class="who"><span class="ic ic-o">01</span>For students</div>
        <p>A bad dinner becomes a <b>small, predictable upgrade</b>: three curated options under ₹120, one tap, arriving before mess closes. <b>No spam</b> — alerts fire only on nights the mess serves a dish they already skip.</p>
        <div class="mini">Price is the #1 objection (46%) and time is #2 (38%) — the product is shaped around both.</div>
      </div>
      <div class="icard darkic">
        <div class="who"><span class="ic ic-o">02</span>For Swiggy</div>
        <p><b>New dinner orders at the highest-intent moment</b> — with less discount per order because the nudge does the persuading. Adds two data assets Swiggy cannot buy off the shelf: <b>structured campus menus</b> and <b>dish-level taste profiles</b>.</p>
        <div class="mini">72% of respondents have no Student-ID verification on any delivery app — an onboarding funnel for Student Rewards.</div>
      </div>
      <div class="icard">
        <div class="who"><span class="ic ic-g">03</span>For hostels &amp; reps</div>
        <p>A <b>30-second weekly upload</b> gives mess committees visibility into what students actually skip, plus a feedback loop they never had. Campus reps earn coupons, DineCash or points for verified menus.</p>
        <div class="mini">76% would or might photograph the menu themselves — the supply side is willing, it just needs a nudge.</div>
      </div>
    </div>

    <div class="assets">
      <div class="asset"><div class="an">Data asset 01</div><div class="at">Campus menu graph</div><div class="ad">What every partnered hostel is serving, for every meal, every day — OCR’d, normalised, rep-verified.</div></div>
      <div class="asset"><div class="an">Data asset 02</div><div class="at">Dish-level taste profiles</div><div class="ad">Which dishes each student skips, learns to skip, or orders instead — explicit and behavioural.</div></div>
      <div class="asset"><div class="an">Data asset 03</div><div class="at">Skip-moment demand signal</div><div class="ad">A nightly, dated intent signal from a campus — useful for kitchen prep, offers and campus supply planning.</div></div>
      <div class="asset"><div class="an">Data asset 04</div><div class="at">Campus rep network</div><div class="ad">A low-cost ground game for menus, onboarding and trust — reusable for Dineout, events and Student Rewards.</div></div>
    </div>

    <div class="mathcard">
      <div class="mhead"><div class="ctitle">Illustrative pilot math — one hostel</div><span>Assumptions, not forecasts · replaced by pilot data</span></div>
      <div class="eq">
        <div class="e"><div class="en">400</div><div class="et">students in one hostel on the mess plan</div></div>
        <div class="op">×</div>
        <div class="e"><div class="en">30<em>%</em></div><div class="et">activate in first month (≈ 120 students)</div></div>
        <div class="op">×</div>
        <div class="e"><div class="en">1.3</div><div class="et">orders per active student per month</div></div>
        <div class="op">×</div>
        <div class="e"><div class="en">₹130</div><div class="et">average order value</div></div>
        <div class="op">=</div>
        <div class="e res"><div class="en">₹20k<em>/mo</em></div><div class="et">≈ 156 orders · GOV per hostel at pilot scale</div></div>
      </div>
      <div class="mathnote"><b>How to read it:</b> One hostel is a learning cell, not a profit centre. The model is asset-light because menus come from reps and demand is triggered only on match nights. At ~50 matched skips a week, one rep upload is the input to every nudge that follows. <b>Actual conversion, repeat rate and contribution margin will come from the pilot, not this page.</b></div>
    </div>

    <div class="blocklabel" style="margin-bottom:8px">The scale ladder</div>
    <div class="ladder">
      <div class="lad"><div class="ln">01 · PROVE</div><div class="lt">One hostel, CMRCET</div><div class="ld">4-week pilot with 20–30 students and a randomised holdout. Prove menu ingestion, alert→order conversion and incrementality.</div></div>
      <div class="lad"><div class="ln">02 · REPEAT</div><div class="lt">Five hostels, one campus</div><div class="ld">Playbook: rep onboarding kit, 30-second upload SOP, dish dictionary, auto-validation with manual fallback.</div></div>
      <div class="lad"><div class="ln">03 · EXPAND</div><div class="lt">Three Hyderabad campuses</div><div class="ld">Campus reps recruited through Student Rewards; test whether a new campus can go live in under a week.</div></div>
      <div class="lad"><div class="ln">04 · SCALE</div><div class="lt">600+ colleges</div><div class="ld">Plug into Swiggy’s student footprint and Student Rewards: every hostel with a mess and a nearby restaurant is a cell.</div></div>
    </div>

    <div class="metrics">
      <div class="mh"><b>What we will measure</b><span>pilot scorecard, reviewed weekly</span></div>
      <div class="mchips">
        <span class="mchip"><i>01</i>Alert → tap rate</span>
        <span class="mchip"><i>02</i>Alert → order conversion</span>
        <span class="mchip"><i>03</i>Incremental orders vs holdout</span>
        <span class="mchip"><i>04</i>30-day repeat order rate</span>
        <span class="mchip"><i>05</i>Discount / incentive per order</span>
        <span class="mchip"><i>06</i>Menu upload compliance</span>
        <span class="mchip"><i>07</i>On-time delivery vs mess close</span>
        <span class="mchip"><i>08</i>Student-ID verification rate</span>
      </div>
    </div>
  </div>
  {pfoot(6)}
</div></section>'''


# ----------------------------------------------------------------------------
# PAGE 7 — EXECUTION, RISKS & SOURCES
# ----------------------------------------------------------------------------
def page_execution():
    head = sechead("06", "Execution, risks &amp; sources",
                   "Five days to build. Thirty to prove it.",
                   "Two builders, a free stack, one hostel. <b>Phase 1 is the backend</b> (menu data, matching, nudges, Swiggy MCP); <b>Phase 2 is the frontend</b> (the student journey, rep upload and admin view) — then the pilot starts the day the prototype is demo-ready.")

    steps = [
        ("Day 1", "Backend foundation", "Schema, OCR + dish-normalisation dictionary, dislike-profile API, menu upload/review/publish, seeded week and 50 test profiles.", "Builder A"),
        ("Day 2", "Backend intelligence", "Matching engine, 6 PM nudge job, Swiggy MCP search/menu/cart wrappers, mock provider fallback, ranking and order intents.", "Builder A"),
        ("Day 3", "Frontend journey", "Onboarding, the nudge card, three options under ₹120, meal sheet, cart confirm, “did you skip?” feedback, rep upload screen.", "Builder B"),
        ("Day 4–5", "Integrate, demo, submit", "Link one real Swiggy account, seed the demo, fix OCR/ETA edge cases, polish motion, record the walkthrough, submit by 22 Dec.", "Both"),
    ]
    tl_html = "".join(
        f'<div class="tl"><div class="td">{d}</div><h4>{t}</h4><p>{b}</p><span class="who">{w}</span></div>'
        for d, t, b, w in steps
    )

    risks = [
        ("Menu ingestion friction",
         "24% say no to photographing; 86% currently rely on friends; “maybe” is the largest bucket (42%).",
         "Rep uploads once a week; OCR + dish dictionary + manual edit fallback; team seeds week one; rep incentives (coupons / DineCash); upload reminder 48h before the week starts.",
         "Upload compliance ≥ 90% · OCR accuracy ≥ 95%"),
        ("Incrementality &amp; sunk cost",
         "Mess fee is paid either way; delivery apps are the replacement source for only 32% of skips.",
         "Randomised 15% holdout within opted-in students; count only verified orders; alert only on high-propensity match nights; compare against canteen/snack baseline.",
         "Incremental orders vs holdout · not clicks"),
        ("Price objection",
         "46% cite “too expensive”; 52% spend ≤ ₹120 on a replacement meal.",
         "Default ≤ ₹120 filter; landed price (fees + delivery) shown up front; three explicit trade-offs: cheapest, fastest, best value; no surge pricing in the nudge.",
         "Alert → order conversion by price band"),
        ("Delivery speed",
         "38% cite “slow delivery”; mess closes soon after the decision window (66% decide &lt;30 min before).",
         "ETA-first ranking; only show items that arrive before mess closes; nearby partner restaurants; test 90-min vs 45-min nudge timing in the pilot.",
         "On-time arrival before mess close ≥ 90%"),
        ("Alert fatigue &amp; privacy",
         "14% worry alerts are annoying; 20% cite privacy about taste data.",
         "No match, no message; one nudge + one reminder max; one-tap mute; plain-language data note; taste profile editable and deletable; never sold.",
         "Opt-out rate &lt; 5% · notification CTR"),
        ("Skewed sample",
         "n = 50, 88% female, 36% third-year, one campus; 3.48/5 stated intent is not behaviour.",
         "Treat the survey as directional; run cross-hostel and cross-college validation; the pilot measures real orders and repeat behaviour, not survey answers.",
         "200+ balanced responses before scaling"),
    ]
    risk_rows = "".join(
        f'<tr><td class="rk"><b>{r}</b></td><td class="ev">{e}</td><td class="mt">{m}</td><td class="sg"><em>{s}</em></td></tr>'
        for r, e, m, s in risks
    )

    return f'''<section class="page"><div class="pw">
  {phead("06 &nbsp;·&nbsp; Execution, risks &amp; sources")}
  <div class="pbody">
    {head}
    <div class="timeline">{tl_html}</div>
    <div class="pilotrow">
      <div class="pilot">
        <div class="ctitle">The 30 days after the demo — one hostel, one clean experiment</div>
        <div class="wks">
          <div class="wk"><div class="wn">Week 1 · Onboard</div><div class="wt"><b>20–30 students</b> across years; seed the weekly menu; baseline their skip habits and spend.</div></div>
          <div class="wk"><div class="wn">Week 2–3 · Live</div><div class="wt">Nightly nudges on match days; <b>15% holdout</b> gets no nudge; track taps, orders, ETAs and opt-outs.</div></div>
          <div class="wk"><div class="wn">Week 4 · Read out</div><div class="wt">Compare <b>orders vs holdout</b>, repeat rate and upload compliance; fix the biggest drop-off; write the scale-or-stop memo.</div></div>
        </div>
        <div class="stacknote"><b>Free stack</b> (locked for the build): Vite + React 19 + Tailwind on Vercel · FastAPI on Render · Supabase Postgres/Auth/Storage · Gemini OCR + RapidOCR fallback · Swiggy MCP for search, cart and order · GitHub Actions CI. Tools: VS Code + OpenCode. Repo: github.com/omsudhamsh/messmode-swiggy.</div>
      </div>
      <div class="split">
        <div class="ctitle">Two builders, clear ownership</div>
        <div class="srow"><span class="sicon">A</span><div class="stxt"><b>Builder A — backend &amp; data.</b> Menu schema, OCR pipeline, dish matching, dislike-profile API, nudge scheduler, Swiggy MCP integration, event logging and holdout randomisation.</div></div>
        <div class="srow"><span class="sicon">B</span><div class="stxt"><b>Builder B — frontend &amp; pilot ops.</b> Student and rep flows, visual design, onboarding, demo video, survey follow-ups, rep onboarding kit and weekly pilot readout.</div></div>
        <div class="srow"><span class="sicon">+</span><div class="stxt"><b>Together.</b> Daily 15-minute sync, shared testing on real phones, and one decision per week: scale, tweak or stop.</div></div>
      </div>
    </div>

    <div class="blocklabel" style="margin-bottom:6px">Risks &amp; how we retire them</div>
    <table class="risktable">
      <tr><th>Risk</th><th>What the evidence says</th><th>How Mess Mode retires it</th><th>Pilot signal</th></tr>
      {risk_rows}
    </table>

    <div class="sources"><b>Sources &amp; notes.</b> Primary survey: “Hostel food habits — 2-minute survey”, 50 responses collected 13 Dec 2026 at CMRCET (raw CSV + dashboard); all counts in this report were recomputed directly from the CSV. Competition brief: foodforthoughtchallenge.in (Swiggy Food for Thought 2.0, 2026–27). Percentages are rounded; multi-select questions can sum above 100%. Pilot math on page 6 is illustrative and clearly labelled as assumptions. No external market-size figures are claimed.</div>

    <div class="closing">
      <div class="cl1">Skip the mess, <em>not the meal.</em></div>
      <div class="cl2">Mess Mode · Food for Thought 2.0 · CMRCET, Hyderabad</div>
    </div>
  </div>
  {pfoot(7)}
</div></section>'''


# ----------------------------------------------------------------------------
# Assemble
# ----------------------------------------------------------------------------
def build():
    html = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mess Mode — Business Case &amp; Concept Abstract | Swiggy Food for Thought 2.0</title>
<style>{CSS}</style>
</head>
<body>
{page_cover()}
{page_abstract()}
{page_insight()}
{page_solution()}
{page_validation()}
{page_impact()}
{page_execution()}
</body>
</html>'''
    OUT_HTML.write_text(html, encoding="utf-8")
    print("wrote", OUT_HTML)


if __name__ == "__main__":
    build()
