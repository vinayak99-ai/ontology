"""Output tools: charts and draft reports built only from saved results."""
import html
import re
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
import pandas as pd  # noqa: E402

from .store import ToolError, plain  # noqa: E402

COLORS = ["#1F6B35", "#7A9A01", "#2C7FB8", "#B85042", "#6D2E46", "#8C8C8C"]
MAX_BARS = 12


def _short(v, _pos=None):
    for size, tag in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= size:
            return f"{v / size:.1f}{tag}"
    return f"{v:g}"


def make_chart(ws, result_id: str, x: str, y: str, series: str | None = None, kind: str = "line", title: str = "", rebase: bool = False) -> dict:
    """Draws a chart from a saved result. kind is line or bar. rebase=True starts every line at 100 so different scales compare."""
    r = ws.result(result_id)
    df = r["frame"]
    for col in [x, y] + ([series] if series else []):
        if col not in df:
            raise ToolError(f"Column {col!r} not in {result_id}. Columns: {', '.join(df.columns)}")
    fig, ax = plt.subplots(figsize=(8, 4), dpi=130)
    notes = ""
    if kind == "bar":
        bars = df.dropna(subset=[y]).sort_values(y, ascending=False)
        if len(bars) > MAX_BARS:
            notes = f" Top {MAX_BARS} of {len(bars)} shown."
            bars = bars.head(MAX_BARS)
        bars = bars.iloc[::-1]
        ax.barh(bars[x].astype(str), bars[y], color=COLORS[0])
        ax.xaxis.set_major_formatter(FuncFormatter(_short))
        ax.grid(axis="x", color="#e5e5e5")
    else:
        groups = df.groupby(series) if series else [(y, df)]
        for i, (name, g) in enumerate(groups):
            g = g.dropna(subset=[y])
            vals = g[y] / g[y].iloc[0] * 100 if rebase and len(g) else g[y]
            ax.plot(g[x], vals, color=COLORS[i % len(COLORS)], linewidth=1.8, label=str(name))
        if pd.api.types.is_datetime64_any_dtype(df[x]):
            loc = mdates.AutoDateLocator(maxticks=7)
            ax.xaxis.set_major_locator(loc)
            ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
        ax.yaxis.set_major_formatter(FuncFormatter(_short))
        ax.grid(axis="y", color="#e5e5e5")
    ax.set_title(title or f"{y} ({'start = 100' if rebase else r['definition'][:40]})", loc="left", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    if series or rebase:
        ax.legend(frameon=False, fontsize=8)
    fig.text(0.01, 0.01, f"Source: {r['source']}. As of {r['as_of']}. Result {result_id}.{notes}", fontsize=7, color="#666")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    cid = f"c{len(ws.charts) + 1:02d}"
    path = ws.output_dir / f"{cid}_{result_id}.png"
    fig.savefig(path)
    plt.close(fig)
    ws.charts[cid] = dict(path=path, result_id=result_id, title=ax.get_title(loc="left"))
    return {"chart_id": cid, "path": str(path), "result_id": result_id}


NUMBER = re.compile(r"-?\d[\d,]*\.?\d*")


def _known_numbers(ws, ids):
    """Every number in the cited results, in the ways a writer might show it."""
    out = set()
    for rid in ids:
        r = ws.results[rid]
        values = list(r["frame"].select_dtypes("number").to_numpy().ravel()) + [len(r["frame"])]
        if r.get("summary"):
            values += [v for v in r["summary"].values() if isinstance(v, (int, float))]
        for v in values:
            if pd.isna(v):
                continue
            v = float(v)
            for s in (v, v * 100, v / 1e6, v / 1e9, v * 1e4):
                for d in (0, 1, 2):
                    out.add(round(s, d))
                    out.add(round(abs(s), d))
    return out


def check_numbers(ws, text, ids):
    """Numbers in the text that do not appear in any cited result. Dates and footnote marks are skipped."""
    known = _known_numbers(ws, ids)
    clean = re.sub(r"\d{4}-\d{2}-\d{2}|\[\d+\]|\b(?:19|20)\d{2}\b|\b[A-Za-z_-]+\d[\w-]*|\d+-(?:day|week|month|year)|\b60/40\b", " ", text)
    bad = []
    for m in NUMBER.findall(clean):
        try:
            v = float(m.replace(",", ""))
        except ValueError:
            continue
        if not any(abs(v - k) <= max(0.051, abs(k) * 0.006) for k in known if abs(k - v) < 1e12):
            bad.append(m)
    return bad


def write_report(ws, title: str, sections: list[dict], audience: str = "research") -> dict:
    """Builds an HTML draft from sections [{heading, text, result_ids, chart_ids}]. Every number in text must come from a cited result. Footnotes list each result's definition, source and date."""
    cited, body, problems = [], [], []
    for s in sections:
        ids = s.get("result_ids", [])
        for rid in ids:
            ws.result(rid)
            if rid not in cited:
                cited.append(rid)
        bad = check_numbers(ws, s.get("text", ""), ids)
        if bad:
            problems.append(f"{s.get('heading', '')}: {', '.join(bad)}")
        marks = "".join(f"<sup>[{cited.index(r) + 1}]</sup>" for r in ids)
        paras = "".join(f"<p>{html.escape(p)}</p>" for p in s.get("text", "").split("\n\n") if p.strip())
        charts = ""
        for cid in s.get("chart_ids", []):
            if cid not in ws.charts:
                raise ToolError(f"Unknown chart_id {cid}")
            c = ws.charts[cid]
            charts += f'<figure><img src="{c["path"].name}" alt="{html.escape(c["title"])}"><figcaption>{html.escape(c["title"])}</figcaption></figure>'
        body.append(f"<section><h2>{html.escape(s.get('heading', ''))}{marks}</h2>{paras}{charts}</section>")
    if problems:
        raise ToolError("These numbers are not in the cited results. Use the exact values from tool results, or cite the result they come from: " + "; ".join(problems))
    notes = "".join(f"<li><b>[{i + 1}]</b> {html.escape(ws.results[r]['definition'])} Source: {html.escape(ws.results[r]['source'])}. "
                    f"As of {ws.results[r]['as_of']}. Result {r}.</li>" for i, r in enumerate(cited))
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>{html.escape(title)}</title><style>
body{{font-family:Arial,sans-serif;max-width:860px;margin:32px auto;color:#1d2a20;line-height:1.5;padding:0 16px}}
h1{{color:#0B4A23;margin-bottom:4px}} h2{{color:#1F6B35;font-size:19px;margin-top:28px}} sup{{color:#368727;font-size:11px}}
.banner{{background:#EAF5EC;border:1px solid #BFE0C4;padding:8px 12px;border-radius:6px;font-size:13px}}
img{{max-width:100%;border:1px solid #eee;border-radius:4px}} figcaption{{font-size:12px;color:#555}}
ol,ul{{font-size:12px;color:#444}}</style></head><body>
<h1>{html.escape(title)}</h1><div class="banner">Draft for review. Fictional demo data. Prepared for: {html.escape(audience)}. Generated {date.today()}.</div>
{''.join(body)}<h2>Sources and definitions</h2><ul>{notes}</ul></body></html>"""
    slug = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:50]
    path = ws.output_dir / f"{slug}.html"
    path.write_text(page)
    return {"path": str(path), "sections": len(sections), "results_cited": cited, "number_check": "passed"}
