"""Loads the data, enforces coverage, and keeps every tool result so later tools reuse exact numbers."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

TABLES = ["taxonomy", "asset_daily", "asset_activity", "benchmarks", "benchmark_daily", "blockchains", "chain_daily", "protocols",
          "protocol_daily", "protocol_holdings", "tokenized_funds", "fund_daily", "fund_chains", "fund_settlement", "legal_entities", "security_incidents", "news", "depin_daily", "token_unlocks",
          "asset_profiles", "holder_concentration", "governance_proposals", "regulatory_events", "derivatives_daily", "etp_flows",
          "token_buybacks", "treasury_companies", "treasury_daily", "rwa_products", "rwa_daily", "rwa_perps_daily", "activity_adjusted", "tokenization_launches",
          "staking_daily", "slashing_events"]
PREVIEW_ROWS = 40


class ToolError(ValueError):
    """The request cannot be answered safely. The message says what to do instead."""


class CoverageError(ToolError):
    pass


def plain(value):
    """A JSON-safe value: dates as text, NaN as None, numpy as Python, floats rounded."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return str(pd.Timestamp(value).date())
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float):
        return None if not math.isfinite(value) else float(f"{value:.6g}")
    return value


class Workspace:
    def __init__(self, data_dir, output_dir=None):
        self.dir = Path(data_dir)
        missing = [t for t in TABLES if not (self.dir / f"{t}.parquet").exists()]
        if missing:
            raise FileNotFoundError(f"Missing tables in {self.dir}: {', '.join(missing)}")
        self.t = {}
        for name in TABLES:
            df = pd.read_parquet(self.dir / f"{name}.parquet")
            for col in ("date", "unlock_date", "start_date", "end_date", "launch_date", "last_audit_date"):
                if col in df:
                    df[col] = pd.to_datetime(df[col])
            self.t[name] = df
        self.taxonomy = self.t["taxonomy"]
        self.covered = set(self.taxonomy.asset_id)
        # Coverage applies everywhere: rows about other assets are dropped on load.
        for name in ["asset_daily", "asset_activity", "protocol_holdings", "depin_daily", "token_unlocks", "asset_profiles", "holder_concentration", "derivatives_daily", "etp_flows", "token_buybacks", "treasury_companies", "staking_daily", "slashing_events"]:
            self.t[name] = self.t[name][self.t[name].asset_id.isin(self.covered)]
        self.results, self.charts = {}, {}
        self.output_dir = Path(output_dir or self.dir / "outputs")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ---- Checks ---------------------------------------------------------------
    def require_assets(self, asset_ids):
        ids = [asset_ids] if isinstance(asset_ids, str) else list(asset_ids or [])
        if not ids:
            raise ToolError("Give at least one asset_id. Use resolve_asset or list_assets to find them.")
        missing = [i for i in ids if i not in self.covered]
        if missing:
            raise CoverageError(f"Not in coverage: {', '.join(missing)}. Use resolve_asset to check spelling. Do not research these or use another asset instead.")
        return ids

    def require(self, values, known, what):
        values = [values] if isinstance(values, str) else list(values)
        unknown = [v for v in values if v not in set(known)]
        if unknown:
            raise ToolError(f"Unknown {what}: {', '.join(map(str, unknown))}. Known: {', '.join(sorted(map(str, set(known))))[:600]}")
        return values

    def period(self, table, start=None, end=None, default_days=90):
        last = self.t[table].date.max()
        try:
            end = min(pd.Timestamp(end), last) if end else last
            start = pd.Timestamp(start) if start else end - pd.Timedelta(days=default_days)
        except (TypeError, ValueError):
            raise ToolError("Dates must look like 2026-12-31.") from None
        if start > end:
            raise ToolError("start is after end.")
        return start, end

    # ---- Semantic layer --------------------------------------------------------
    def metric(self, metrics, by=(), filters=(), start=None, end=None):
        """Defined numbers come from the semantic layer, never from the tool's own maths.

        Tools call only this method, so the engine underneath can change without touching any tool.
        Returns a DataFrame with one column per group field and per metric, and the layer's answer (notes, definitions, dates)."""
        if getattr(self, "_layer", None) is None:
            sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
            from semantic_layer import SemanticLayer
            self._layer = SemanticLayer(self.dir)
        day = lambda d: None if d is None else str(pd.Timestamp(d).date())
        metrics = [metrics] if isinstance(metrics, str) else list(metrics)
        answer = self._layer.query(metrics, group_by=list(by), filters=list(filters), start=day(start), end=day(end), limit=1000)
        if answer["truncated"]:
            raise ToolError("Too many rows from the semantic layer; filter further.")
        frame = pd.DataFrame(answer["rows"], columns=list(by) + metrics)
        frame.columns = [c.split(".")[-1] for c in frame.columns]
        return frame, answer

    def metric_definition(self, *names):
        """The semantic layer's own definitions, so tool results say exactly what each number is."""
        self.metric([names[0]]) if getattr(self, "_layer", None) is None else None
        return " ".join(f"{n}: {self._layer.metrics[n]['description']}" for n in names)

    # ---- Results --------------------------------------------------------------
    def save(self, tool, frame, definition, source="Fictional demo data", notes=(), params=None, summary=None):
        rid = f"r{len(self.results) + 1:03d}_{tool}"
        frame = frame.reset_index(drop=True)
        dates = frame["date"] if "date" in frame else None
        as_of = plain(dates.max()) if dates is not None and len(frame) else (params or {}).get("end", (params or {}).get("as_of"))
        self.results[rid] = dict(tool=tool, frame=frame, definition=definition, source=source, notes=list(notes),
                                 params={k: plain(v) if not isinstance(v, (list, dict)) else v for k, v in (params or {}).items()}, as_of=plain(as_of), summary=summary)
        out = {"result_id": rid, "definition": definition, "source": source, "as_of": plain(as_of), "row_count": len(frame),
               "columns": list(frame.columns), "rows": [{k: plain(v) for k, v in r.items()} for r in frame.head(PREVIEW_ROWS).to_dict("records")],
               "truncated": len(frame) > PREVIEW_ROWS, "notes": list(notes)}
        if summary is not None:
            out["summary"] = {k: plain(v) if not isinstance(v, (list, dict)) else v for k, v in summary.items()}
        return out

    def result(self, result_id):
        if result_id not in self.results:
            raise ToolError(f"Unknown result_id {result_id!r}. Use an id returned by an earlier tool in this conversation.")
        return self.results[result_id]
