"""Minimal inline-SVG charts for the results dashboard (no plotting dependency).

chart()          line / scatter / step series on one numeric axis pair
hbars()          one horizontal bar per category
stacked_hbars()  100% (or absolute) stacked horizontal bars
Hover: native <title> tooltips on markers, bars and lines.
"""
from __future__ import annotations

import html
import itertools
import math

import numpy as np

INK, INK2, GRID, AXIS = "#191919", "#666666", "#ececec", "#bdbdbd"
FONT = 'font-family="system-ui,-apple-system,Segoe UI,Helvetica,Arial,sans-serif"'

_CLIP_IDS = itertools.count(1)


def esc(s):
    return html.escape(str(s), quote=True)


def nice_ticks(lo, hi, n=5):
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        hi = lo + 1.0
    raw = (hi - lo) / max(n, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    start = math.floor(lo / step) * step
    ticks, t = [], start
    while True:
        ticks.append(round(t, 10))
        if t >= hi - step * 1e-9:
            return ticks
        t += step


def fmt_tick(v):
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 1000:
        return f"{v:,.0f}"
    if a >= 10 or float(v).is_integer():
        return f"{v:.0f}" if float(v).is_integer() else f"{v:.1f}"
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _legend(items, x0, y0, x_max=10_000):
    out, x = [], x0
    for name, color, kind in items:
        if x > x0 and x + 22 + 6.8 * len(str(name)) > x_max:
            x, y0 = x0, y0 + 15
        if kind == "scatter":
            out.append(f'<circle cx="{x + 5}" cy="{y0 - 4}" r="4" fill="{color}"/>')
        elif kind == "dash":
            out.append(f'<line x1="{x}" y1="{y0 - 4}" x2="{x + 14}" y2="{y0 - 4}" stroke="{color}" '
                       f'stroke-width="2" stroke-dasharray="4 3"/>')
        else:
            out.append(f'<rect x="{x}" y="{y0 - 9}" width="14" height="10" rx="2" fill="{color}"/>')
        out.append(f'<text x="{x + 18}" y="{y0}" font-size="11" fill="{INK2}" {FONT}>{esc(name)}</text>')
        x += 30 + 6.8 * len(str(name))
    return "".join(out)


def chart(series, *, w=440, h=250, xlabel="", ylabel="", xlim=None, ylim=None, xticks=None,
          diag=False, hlines=(), bands=(), legend=True, title=None):
    """series: dicts with name, x, y, color, kind ('line'|'scatter'|'step'), dash, tips (per point)."""
    ml, mr, mb = 52, 12, 38
    items = []
    if legend and len(series) > 1:
        for s in series:
            if s["name"] not in [n for n, _, _ in items] and not s.get("nolegend"):
                items.append((s["name"], s["color"], "scatter" if s.get("kind") == "scatter"
                              else ("dash" if s.get("dash") else "line")))
    rows, x = (1 if items else 0), ml
    for name, _, _ in items:
        if x > ml and x + 22 + 6.8 * len(str(name)) > w - mr:
            rows, x = rows + 1, ml
        x += 30 + 6.8 * len(str(name))
    mt = 10 + (18 if title else 0) + 15 * rows
    h += mt - 10
    pw, ph = w - ml - mr, h - mt - mb
    xs = np.concatenate([np.asarray(s["x"], float) for s in series]) if series else np.array([0, 1.0])
    ys = np.concatenate([np.asarray(s["y"], float) for s in series]) if series else np.array([0, 1.0])
    ok = np.isfinite(xs) & np.isfinite(ys)
    x0, x1 = xlim or (np.nanmin(xs[ok]), np.nanmax(xs[ok]))
    y0, y1 = ylim or (np.nanmin(ys[ok]), np.nanmax(ys[ok]))
    if diag:
        x0 = y0 = min(x0, y0)
        x1 = y1 = max(x1, y1)
    if not ylim:
        pad = 0.05 * (y1 - y0 or 1.0)
        yt = nice_ticks(y0 - pad, y1 + pad)
        y0, y1 = yt[0], yt[-1]
    else:
        yt = nice_ticks(y0, y1)
        yt = [t for t in yt if y0 - 1e-9 <= t <= y1 + 1e-9]
    if xticks is None:
        if not xlim:
            xt = nice_ticks(x0, x1)
            x0, x1 = xt[0], xt[-1]
        else:
            xt = [t for t in nice_ticks(x0, x1) if x0 - 1e-9 <= t <= x1 + 1e-9]
        xticks = [(t, fmt_tick(t)) for t in xt]
    if diag:
        x0, x1 = min(x0, y0), max(x1, y1)
        y0, y1 = x0, x1
        yt = [t for t, _ in xticks]

    def X(v):
        return ml + (v - x0) / (x1 - x0) * pw

    def Y(v):
        return mt + ph - (v - y0) / (y1 - y0) * ph

    o = [f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" role="img" '
         f'xmlns="http://www.w3.org/2000/svg">']
    if title:
        o.append(f'<text x="{ml}" y="14" font-size="12" font-weight="600" fill="{INK}" {FONT}>{esc(title)}</text>')
    for lo, hi, color, label in bands:
        a, b = max(lo, x0), min(hi, x1)
        if b > a:
            o.append(f'<rect x="{X(a):.1f}" y="{mt}" width="{X(b) - X(a):.1f}" height="{ph}" fill="{color}">'
                     f'<title>{esc(label)}</title></rect>')
    for t in yt:
        o.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="{GRID}"/>')
        o.append(f'<text x="{ml - 6}" y="{Y(t) + 4:.1f}" font-size="10.5" text-anchor="end" fill="{INK2}" '
                 f'{FONT}>{fmt_tick(t)}</text>')
    for t, lab in xticks:
        o.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{mt + ph}" y2="{mt + ph + 4}" stroke="{AXIS}"/>')
        o.append(f'<text x="{X(t):.1f}" y="{mt + ph + 16}" font-size="10.5" text-anchor="middle" '
                 f'fill="{INK2}" {FONT}>{esc(lab)}</text>')
    o.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{mt + ph}" y2="{mt + ph}" stroke="{AXIS}"/>')
    if diag:
        o.append(f'<line x1="{X(x0):.1f}" y1="{Y(x0):.1f}" x2="{X(x1):.1f}" y2="{Y(x1):.1f}" stroke="{AXIS}" '
                 f'stroke-dasharray="4 3"><title>1:1</title></line>')
    for v, label in hlines:
        o.append(f'<line x1="{ml}" x2="{ml + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{INK2}" '
                 f'stroke-dasharray="3 3"/>')
        o.append(f'<text x="{ml + pw - 2}" y="{Y(v) - 4:.1f}" font-size="10" text-anchor="end" fill="{INK2}" '
                 f'{FONT}>{esc(label)}</text>')
    cid = next(_CLIP_IDS)                       # deterministic id: rebuilds are byte-identical
    o.append(f'<clipPath id="c{cid}"><rect x="{ml}" y="{mt}" width="{pw}" height="{ph}"/></clipPath>'
             f'<g clip-path="url(#c{cid})">')
    for s in series:
        x, y = np.asarray(s["x"], float), np.asarray(s["y"], float)
        kind, color = s.get("kind", "line"), s["color"]
        if kind == "scatter":
            tips = s.get("tips")
            r = s.get("r", 3)
            for i, (a, b) in enumerate(zip(x, y)):
                if math.isfinite(a) and math.isfinite(b):
                    tip = f"<title>{esc(tips[i])}</title>" if tips is not None else ""
                    o.append(f'<circle cx="{X(a):.1f}" cy="{Y(b):.1f}" r="{r}" fill="{color}" '
                             f'fill-opacity="{s.get("alpha", 0.75)}" stroke="#fff" stroke-width="0.6">{tip}</circle>')
        else:
            pts, segs = [], []
            for a, b in zip(x, y):
                if math.isfinite(a) and math.isfinite(b):
                    pts.append((X(a), Y(b)))
                elif pts:
                    segs.append(pts)
                    pts = []
            if pts:
                segs.append(pts)
            dash = f' stroke-dasharray="{s["dash"]}"' if s.get("dash") else ""
            for seg in segs:
                d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in seg)
                o.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{s.get("width", 2)}" '
                         f'stroke-linejoin="round"{dash}><title>{esc(s["name"])}</title></path>')
            if s.get("markers"):
                for (a, b), xv, yv in zip([p for seg in segs for p in seg], x[np.isfinite(x) & np.isfinite(y)],
                                          y[np.isfinite(x) & np.isfinite(y)]):
                    o.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3.5" fill="{color}" stroke="#fff" '
                             f'stroke-width="1"><title>{esc(s["name"])}: {fmt_tick(xv)} → {yv:.3g}</title></circle>')
    o.append("</g>")
    o.append(f'<text x="{ml + pw / 2}" y="{h - 4}" font-size="11" text-anchor="middle" fill="{INK2}" '
             f'{FONT}>{esc(xlabel)}</text>')
    o.append(f'<text transform="translate(12,{mt + ph / 2}) rotate(-90)" font-size="11" text-anchor="middle" '
             f'fill="{INK2}" {FONT}>{esc(ylabel)}</text>')
    if items:
        o.append(_legend(items, ml, (18 if title else 0) + 16, w - mr))
    o.append("</svg>")
    return "".join(o)


def hbars(labels, values, *, color="#257de0", unit="", w=440, bar=18, gap=6, fmt="{:.3f}", label_w=150):
    vmax = max(values) or 1.0
    pw = w - label_w - 70
    h = len(labels) * (bar + gap) + 6
    o = [f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" xmlns="http://www.w3.org/2000/svg">']
    for i, (lab, v) in enumerate(zip(labels, values)):
        y = 3 + i * (bar + gap)
        bw = max(v / vmax * pw, 1)
        o.append(f'<text x="{label_w - 8}" y="{y + bar * 0.7:.1f}" font-size="11.5" text-anchor="end" fill="{INK}" '
                 f'{FONT}>{esc(lab)}</text>')
        o.append(f'<rect x="{label_w}" y="{y}" width="{bw:.1f}" height="{bar}" rx="3" fill="{color}">'
                 f'<title>{esc(lab)}: {fmt.format(v)} {esc(unit)}</title></rect>')
        o.append(f'<text x="{label_w + bw + 6:.1f}" y="{y + bar * 0.7:.1f}" font-size="11" fill="{INK2}" '
                 f'{FONT}>{fmt.format(v)} {esc(unit)}</text>')
    o.append("</svg>")
    return "".join(o)


def stacked_hbars(rows, keys, colors, *, w=440, bar=16, gap=5, label_w=120, total=None, legend=True):
    """rows: list of (label, {key: value}); bars scaled to `total` (or the row sum, i.e. 100%)."""
    top = 22 if legend else 4
    h = len(rows) * (bar + gap) + top + 4
    pw = w - label_w - 10
    o = [f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:{w}px" xmlns="http://www.w3.org/2000/svg">']
    if legend:
        o.append(_legend([(k, c, "bar") for k, c in zip(keys, colors)], label_w, 13, w))
    for i, (lab, vals) in enumerate(rows):
        y = top + i * (bar + gap)
        tot = total or sum(vals.values()) or 1.0
        o.append(f'<text x="{label_w - 8}" y="{y + bar * 0.75:.1f}" font-size="11" text-anchor="end" fill="{INK}" '
                 f'{FONT}>{esc(lab)}</text>')
        x = label_w
        for k, c in zip(keys, colors):
            v = vals.get(k, 0.0)
            if v <= 0:
                continue
            bw = v / tot * pw
            o.append(f'<rect x="{x:.1f}" y="{y}" width="{max(bw - 1.5, 0.5):.1f}" height="{bar}" rx="2" '
                     f'fill="{c}"><title>{esc(lab)} — {esc(k)}: {v / tot:.1%}</title></rect>')
            x += bw
    o.append("</svg>")
    return "".join(o)
