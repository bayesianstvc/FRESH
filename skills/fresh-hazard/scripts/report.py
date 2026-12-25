# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pandas", "matplotlib", "python-docx"]
# ///
"""report: from the results FRESH saved to facts, checked text and a report.

  python report.py facts <run folder> [--job job.json]      every number of the report, taken or recomputed from the saved files -> facts.json
  python report.py score <hold-out run folder> [--into <run folder>]   accuracy on the data left out -> validation.json (validation-block.json)
  python report.py verify <run folder> [--text narrative.json]          every number of a text must be one of the facts
  python report.py build <run folder> [--lang en|zh] [--text narrative.json] [--word]     report.html (one file) and, if asked, report.docx; GeoTIFF maps where rasterio is there
  python report.py apply <run folder> --table new.csv [--out file.csv]       the saved effects applied to other factor values or places (a scenario, a coming year)
  python report.py apply <run folder> --change "rain_mm*1.1" "temp+2"        the same with the grid of the job, one or more factors changed

<run folder> is the folder given to 'fresh.ps1 start -Out'. Without --text the report is written from the facts alone.
Exit codes: 0 done, 1 the text holds numbers or claims that the facts do not support, 2 wrong use.
"""
from __future__ import annotations
import argparse, base64, datetime, hashlib, html, json, math, re, sys
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import freshkit as kit

CITE = ("Tang Z, Wang Z, Xie X, Tang X, Zhu Y, Huang X, Song Y, Wang N, Xu C, Wang C, Wang Z, Song C. FRESH: Fine-resolution evaluation of spatial hazards, "
        "from factor effects to occurrence, number, and size, in space and time. Manuscript, 2026.")
SITE = "https://github.com/bayesianstvc/FRESH"


# ---- the saved results ------------------------------------------------------------------------------------------------
def load(run: Path, job_file=None):
    res = json.loads((run / "result.json").read_text(encoding="utf-8-sig")); job_file = Path(job_file or res["job"]); job = json.loads(job_file.read_text(encoding="utf-8-sig")) if job_file.exists() else {}
    saved = res["results"] if isinstance(res["results"], list) else [res["results"]]
    return res, job, job_file.parent, [Path(r["folder"]) if Path(r["folder"]).exists() else run / Path(r["folder"]).name for r in saved]


MODEL = ("x", "y", "coordinates", "time", "responses", "area", "occurrence_area", "factors", "deviation")


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _model(job):
    """What of a job decides the numbers: words for the report, threads and the year shown do not."""
    return {k: job[k] for k in MODEL if job.get(k) not in (None, "", [])}


def same_inputs(res, job, base):
    """The tables and the model must still be those of the run: places are found by the number of the row."""
    was = res.get("inputs") or {}; off = [f"the table {job[k]} has changed since the run" for k in ("table", "grid") if was.get(k) and job.get(k) and (not (base / job[k]).is_file() or _sha(base / job[k]) != was[k].lower())]
    if res.get("job_as_run"):
        a, b = _model(res["job_as_run"]), _model(job); off += [f"'{k}' of the job is another one than in the run" for k in MODEL if a.get(k) != b.get(k)]
        off += [f"the job names another {k} than the run" for k in ("table", "grid") if (res["job_as_run"].get(k) or None) != (job.get(k) or None)]
    if off: raise SystemExit("These results do not belong to the present data: " + "; ".join(off) + ". Put the files of the run back, or start the job again.")


def stamp(job, base, grid=False):
    """Marks what was computed from a run, so that it is never told about another one."""
    f = [job["table"]] + ([job["grid"]] if grid and job.get("grid") else []); return hashlib.sha256(json.dumps([_model(job), [_sha(base / q) for q in f]], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _csv(p):
    return pd.read_csv(p, encoding="utf-8", keep_default_na=False, na_values=[""])


def _rank_corr(a, b):
    ok = a.notna() & b.notna()
    return a[ok].rank().corr(b[ok].rank())


def _auc(score, y):
    r = pd.Series(np.asarray(score, float)).rank().to_numpy(); y = np.asarray(y) == 1; a, b = y.sum(), (~y).sum(); return float((r[y].sum() - a * (a + 1) / 2) / (a * b)) if a and b else math.nan


def _phi(z):
    return 0.5 * (1 + np.vectorize(math.erf)(np.asarray(z, float) / math.sqrt(2)))


def _respond(kind, eta, area, par):
    if kind == "occurrence": return -np.expm1(-area * np.exp(eta))
    if kind == "count": return area * np.exp(eta)
    if kind == "positive": return np.exp(eta + par.get("sdlog", 0) ** 2 / 2)
    f = lambda q: 1 / (1 + np.exp(-q)); p0, p1 = 1 - f(eta - par["lower_cut"]), f(eta - par["upper_cut"]); return p1 + (1 - p0 - p1) * f(eta)


class Mesh:
    """The coefficient surfaces between the nodes of the mesh (barycentric weights, as the README of the results says)."""
    def __init__(self, folder):
        from matplotlib.tri import Triangulation
        n = _csv(folder / "mesh_nodes.csv"); t = _csv(folder / "mesh_triangles.csv").to_numpy() - 1; self.x, self.y = n["x_km"].to_numpy(), n["y_km"].to_numpy(); self.t = t
        self.find = Triangulation(self.x, self.y, t).get_trifinder()

    def at(self, x, y, values):
        x, y = np.asarray(x, float), np.asarray(y, float); k = self.find(x, y); out = np.full((len(x), values.shape[1]), np.nan); ok = k >= 0; v = self.t[k[ok]]; X, Y = self.x[v], self.y[v]
        det = (Y[:, 1] - Y[:, 2]) * (X[:, 0] - X[:, 2]) + (X[:, 2] - X[:, 1]) * (Y[:, 0] - Y[:, 2])
        a = ((Y[:, 1] - Y[:, 2]) * (x[ok] - X[:, 2]) + (X[:, 2] - X[:, 1]) * (y[ok] - Y[:, 2])) / det; b = ((Y[:, 2] - Y[:, 0]) * (x[ok] - X[:, 2]) + (X[:, 0] - X[:, 2]) * (y[ok] - Y[:, 2])) / det
        out[ok] = a[:, None] * values[v[:, 0]] + b[:, None] * values[v[:, 1]] + (1 - a - b)[:, None] * values[v[:, 2]]; return out


def _all(b):
    """The share in percent of the places where it holds; 100 and 0 only when it is every one or none."""
    b = np.asarray(b, bool); v = 100 * b.mean(); r = _round(v, 3); return 99.9 if r == 100 and not b.all() else r


def _round(v, d=4):
    return None if v is None or not np.isfinite(v) else (float(f"{float(v):.{d}g}"))


def _nearest(ax, ay, bx, by, block=2_000_000):
    """For every a the position of the nearest b, and its distance."""
    ax, ay, bx, by = (np.asarray(v, float) for v in (ax, ay, bx, by)); n = max(1, block // max(len(bx), 1)); at, far = [np.zeros(0, int)], [np.zeros(0)]
    for i in range(0, len(ax), n): d = (ax[i:i + n, None] - bx) ** 2 + (ay[i:i + n, None] - by) ** 2; j = d.argmin(axis=1); at.append(j); far.append(np.sqrt(d[np.arange(len(j)), j]))
    return np.concatenate(at), np.concatenate(far)


# ---- facts ------------------------------------------------------------------------------------------------------------
def facts(run: Path, job_file=None):
    res, job, base, folders = load(run, job_file); z = folders[0]; about = job.get("about", {}) or {}; R = _csv(z / "responses.csv"); FAC = _csv(z / "factors.csv"); FAC = FAC[FAC["kind"] == "coefficient surface"]
    own = bool(job.get("table")); obs = grid = None; head = (z / "README.txt").read_text(encoding="utf-8").splitlines(); model = next((l.split(":", 1)[1].strip() for l in head if l.startswith("Model:")), ""); data = next((l.split(":", 1)[1].strip() for l in head if l.startswith("Data:")), "")
    if own: same_inputs(res, job, base); obs, _ = kit.read_as_fresh(base / job["table"])
    if own and job.get("grid"): grid, _ = kit.read_as_fresh(base / job["grid"], 2)
    names = None
    if own:
        c = about.get("place") or kit.place_column(obs)
        names = obs[c].map(lambda v: None if v is None or v != v or not str(v).strip() else f"{v:g}" if isinstance(v, float) and v == v and abs(v) < 1e6 else (f"{v:.0f}" if isinstance(v, float) and v == v else str(v))) if c in obs.columns else None
    label = lambda c: (about.get("labels") or {}).get(c, c); unit = lambda c: (about.get("units") or {}).get(c, "")
    out = {"title": about.get("title") or data, "data": data, "model": model, "program_version": res.get("version"), "analysis_seconds": res.get("analysis_seconds"), "threads": res.get("threads"), "run": res.get("run"), "built_in": job.get("builtin"),
           "place_column": c if own else None, "unit_name": about.get("unit_name", "place"), "factors": {f: {"label": label(f), "unit": unit(f)} for f in FAC["name"]}, "responses": {}}
    mesh = Mesh(z); dirs = {}; drawn = bool(own and not job.get("area") and kit.zeros_drawn(job, base, obs))
    x, y, t = job.get("x"), job.get("y"), job.get("time") or None
    for _, r in R.iterrows():
        d = z / "tables" / r["id"]; kind = r["type"]; U = _csv(d / "units.csv"); C = _csv(d / "contributions.csv"); S = _csv(d / "scaling.csv").set_index("factor"); FX = _csv(d / "fixed.csv").set_index("term"); M = _csv(d / "surface_mean_at_nodes.csv"); SD = _csv(d / "surface_sd_at_nodes.csv")
        DV = _csv(d / "deviations_by_year.csv") if (d / "deviations_by_year.csv").exists() else None; G = _csv(d / "grid.csv") if (d / "grid.csv").exists() else None; P = _csv(d / "prediction.csv").set_index("quantity")["value"] if (d / "prediction.csv").exists() else None
        fac = [f[len("coefficient_"):] for f in M.columns if f.startswith("coefficient_")]; par = {k: float(P[k]) for k in ("sdlog", "lower_cut", "upper_cut") if P is not None and k in P.index}; per_area = float(P["area_km2"]) if P is not None and "area_km2" in P.index else 1.0
        st = "time" in U.columns and U["time"].notna().any(); o = {"name": r["name"], "label": label(r["name"]), "type": kind, "rows_in_model": int(r["rows_in_model"]), "mesh_nodes": len(M)}; out["responses"][r["id"]] = o
        ob = U["observed"].astype(float); o["observed"] = {"mean": _round(ob.mean()), "min": _round(ob.min()), "max": _round(ob.max()), **({"with_event": int((ob > 0).sum()), "share_with_event_pct": _round(100 * (ob > 0).mean(), 3)} if kind in ("occurrence", "count") else {}), **({"total": int(ob.sum())} if kind == "count" else {})}; dr = drawn and kind == "occurrence"
        if dr: o["zeros_drawn_at_random"] = int((ob == 0).sum())
        if st: o["years"] = [int(U["time"].min()), int(U["time"].max())]
        # contributions
        C2 = {(q["factor"], q["part"]): {k: _round(q[k], 3) for k in ("mean", "lo", "lo50", "median", "hi50", "hi")} for _, q in C.iterrows()}; tot = {}
        for f in C["factor"].unique():
            part = "total" if (f, "total") in C2 else ("space" if (f, "space") in C2 else next(p for (g, p) in C2 if g == f)); tot[f] = {**C2[(f, part)], **({"space": C2[(f, "space")]["mean"], "time": C2[(f, "time")]["mean"]} if (f, "time") in C2 else {})}
        o["contributions_pct"] = dict(sorted(tot.items(), key=lambda q: (q[0] == "Residual", -q[1]["mean"]))); order = [f for f in o["contributions_pct"] if f != "Residual"]; o["order_of_factors"] = order
        # coefficients at the places of the observations
        P0 = None
        if own:
            idx = U["unit"].to_numpy(int) - 1; pl = pd.DataFrame({"x": obs[x].to_numpy()[idx], "y": obs[y].to_numpy()[idx], "name": names.to_numpy()[idx] if names is not None else None, "event": ob.to_numpy() > 0})
            if G is not None and len(G) > 2:
                fx, fy = np.polyfit(G["x"], G["x_km"], 1), np.polyfit(G["y"], G["y_km"], 1); P0 = pl.sort_values("event", ascending=False, kind="stable").drop_duplicates(["x", "y"]).sort_index().copy(); P0["xk"], P0["yk"] = np.polyval(fx, P0["x"]), np.polyval(fy, P0["y"])
        named = P0["name"].notna() & (P0["event"] | (not dr)) if P0 is not None and names is not None else None          # a random place has no name worth telling
        o["factors"] = {}
        for f in fac:
            e = {"center": _round(S.loc[f, "center"]), "sd": _round(S.loc[f, "scale"])}; o["factors"][f] = e
            if P0 is not None:
                b = mesh.at(P0["xk"], P0["yk"], M[["coefficient_" + f]].to_numpy())[:, 0]; s = mesh.at(P0["xk"], P0["yk"], SD[["sd_" + f]].to_numpy())[:, 0]; P0[f] = b
                e["places"] = len(b); e["coefficient"] = {"min": _round(np.nanmin(b), 3), "median": _round(np.nanmedian(b), 3), "max": _round(np.nanmax(b), 3)}; e["positive_at_pct_of_places"] = _all(b[np.isfinite(b)] > 0)
                e["mean_probability_of_the_sign_shown"] = _round(np.nanmean(_phi(np.abs(b) / s)), 3)
                if kind != "proportion": e["times_per_sd"] = {k: _round(math.exp(v), 3) for k, v in e["coefficient"].items()}
                spread, unsure = float(np.nanmax(b) - np.nanmin(b)), float(np.nanmean(s)); e["posterior_sd"] = _round(unsure, 3)
                if 20 <= e.get("positive_at_pct_of_places", 0) <= 80 and abs(float(np.nanmedian(b))) < 0.5 * float(np.nanstd(b)): e["no_common_direction"] = True
                if kind == "proportion" and "linear_predictor" in U.columns:          # what one standard deviation means in points of the share, on average over the observations
                    q = pd.Series(b, index=pd.MultiIndex.from_arrays([P0["x"], P0["y"]])).reindex(pd.MultiIndex.from_arrays([pl["x"], pl["y"]])).to_numpy(); q0 = U["linear_predictor"].to_numpy(float)
                    e["change_of_the_share_per_sd_pct_points"] = _round(100 * float(np.nanmean(_respond(kind, q0 + q, 1.0, par) - _respond(kind, q0, 1.0, par))), 3)
                if spread < 2 * unsure: e["differs_between_places_by_less_than_its_uncertainty"] = True          # its extremes then name no places
                elif names is not None:
                    q = P0.assign(b=b)[named].dropna(subset=["b"]).sort_values("b"); e["most_positive"] = [{"place": n, "coefficient": _round(v, 3)} for n, v in zip(q["name"][::-1][:3], q["b"][::-1][:3]) if v > 0]; e["most_negative"] = [{"place": n, "coefficient": _round(v, 3)} for n, v in zip(q["name"][:3], q["b"][:3]) if v < 0]
            if DV is not None and f in set(DV["factor"]):
                q = DV[(DV["factor"] == f) & (DV["year"].isin(U["time"]) if "time" in U.columns else True)].sort_values("mean"); g = lambda w: {"year": int(w["year"]), "deviation": _round(w["mean"], 3), "lo": _round(w["lo"], 3), "hi": _round(w["hi"], 3), "probability_of_the_sign_shown": _round(float(_phi(abs(w["mean"]) / w["sd"])), 3)}; e["year_highest"], e["year_lowest"] = g(q.iloc[-1]), g(q.iloc[0])
        # fit to the observations in the model
        ft = U["fitted"].astype(float); o["fit_in_sample"] = {"auc": _round(_auc(ft, ob), 3)} if kind == "occurrence" else {"rank_correlation": _round(_rank_corr(ob, ft), 3)}
        if own:
            q = pd.DataFrame({"name": pl["name"].to_numpy(), "x": pl["x"].to_numpy(), "y": pl["y"].to_numpy(), "ob": ob.to_numpy(), "ft": ft.to_numpy(), "t": U["time"].to_numpy() if st else 0})
            if kind in ("occurrence", "count"):                        # a unit as a whole, not per km2: large units come first here
                w = q.groupby(["x", "y"], sort=False).agg(name=("name", "first"), rows=("ob", "size"), observed=("ob", "sum"), expected=("ft", "sum")).reset_index().sort_values("expected", ascending=False).head(10)
                o["units_as_a_whole"] = [{"place": a["name"], "x": _round(a["x"], 6), "y": _round(a["y"], 6), "observed": int(a["observed"]), "expected": _round(a["expected"], 3), **({"years": int(a["rows"])} if st else {})} for _, a in w.iterrows()]
                if st:
                    w = q.groupby("t").agg(observed=("ob", "sum"), fitted=("ft", "sum")); o["events_by_year"] = {str(int(k)): {"observed": int(a["observed"]), "fitted": _round(a["fitted"], 3)} for k, a in w.iterrows()}; gap = (w["observed"] - w["fitted"]).abs(); y_ = gap.idxmax(); o["year_fitted_worst"] = {"year": int(y_), "observed": int(w.loc[y_, "observed"]), "fitted": _round(w.loc[y_, "fitted"], 3)}
            if st and P0 is not None:       # does the direction hold between the years of one place, or only between places?
                OF = _csv(z / "observation_factors.csv"); hit = (ob.to_numpy() > 0) if kind == "occurrence" else (ob.to_numpy() > ob.groupby([q["x"], q["y"]]).transform("mean").to_numpy()); at = {(a, b): i for i, (a, b) in enumerate(zip(P0["x"], P0["y"]))}; pos = np.array([at[(a, b)] for a, b in zip(q["x"], q["y"])])
                for f in fac:
                    v = OF["factor_" + f].to_numpy(float); w = pd.DataFrame({"p": pos, "v": v, "h": hit}).groupby(["p", "h"])["v"].mean().unstack()
                    if w.shape[1] < 2 or pd.Series(v).groupby(pos).nunique().median() < 2: continue
                    d_ = (w[True] - w[False]).dropna()
                    if len(d_) < 3: continue
                    c_ = P0[f].to_numpy()[d_.index]; o["factors"][f]["between_years_of_one_place"] = {"places": int(len(d_)), "compares": "years with an event and years without one" if kind == "occurrence" else "years with a higher value than the place has on average and the other years" if kind in ("proportion", "positive") else "years with more events than the place has on average and the other years", "same_direction_as_the_coefficient_at_pct_of_places": _all(np.sign(d_) == np.sign(c_)), "median_difference_event_years_minus_others": _round(float(d_.median()), 3)}
        # the prediction on the grid, every year, recomputed from the saved surfaces and the factor values of the grid table
        if G is not None and "prediction" in G.columns:
            ok = G["status"] == "value"; g = {"unit": r["prediction_unit"], "area_km2": per_area if P is not None and "area_km2" in P.index else None, "cells": int(G["cell"].nunique()), "cells_with_value": int(ok.sum()), "cells_beyond_factor_range": int((G.loc[ok, "factors_outside_range"].astype(float) > 0).sum())}; o["prediction"] = g
            cells = G.loc[ok, ["x", "y", "x_km", "y_km", "linear_predictor", "prediction"]].reset_index(drop=True); B = mesh.at(cells["x_km"], cells["y_km"], M[["coefficient_" + f for f in fac]].to_numpy()); saved_year = int(G["time"].iloc[0]) if "time" in G.columns and G["time"].notna().any() else None; g["year_saved"] = saved_year
            dev = {f: DV[DV["factor"] == f].set_index("year")["mean"] for f in fac} if DV is not None else {}; frames = {}
            if grid is not None and all(f in grid.columns for f in fac):
                key = lambda a, b: a.map("{:.10g}".format) + "|" + b.map("{:.10g}".format); at = pd.Series(np.arange(len(cells)), index=key(cells["x"], cells["y"])); gg = grid if not (st and t in grid.columns) else grid; k = key(gg[x], gg[y]).map(at); gg = gg[k.notna()].assign(_k=k.dropna().astype(int))
                for yr, q in (gg.groupby(t) if st and t in gg.columns else [(None, gg)]):
                    if st and not (o["years"][0] <= yr <= o["years"][1]): continue
                    b = B[q["_k"]].copy(); eta = np.full(len(q), FX.loc["Intercept", "mean"], float)
                    for j, f in enumerate(fac):
                        s = dev[f] if f in dev and len(dev[f]) else None; bb = b[:, j] + (np.interp(yr, s.index, s.values) if s is not None else 0); eta = eta + bb * (q[f].to_numpy(float) - S.loc[f, "center"]) / S.loc[f, "scale"]
                    e = np.full(len(cells), np.nan); e[q["_k"]] = eta; frames[int(yr) if yr is not None else 0] = e
                ref = frames.get(saved_year if st else 0)
                if ref is not None: g["largest_difference_to_the_saved_prediction"] = float(np.nanmax(np.abs(ref - cells["linear_predictor"].to_numpy(float))))
            if not frames or g.get("largest_difference_to_the_saved_prediction", 1) > 1e-6: frames = {saved_year or 0: cells["linear_predictor"].to_numpy(float)}
            kept = {k: _respond(kind, v, per_area, par) for k, v in frames.items()}; per = 1; extra = {}
            if kind == "count" and g["area_km2"]: m_ = float(np.nanmean(np.vstack(list(kept.values())))); per = next((q for q in (1, 100, 1000) if m_ * q >= 0.1), 10000); g["per_km2"] = per          # a number people can read
            pred = {k: v * per for k, v in kept.items()}; now = pred[saved_year or 0]; g["mean"], g["median"], g["p95"], g["max"] = (_round(q, 3) for q in (np.nanmean(now), np.nanmedian(now), np.nanpercentile(now, 95), np.nanmax(now)))
            ex = np.sort(np.exp(frames[saved_year or 0][np.isfinite(frames[saved_year or 0])]))[::-1] if kind in ("occurrence", "count") else None
            if ex is not None: g["top_tenth_of_cells_holds_pct_of_expected_events"] = _round(100 * ex[: max(1, len(ex) // 10)].sum() / ex.sum(), 3)
            if len(pred) > 1:
                by = {k: float(np.nanmean(v)) for k, v in sorted(pred.items())}; g["mean_by_year"] = {str(k): _round(v, 3) for k, v in by.items()}; g["year_highest"] = max(by, key=by.get); g["year_lowest"] = min(by, key=by.get); ys = sorted(by); n = max(1, min(5, len(ys) // 3)); a, b = np.mean([by[q] for q in ys[:n]]), np.mean([by[q] for q in ys[-n:]])
                g["first_and_last_years"] = {"years_each": n, "first": _round(a, 3), "last": _round(b, 3), "change_pct": _round(100 * (b / a - 1), 3)}
            avg = np.nanmean(np.vstack([pred[k] for k in pred]), axis=0)
            if dr: g["unit"] = "susceptibility from 0 to 1 that ranks places"
            if dr and len(pred) == 1 and len(cells) >= 50:             # how the events fit the map: fifths of the area, cells are of one size
                q = pl[pl["event"]].drop_duplicates(["x", "y"]) if not t else pl[pl["event"]]; i, d_ = _nearest(np.polyval(fx, q["x"]), np.polyval(fy, q["y"]), cells["x_km"], cells["y_km"]); step = max(abs(fx[0]) * float(np.median(np.diff(np.unique(cells["x"].round(8))))), abs(fy[0]) * float(np.median(np.diff(np.unique(cells["y"].round(8)))))); i = i[d_ <= step]; fifth = np.clip(np.ceil(5 * now[np.isfinite(now)].argsort().argsort() / max(len(now) - 1, 1)).astype(int) - 1, 0, 4) if np.isfinite(now).all() else None
                if fifth is not None and len(i): n5 = np.bincount(fifth[i], minlength=5); g["events_on_the_map"] = int(len(i)); g["events_by_fifth_of_the_area_lowest_to_highest"] = [int(a) for a in n5]; g["events_in_the_highest_fifth_pct"] = _round(100 * n5[4] / n5.sum(), 3); extra = {"fifth": fifth, "events": (q["x"].to_numpy(), q["y"].to_numpy())}
            if P0 is not None and names is not None and named.any():
                P1 = P0[named]; near = _nearest(cells["x_km"], cells["y_km"], P1["xk"], P1["yk"])[0] if len(cells) * len(P1) < 4e9 else None
                if near is not None:
                    q = pd.DataFrame({"i": near, "p": avg, "n": now}).groupby("i").agg(p=("p", "mean"), n=("n", "mean"), cells=("p", "size")); few = q["cells"] < 3; q = q[~few] if (~few).sum() >= 10 else q; top_now = q["n"].sort_values(ascending=False).head(8); q = q.sort_values("p", ascending=False).head(10)          # a place with a cell or two on a small island says little
                    g["highest_places_in_year_saved"] = [{"place": P1["name"].iloc[i], "x": _round(P1["x"].iloc[i], 6), "y": _round(P1["y"].iloc[i], 6), "prediction": _round(w, 3)} for i, w in top_now.items()]; g["highest_places"] = [{"place": P1["name"].iloc[i], "x": _round(P1["x"].iloc[i], 6), "y": _round(P1["y"].iloc[i], 6), "mean_prediction": _round(w["p"], 3), "in_year_saved": _round(w["n"], 3), "cells": int(w["cells"])} for i, w in q.iterrows()]; g["places_rule"] = "mean over the grid cells nearest to the place" + (", all years" if len(pred) > 1 else "")
            dirs[r["id"]] = {"cells": cells, "pred": kept, "per": per, "saved": saved_year or 0, **extra}
        if st: q = U.assign(o=ob if kind != "occurrence" else ob * 100).groupby("time")["o"].mean(); o["observed_mean_by_year" + ("_pct" if kind == "occurrence" else "")] = {str(int(k)): _round(v, 3) for k, v in q.items()}
    aside = []; v = run / "validation.json"
    def ours(f, mark): q = json.loads(f.read_text(encoding="utf-8")); return q if not own or q.pop("made_for", None) == mark else aside.append(f.name)
    vals = [q for f in [v, *sorted(run.glob("validation-*.json"))] if f.exists() and (q := ours(f, stamp(job, base) if own else None))]
    if vals: out["validation"] = vals[0]
    if vals[1:]: out["more_validations"] = vals[1:]
    sc = [q for f in sorted(run.glob("scenario-*.json")) if (q := ours(f, stamp(job, base, True) if own else None))]
    if sc: out["scenarios"] = sc                                       # what 'apply' computed may be told in the text
    s = next((p for p in [base / "steps.json", *base.glob("*/steps.json")] if p.exists()), None) if own else None
    if s: out["preparation"] = json.loads(s.read_text(encoding="utf-8"))
    if own: ck = kit.check(Path(job_file or res["job"])); out["check"] = {"warnings": ck["warnings"], "places": ck["facts"].get("places"), "observations": ck["facts"].get("observations"), "extent_km": ck["facts"].get("extent_km"), "cell_km2": (ck["facts"].get("grid") or {}).get("cell_km2") if isinstance(ck["facts"].get("grid"), dict) else None}
    if own and ck["ok"]:
        for (_, r), c in zip(out["responses"].items(), ck["facts"]["responses"]):
            if r["rows_in_model"] != c["rows_in_model"]: raise SystemExit(f"FRESH had {r['rows_in_model']:,} rows of '{r['name']}' in the model, the table of the job gives {c['rows_in_model']:,}: the results were computed from another table. Start the job again into a new folder")
    cp = run / "computed.json"
    if cp.exists() and cp.stat().st_mtime < (run / "result.json").stat().st_mtime: aside.append(cp.name)
    elif cp.exists(): out["computed"] = json.loads(cp.read_text(encoding="utf-8-sig"))          # numbers of a computation of one's own, kept beside the report
    if aside: out["left_aside"] = aside; print("left aside, because they were made for other data or another model: " + ", ".join(aside), file=sys.stderr)
    out["sources"] = about.get("sources", []); (run / "facts.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); return out, dirs, z


# ---- maps for a GIS, and other factor values --------------------------------------------------------------------------
def geotiffs(run, F, dirs, z, job):
    """The prediction (one band per year) and the coefficients as GeoTIFF, when the cells are a regular grid."""
    try: import rasterio; from rasterio.transform import from_origin
    except ImportError: return []
    made = []; crs = {"lonlat": "EPSG:4326"}.get(job.get("coordinates")) or (job.get("about") or {}).get("crs"); crs = crs or ("EPSG:4326" if job.get("builtin") else None)
    for k, D in dirs.items():
        c = D["cells"]; step = []
        for a in ("x", "y"):
            q = np.unique(c[a].round(7)); d = np.diff(q); step.append(float(np.median(d)) if len(d) else 0)
        dx, dy = step
        if dx <= 0 or dy <= 0: continue
        j, i = (c["x"] - c["x"].min()) / dx, (c["y"].max() - c["y"]) / dy
        if max(np.abs(j - j.round()).max(), np.abs(i - i.round()).max()) > 0.05 or (j.max() + 1) * (i.max() + 1) > 4e7: continue
        j, i = j.round().astype(int).to_numpy(), i.round().astype(int).to_numpy(); shape = (i.max() + 1, j.max() + 1); tr = from_origin(c["x"].min() - dx / 2, c["y"].max() + dy / 2, dx, dy); (run / "maps").mkdir(exist_ok=True)
        def put(name, bands):
            f = run / "maps" / name
            with rasterio.open(f, "w", driver="GTiff", height=shape[0], width=shape[1], count=len(bands), dtype="float32", crs=crs, transform=tr, nodata=-9999, compress="deflate") as r:
                for b, (label, v) in enumerate(bands.items(), 1): a = np.full(shape, -9999, "float32"); a[i, j] = np.where(np.isfinite(v), v, -9999); r.write(a, b); r.set_band_description(b, str(label))
            made.append(f)
        name = _file(F["responses"][k]["name"]) or k; name = f"{k}-{name}" if any(q.name == f"{name}-prediction.tif" for q in made) else name; put(f"{name}-prediction.tif", {(y or "prediction"): D["pred"][y] for y in sorted(D["pred"])})
        g = _csv(z / "tables" / k / "grid.csv"); g = g[g["status"] == "value"].reset_index(drop=True); put(f"{name}-coefficients.tif", {q[len("coefficient_"):]: g[q].to_numpy(float) for q in g.columns if q.startswith("coefficient_")})
    return made


def _file(name):
    """A name as a file name: letters of every script stay, so that two Chinese names do not become one."""
    t = re.sub(r"[^\w.=+-]+", "_", name).strip("_. "); return t if len(t) <= 80 else t[:70] + "-" + hashlib.sha256(name.encode()).hexdigest()[:8]


def apply(run, table=None, change=None, out=None):
    """The effects FRESH estimated, applied to other values of the factors. Associations: what the hazard would be if they held."""
    res, job, base, folders = load(run); z = folders[0]
    if not job.get("table"): raise SystemExit("only for analyses of own data")
    same_inputs(res, job, base)
    x, y, t, fac = job["x"], job["y"], job.get("time") or None, job["factors"]; src = Path(table) if table else base / (job.get("grid") or ""); d, why = kit.read_as_fresh(src, 2) if src.is_file() else (None, "there is no grid table in the job: give --table")
    if why: raise SystemExit(why)
    miss = [c for c in [x, y, *fac] if c not in d.columns]
    if miss: raise SystemExit(f"the table lacks: {', '.join(miss)}")
    said, before = [], d.copy()
    for c in change or []:
        m = re.fullmatch(r"\s*(.+?)\s*([*+\-=])\s*([0-9.]+(?:[eE][-+]?\d+)?)\s*", c)
        if not m or m.group(1) not in fac: raise SystemExit(f"'{c}' is not a change of a factor of the model (write for example \"{fac[0]}*1.1\", \"{fac[0]}+5\" or \"{fac[0]}=0\")")
        f, o, v = m.group(1), m.group(2), float(m.group(3)); d[f] = {"*": d[f] * v, "+": d[f] + v, "-": d[f] - v, "=": d[f] * 0 + v}[o]; said.append(f"{f} {o} {v:g}")
    mesh = Mesh(z); R = _csv(z / "responses.csv"); r0 = R["id"].iloc[0]; G = _csv(z / "tables" / r0 / "grid.csv"); fx, fy = np.polyfit(G["x"], G["x_km"], 1), np.polyfit(G["y"], G["y_km"], 1); xk, yk = np.polyval(fx, d[x]), np.polyval(fy, d[y]); obs, _ = kit.read_as_fresh(base / job["table"]); h = np.column_stack([np.polyval(fx, obs[x]), np.polyval(fy, obs[y])]); h = h[np.isfinite(h).all(axis=1)]; edge = max(np.ptp(h[:, 0]), np.ptp(h[:, 1])) / 20
    far = kit._away(xk, yk, kit._hull(h)) > edge * 1.5; new = pd.DataFrame({x: d[x], y: d[y], **({t: d[t]} if t and t in d.columns else {})}); facts_ = {"made_for": stamp(job, base, True), "changes": said, "table": src.name, "rows": len(d), "rows_outside_the_area_of_the_observations": int(far.sum()), "responses": {}}
    for _, r in R.iterrows():
        q = z / "tables" / r["id"]; kind = r["type"]; M = _csv(q / "surface_mean_at_nodes.csv"); S = _csv(q / "scaling.csv").set_index("factor"); b0 = _csv(q / "fixed.csv").set_index("term").loc["Intercept", "mean"]; P = _csv(q / "prediction.csv").set_index("quantity")["value"]; par = {k: float(P[k]) for k in ("sdlog", "lower_cut", "upper_cut") if k in P.index}; area = float(P["area_km2"]) if "area_km2" in P.index else 1.0; DV = _csv(q / "deviations_by_year.csv") if (q / "deviations_by_year.csv").exists() else None; B = mesh.at(xk, yk, M[["coefficient_" + f for f in fac]].to_numpy()); no_year = 0
        def eta_of(w):
            nonlocal no_year; e = np.full(len(w), b0, float)
            for j, f in enumerate(fac):
                b = B[:, j].copy()
                if DV is not None and f in set(DV["factor"]):
                    s = DV[DV["factor"] == f].set_index("year")["mean"]; yr = w[t].to_numpy(float) if t in w.columns else np.full(len(w), np.nan); inside = (yr >= s.index.min()) & (yr <= s.index.max()); b += np.where(inside, np.interp(np.where(inside, yr, s.index.min()), s.index, s.values), 0); no_year = int((~inside).sum())
                e += b * (w[f].to_numpy(float) - S.loc[f, "center"]) / S.loc[f, "scale"]
            return np.where(far, np.nan, e)
        p = _respond(kind, eta_of(d), area, par); col = f"{r['name']}_prediction"; new[col] = p; out_range = {f: _round(100 * float(((d[f] < S.loc[f, "min"]) | (d[f] > S.loc[f, "max"]))[~far].mean()), 3) for f in fac}; e = {"name": r["name"], "type": kind, "area_km2": area, "mean": _round(np.nanmean(p), 3), "max": _round(np.nanmax(p), 3), "rows_beyond_the_range_of_the_observations_pct": out_range}
        if no_year: e["rows_in_years_without_a_deviation"] = no_year; e["note"] = "in years outside the observations the long-term effect is used"
        if change:
            p0 = _respond(kind, eta_of(before), area, par); new[f"{r['name']}_before"] = p0; e |= {"mean_before": _round(np.nanmean(p0), 3), "change_of_the_mean_pct": _round(100 * (np.nanmean(p) / np.nanmean(p0) - 1), 3), "higher_at_pct_of_rows": _round(100 * float(np.nanmean(np.where(np.isfinite(p), p > p0, np.nan))), 3)}
        facts_["responses"][r["id"]] = e
    f = Path(out) if out else run / ("scenario-" + _file(("_".join(said).replace("*", "x") if said else src.stem)) + ".csv"); new.to_csv(f, index=False, encoding="utf-8", lineterminator="\n"); (f.with_suffix(".json")).write_text(json.dumps(facts_, ensure_ascii=False, indent=1), encoding="utf-8"); return facts_, f


# ---- accuracy on data left out ----------------------------------------------------------------------------------------
def score(run: Path, into=None):
    res, job, base, folders = load(run); h = job.get("holdout")
    if not h: raise SystemExit("this run was not made from a hold-out job (freshkit.py holdout)")
    same_inputs(res, job, base)
    if into:
        _, main_, mb, _ = load(Path(into))
        if _model(main_) != _model(job): raise SystemExit("the hold-out run has another model than the run it is meant for: " + ", ".join(k for k in MODEL if _model(main_).get(k) != _model(job).get(k)))
        if h.get("of_table") != _sha(mb / main_["table"]): raise SystemExit("the hold-out data were taken from another table than that of the run")
    truth, _ = kit.read_as_fresh(base / h["truth"]); train, _ = kit.read_as_fresh(base / job["table"]); x, y, t = job["x"], job["y"], job.get("time") or None; fac = job["factors"]; places, _ = kit.read_as_fresh(base / job["grid"]); z = folders[0]; R = _csv(z / "responses.csv"); mesh = Mesh(z)
    pc_ = (job.get("about") or {}).get("place"); pc_ = pc_ if pc_ in truth.columns else (kit.place_column(truth) or x)
    out = {"by": h["by"], "share": h["share"], "seed": h["seed"], "rows_left_out": h["rows_left_out"], "rows_used": h["rows_used"], "responses": {}}
    for i, r in R.iterrows():
        d = z / "tables" / r["id"]; kind = r["type"]; M = _csv(d / "surface_mean_at_nodes.csv"); S = _csv(d / "scaling.csv").set_index("factor"); b0 = _csv(d / "fixed.csv").set_index("term").loc["Intercept", "mean"]; G = _csv(d / "grid.csv"); P = _csv(d / "prediction.csv").set_index("quantity")["value"]; DV = _csv(d / "deviations_by_year.csv") if (d / "deviations_by_year.csv").exists() else None
        par = {k: float(P[k]) for k in ("sdlog", "lower_cut", "upper_cut") if k in P.index}; col = r["name"]; area = r["area_column"] if isinstance(r["area_column"], str) and r["area_column"] else None
        fx, fy = np.polyfit(places[x].loc[G["cell"] - 1], G["x_km"], 1), np.polyfit(places[y].loc[G["cell"] - 1], G["y_km"], 1); q = truth[truth[col].notna()].reset_index(drop=True); B = mesh.at(np.polyval(fx, q[x]), np.polyval(fy, q[y]), M[["coefficient_" + f for f in fac]].to_numpy()); eta = np.full(len(q), b0, float)
        for j, f in enumerate(fac):
            s = DV[DV["factor"] == f].set_index("year")["mean"] if DV is not None and f in set(DV["factor"]) else None; eta += (B[:, j] + (np.interp(q[t], s.index, s.values) if s is not None else 0)) * (q[f].to_numpy(float) - S.loc[f, "center"]) / S.loc[f, "scale"]
        # the recomputation must agree with what FRESH itself predicted for the same places in the year saved
        key = lambda a, b: a.map("{:.10g}".format) + "|" + b.map("{:.10g}".format); g = G[G["status"] == "value"]; ref = pd.Series(g["linear_predictor"].to_numpy(float), index=key(g["x"], g["y"])); m = key(q[x], q[y]).map(ref[~ref.index.duplicated()]); same = (q[t] == g["time"].iloc[0]) if t and len(g) else pd.Series(True, index=q.index)
        given = places.set_index(key(places[x], places[y]) + ("|" + places[t].astype(str) if t else ""))[fac]; given = given[~given.index.duplicated()].reindex(key(q[x], q[y]) + ("|" + q[t].astype(str) if t else "")).to_numpy(float); same &= np.isclose(given, q[fac].to_numpy(float), rtol=1e-12, atol=0).all(axis=1)          # several events at one place may carry other factor values than the row FRESH was given
        diff = np.abs(m[same] - eta[same]).max() if same.any() else math.nan
        ok = np.isfinite(eta) & (~key(q[x], q[y]).isin(key(G["x"], G["y"])[G["status"].str.startswith("outside")])).to_numpy(); ok &= ((q[area] > 0).to_numpy() if area else True); out_ = q[~ok]; q, eta = q[ok], eta[ok]; a = q[area].to_numpy(float) if area else np.ones(len(q)); yy = q[col].to_numpy(float); p = _respond(kind, eta, a, par)
        tr = train[train[col].notna()]; ta = tr[area].to_numpy(float) if area else np.ones(len(tr)); ty = tr[col].to_numpy(float)
        if kind == "occurrence":
            lam = ty.mean() / ta.mean()
            for _ in range(200):                                        # one rate per km2 for all: the comparison that knows the areas and nothing else
                e = np.exp(-lam * ta); lam *= 1 + 0.5 * ((ty * ta * e / np.maximum(1 - e, 1e-12)).sum() / ((1 - ty) * ta).sum() - 1)
            p0 = 1 - np.exp(-lam * a)
            c = {"auc": _round(_auc(p, yy), 3), "auc_of_the_area_alone": _round(_auc(p0, yy), 3) if area else 0.5, "brier": _round(np.mean((p - yy) ** 2), 3), "brier_of_one_rate_for_all": _round(np.mean((p0 - yy) ** 2), 3), "expected_events": _round(p.sum(), 3), "observed_events": int(yy.sum())}
        else:
            p0 = a * ty.sum() / ta.sum() if kind == "count" else np.full(len(yy), ty.mean()); c = {"rank_correlation": _round(_rank_corr(pd.Series(p), pd.Series(yy)), 3), "mean_absolute_error": _round(np.mean(np.abs(p - yy)), 3), "mean_absolute_error_of_one_rate_for_all": _round(np.mean(np.abs(p0 - yy)), 3), **({"expected_events": _round(p.sum(), 4), "observed_events": int(yy.sum())} if kind == "count" else {})}
        out["responses"][r["id"]] = {"name": col, "type": kind, "rows_scored": int(len(yy)), "rows_not_scored": int(len(out_)), **({"places_not_scored": sorted(set(out_[pc_].map(lambda v: f"{v:.0f}" if isinstance(v, float) else str(v))))[:12], "why_not_scored": "outside the area of the remaining observations, or a factor or the area of the unit is missing"} if len(out_) else {}), **c, "largest_difference_to_the_prediction_of_fresh": float(diff) if diff == diff else None}
        if diff == diff and diff > 1e-6: raise SystemExit(f"the recomputed prediction of '{col}' differs from that of FRESH by up to {diff:.3g} on the scale of the linear predictor: the saved results do not belong to these data. Run the hold-out job again into a new folder")
        (pd.DataFrame({"row": q.index, "observed": yy, "predicted": p})).to_csv(run / f"holdout-{r['id']}.csv", index=False)
    if into: out = {"made_for": stamp(main_, mb), **out}
    f = Path(into or run) / ("validation.json" if h["by"] == "place" else f"validation-{h['by']}.json"); f.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8"); return out, f


# ---- the text ---------------------------------------------------------------------------------------------------------
CLAIMS = [(r"\bsignifican\w*", "significant"), (r"\bprov(?:es?|ed|ing)\b", "proves"), (r"\bcaus(?:es|ed|ing)\b", "causes"), (r"显著", "显著"), (r"证明了|证实了", "证明"), (r"导致|造成了|引起了", "导致")]


_SHARES = re.compile(r"probab|share|^prediction$|highest_places|mean_by_year|first_and_last|^observed$|^responses$|^scenarios$")
_LESS = re.compile(r"below|lower|less|fewer|decreas|declin|fall|fell|drop|reduc|negativ|minus|under|down|smaller|低|减|降|负|少|小", re.I)


_FALL = re.compile(r"fewer|\bless\b|lower|smaller|\bfalls?\b|\bfell\b|decreas|declin|reduc|\bdrop|\bcuts?\b|shr[iau]nk|\bdown\b|\bs[iau]nk|\brarer|\bscarcer|(?<![最很较更不至])[低减跌少](?!于|数)|(?<![最很较更不至])降(?!水|雨|雪|于)|下滑|回落|(?<!涨)跌", re.I)
_RISE = re.compile(r"\bmore\b|higher|greater|larger|\bris(?:e|es|ing)\b|\brose\b|increas|\bgrow|\bgrew\b|\bup by\b|(?<![最很较更不每])[高增升涨多](?!于|数|少|年)", re.I)


def _values(o, plain, share, years, key="", path=()):
    """Collects the numbers of the facts with their signs: all of them, and apart from them those that may be written as a percentage."""
    if isinstance(o, dict):
        for k, v in o.items():
            if re.fullmatch(r"(1[5-9]|2\d)\d\d", str(k)): years.add(float(k))
            _values(v, plain, share, years, key if "pct" in key else str(k), path + (str(k),))
    elif isinstance(o, (list, tuple)):
        for v in o: _values(v, plain, share, years, key, path)
    elif isinstance(o, bool) or o is None: return
    elif isinstance(o, (int, float)):
        v = float(o); plain += [] if key in ("x", "y") else [v]
        if "computed" in path: share.append((v, 4))          # 8.5 may be 8.5 points: the direction of an own computation is not known here
        part = not {"computed", "scenarios"} & set(path) and "change" not in key          # a part of a whole: 81% of the places is not 81% more
        if "pct" in key: share += [(v, part), (100 - v, part)] if key.startswith(("positive_at", "same_direction")) else [(v, part)]
        elif "times_per_sd" in path: share += [(100 * (v - 1), False), (100 * v, 2)]                         # 1.3 times is 30% more, and 130% of the level, not 130% more
        elif abs(v) <= 1 and key not in ("x", "y") and any(_SHARES.search(q) for q in path[-3:]): share.append((100 * v, part))
        if key.startswith(("year", "first_year", "last_year")): years.add(v)
    elif isinstance(o, str):
        if "scenarios" in path and (m := re.search(r" \* ([0-9.]+)$", o)): share.append((100 * (float(m.group(1)) - 1), 3)); share.append((100 * float(m.group(1)), 2))          # rain * 1.1 is 10% more rain
        for m in re.finditer(r"(?<![A-Za-z_\d.])\d[\d,]*(?:\.\d+)?(\s*%)?", o):
            v = float(m.group(0).rstrip("% ").replace(",", "").rstrip(".") or 0); share.append((v, 4 if "computed" in path and not re.match(r"\s*[-+−]", o) else False)) if m.group(1) or "computed" in path and re.match(r"\s*(?:个?百分点|(?:percentage )?points?)", o[m.end():]) else plain.append(v)


def _known(fact, where):
    """The numbers a passage may use: a factor's passage those of the factor, a response's passage those of the response."""
    p = where.split("."); scope = [{k: v for k, v in fact.items() if k not in ("responses", "preparation")}]; R = fact["responses"]
    if p[0] == "responses" and len(p) > 1 and p[1] in R:
        r = R[p[1]]; f = p[3] if len(p) > 3 and p[2] == "factors" else None
        if f in r.get("factors", {}): scope += [r["factors"][f], {"contributions_pct": r["contributions_pct"].get(f, {})}, {k: v for k, v in r.items() if k not in ("factors", "contributions_pct", "prediction")}]
        else: scope.append(r)
    else: scope += [R, [{k: v for k, v in q.items() if isinstance(v, (int, float))} for q in fact.get("preparation", [])]]
    plain, share, years = [], [(50.0, True), (95.0, True)], set(); [_values(q, plain, share, years) for q in scope]; return np.array(plain + sorted(years) + [0.0]), np.array(share, float), years


def verify(text, fact):
    """Numbers in the text that are not in the facts (rounded as they are written), and words that claim more than an association."""
    bad = []; names = sorted(set(fact.get("factors", {})) | {r["name"] for r in fact["responses"].values()} | {v.get("label", "") for v in fact.get("factors", {}).values()} | {r.get("label", "") for r in fact["responses"].values()}, key=len, reverse=True)
    def walk(o, where):
        if isinstance(o, dict): [walk(v, f"{where}.{k}".strip(".")) for k, v in o.items()]; return
        if isinstance(o, list): [walk(v, f"{where}[{i}]") for i, v in enumerate(o)]; return
        if where == "title" and str(o) == fact.get("title"): return
        s = raw = re.sub(r"https?://\S+|10\.\d{4,}/\S+", "", str(o)); plain, share, years = _known(fact, where)
        for n in names: s = s.replace(n, " " * len(n)) if n else s
        for m in re.finditer(r"(?<![A-Za-z_\d.])\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?", s):
            w = m.group(0).rstrip(","); v = float(w.replace(",", "")); dec = len(w.split(".")[1]) if "." in w and "e" not in w.lower() else 0; after = s[m.start() + len(w):]
            pc = re.match(r"\s*(?:%|％|percent|个百分点|points|(?:%|％)?\s*(?:to|–|-|至|到)\s*[\d.,]+\s*(?:%|％|percent))", after); times = re.match(r"\s*(万|亿|thousand|million)", after)
            if not pc and dec == 0 and v <= 12: continue
            tol = 0.5 * 10 ** -dec * 1.0001; have = share[:, 0] if pc else plain
            if times: k = {"万": 1e4, "亿": 1e8, "thousand": 1e3, "million": 1e6}[times.group(1)]; v, tol = v * k, tol * k
            elif not pc and dec == 0 and v >= 100 and v % 10 == 0 and v not in years and re.search(r"(?:about|around|nearly|almost|roughly|over|more than|约|近|将近|大约|接近|超过|多达)\s*$", s[: m.start()], re.I): tol = 0.5 * 10 ** (len(w.replace(",", "")) - len(w.replace(",", "").rstrip("0")))          # about 2,600
            near_by = np.abs(np.abs(have) - v) <= tol; kinds = set(share[near_by, 1]) if pc else set()
            if 4.0 in kinds: continue
            if kinds == {2.0}:          # "73.1% of", "to 73.1%"; not "less by 73.1%"
                lead = s[max(0, m.start() - 40): m.start()]; less, more = bool(_FALL.search(lead)), bool(_RISE.search(lead)); of = re.match(r"\s*(?:%|％|percent)\s*(?:of|as)\b", after, re.I) or re.search(r"(?:\b(?:to|at|is|are|only|about|around)|[为是至到的有]|相当于|约)\s*$", lead, re.I)
                if not of or (less and not more and v > 100) or (more and not less and v < 100): bad.append({"where": where, "number": w + "%", "in": raw[max(0, m.start() - 45): m.end() + 30].strip(), "why": "the facts say how many times the level is: this is a share of the level before, not a change by so much"})
                continue
            if kinds == {3.0} and not re.search(r"scenario|chang|\bif\b|\bwith\b|assum|情景|若|如果|假设|假如|变化|当|时|increase|decrease|more|less|增加|减少|\bof\b", s[max(0, m.start() - 60): m.end() + 40], re.I): bad.append({"where": where, "number": w + "%", "in": raw[max(0, m.start() - 45): m.end() + 30].strip(), "why": "this is the change of a factor in a scenario, no result"}); continue
            minus = bool(re.search(r"(?:^|[^A-Za-z0-9_%％.)）])\s*[-−–]$", s[: m.start()])); near = s[max(0, m.start() - 60): m.end() + 40]
            fits = have[np.abs(np.abs(have) - v) <= tol]          # a sign must be that of the fact; a negative value may be told as "0.3 lower"
            up, down = (re.match(r"\s*(?:%|％|percent)?(?:\s*points?)?\s*(?:" + r + ")", after, re.I) if pc else None for r in ("more|higher|greater|larger|above", "fewer|less|rarer|scarcer|lower(?!\\s+(?:bound|limit|end))|smaller|below")); lead_ = s[max(0, m.start() - 6): m.start()] if pc else ""
            up, down = up or re.search(r"(?<![最很较更不])(?:高|多|增加|增大|上升)(?:了|出|约)?\s*$", lead_), down or re.search(r"(?<![最很较更不至])(?:低|少|减少|减小|下降|降低)(?:了|约)?\s*$", lead_)
            told = fits if not (pc and (up or down)) else share[near_by & ((share[:, 1] == 0) | (share[:, 1] == 3)), 0]
            if len(fits) and pc and ((down and not (told < 0).any()) or (up and not (told > 0).any())): bad.append({"where": where, "number": w + "%", "in": raw[max(0, m.start() - 45): m.end() + 30].strip(), "why": "no fact says so much more or less in this direction"}); continue
            if len(fits) and pc and not (up or down) and not len(share[(np.abs(np.abs(have) - v) <= tol) & (share[:, 1] == 1)]):          # only a change fits: do the words beside it go the same way?
                parts_ = re.split(r"[,;:.]\s|[。，；]", s[max(0, m.start() - 40): m.start()]); near_ = parts_[-1] + " # " + re.split(r"[,;:.。，；：）)]", after[:24])[0]; less, more = bool(_FALL.search(near_)), bool(_RISE.search(near_))
                last = re.search(r"([A-Za-z]+|[\u4e00-\u9fff]{1,4})\s*(?:by|about|around|only|\s|了|约|仅)*$", parts_[-1], re.I)
                if less and more and last and bool(_FALL.search(last.group(0))) != bool(_RISE.search(last.group(0))): less, more = bool(_FALL.search(last.group(0))), bool(_RISE.search(last.group(0)))          # "with more rain the rate falls by"
                if last and re.match(r"chang|.*变化", last.group(1), re.I): less = more = False
                if not (less or more) and len(parts_) > 1 and re.search(r"[，,]\s*[^。；]{0,12}$", s[: m.start()]) and not re.search(r"[；;。]", s[max(0, m.start() - 12): m.start()]): less, more = bool(_FALL.search(parts_[-2])), bool(_RISE.search(parts_[-2]))          # "falls clearly, by 71%"
                if (less and not more and not (fits < 0).any()) or (more and not less and not minus and not (fits > 0).any()): bad.append({"where": where, "number": w + "%", "in": raw[max(0, m.start() - 45): m.end() + 30].strip(), "why": "the direction is the other way round in the facts"}); continue
            if not len(fits) or (minus and not (fits < 0).any()) or (not minus and v > tol and (fits < 0).all() and not (re.search(r"chang|变化", near, re.I) or _LESS.search(near) or _FALL.search(near))): bad.append({"where": where, "number": w + ("%" if pc else ""), "in": raw[max(0, m.start() - 45): m.end() + 30].strip()})
        for q, w in CLAIMS:
            for m in re.finditer(q, s, re.I):
                if re.search(r"(?:\b(?:not|no|never|nor|cannot|without)\b|n't\b)[^.;,]{0,30}$|(?:不|并非|没有|未|无法|而非)[^。；，]{0,14}$", s[: m.start()], re.I): continue          # "this does not prove"
                bad.append({"where": where, "word": m.group(0), "in": raw[max(0, m.start() - 45): m.end() + 30].strip()})
    walk(text, ""); return bad


def _n(v, d=3):
    if v is None: return "–"
    s = f"{float(v):.{d}g}"; s = f"{float(v):,.0f}" if abs(float(v)) >= 1000 else f"{Decimal(s):f}" if "e" in s else s; return s.replace("-", "−")


def _cap(t):
    return t[:1].upper() + t[1:]


def _per(p):
    q = p.get("per_km2") or 1
    return "km²" if q == 1 else f"{q:,} km²"


def _span(p, zh):
    y = sorted(int(v) for v in p["mean_by_year"]); return f"{y[0]}–{y[-1]}" if len(y) > 1 else str(y[0])


def _rows_text(F, zh):
    """How many rows went into the model: one number, or one per response when they differ."""
    n = {r["label"]: (r["rows_in_model"], tuple(r.get("years") or ())) for r in F["responses"].values()}; R = list(n.values())
    yr = lambda y: "" if not y else f"，{y[0]}–{y[1]} 年" if zh else f" from {y[0]} to {y[1]}"
    drew = next((r["zeros_drawn_at_random"] for r in F["responses"].values() if r.get("zeros_drawn_at_random")), None)
    if len(set(R)) == 1: return (f"{R[0][0]:,} 行" if zh else f"{R[0][0]:,} rows") + yr(R[0][1]) + ((f"（其中 {drew:,} 行是随机抽取的、没有事件的地点）" if zh else f" ({drew:,} of them places without an event, drawn at random)") if drew else "")
    return "；".join(f"{k} {v:,} 行{yr(y)}" for k, (v, y) in n.items()) if zh else ", ".join(f"{v:,} rows for {k}{yr(y)}" for k, (v, y) in n.items())


def _cells_text(F, zh):
    n = {r["label"]: r["prediction"]["cells_with_value"] for r in F["responses"].values() if r.get("prediction")}
    if len(set(n.values())) == 1: return f"{next(iter(n.values())):,}"
    return "、".join(f"{v:,}（{k}）" for k, v in n.items()) if zh else ", ".join(f"{v:,} ({k})" for k, v in n.items())


def auto_text(F, zh):
    """A plain account of the facts, for a report without a text of its own and as the starting point of one."""
    T = {"title": F["title"], "summary": [], "responses": {}}; lab = lambda f: F["factors"].get(f, {}).get("label", f)
    word = {"occurrence": ("whether an event occurs", "是否发生"), "count": ("how many events occur", "发生多少"), "proportion": ("how large the affected share is", "受影响的比例多大"), "positive": ("how large an event is", "一次事件规模多大")}
    for k, r in F["responses"].items():
        kind = r["type"]; c = r["contributions_pct"]; o = r["order_of_factors"]; top = o[0]; p = r.get("prediction") or {}; res = c.get("Residual"); say = {}; T["responses"][k] = say; L = r["label"]
        w = word[kind][1 if zh else 0]; mixed = [lab(f) for f in o[:4] if r["factors"].get(f, {}).get("no_common_direction")]; mixed = "" if not mixed else f"。其中{'、'.join(mixed)}的方向因地而异" if zh else f". The direction of {' and '.join(mixed)} changes from place to place"
        if zh:
            lead = f"对“{L}”（{w}），贡献最大的是{lab(top)}，占 {_n(c[top]['mean'])}%（95% 可信区间 {_n(c[top]['lo'])}%–{_n(c[top]['hi'])}%）" + ("；其次是" + "、".join(f"{lab(f)} {_n(c[f]['mean'])}%" for f in o[1:4]) if len(o) > 1 else "") + mixed
            say["contributions"] = lead + (f"。因子没有解释的部分占 {_n(res['mean'])}%。" if res else "。") + "".join(f"{lab(f)}的贡献中，{_n(c[f]['space'])} 个百分点来自空间差异，{_n(c[f]['time'])} 个百分点来自年际变化。" for f in o if "time" in c[f])
        else:
            lead = f"For {L} ({w}), {lab(top)} contributes most: {_n(c[top]['mean'])}% (95% credible interval {_n(c[top]['lo'])}% to {_n(c[top]['hi'])}%)" + ("; next " + ", ".join(f"{lab(f)} {_n(c[f]['mean'])}%" for f in o[1:4]) if len(o) > 1 else "") + mixed
            say["contributions"] = lead + (f". The factors leave {_n(res['mean'])}% unexplained. " if res else ". ") + " ".join(f"Of the contribution of {lab(f)}, {_n(c[f]['space'])} points come through space and {_n(c[f]['time'])} points through the years." for f in o if "time" in c[f])
        say["factors"] = {}
        for f in o:
            e = r["factors"].get(f, {});
            if "coefficient" not in e: continue
            q, u = e["coefficient"], F["factors"][f]["unit"]; m = e.get("times_per_sd"); sd = f"{_n(e['sd'])}{('' if u[0] in '°%' else ' ') + u if u else ''}"; what = {"occurrence": ("the event rate", "事件发生率"), "count": ("the event rate", "事件发生率"), "positive": ("the expected size", "期望规模")}.get(kind, ("", ""))
            w_ = e["positive_at_pct_of_places"]; hi, lo = "、".join(str(v["place"]) for v in e.get("most_positive", []) if w_ >= 5), "、".join(str(v["place"]) for v in e.get("most_negative", []) if w_ <= 95); pp = e.get("change_of_the_share_per_sd_pct_points")
            if zh:
                w = e["positive_at_pct_of_places"]; s = (f"{lab(f)}在所有观测地点都与“{L}”正相关" if w == 100 else f"{lab(f)}在所有观测地点都与“{L}”负相关" if w == 0 else f"{lab(f)}在 {_n(100 - w)}% 的观测地点与“{L}”负相关，其余为正相关" if w < 50 else f"{lab(f)}在 {_n(w)}% 的观测地点与“{L}”正相关，其余为负相关") + f"；系数中位数 {_n(q['median'])}，范围 {_n(q['min'])} 到 {_n(q['max'])}。" + (f"按中位数，{lab(f)}每高一个标准差（{sd}），{what[1]}是原来的 {_n(m['median'])} 倍。" if m else f"按全部观测平均，{lab(f)}每高一个标准差（{sd}），比例{'高' if pp > 0 else '低'} {_n(abs(pp))} 个百分点。" if pp else "") + (f"正向作用最强的地点：{hi}。" if hi else "") + (f"负向作用最强的地点：{lo}。" if lo else "")
            else:
                w = e["positive_at_pct_of_places"]; s = (f"{lab(f)} goes with more of {L} at every place" if w == 100 else f"{lab(f)} goes with less of {L} at every place" if w == 0 else f"{lab(f)} goes with less of {L} at {_n(100 - w)}% of the places and with more at the others" if w < 50 else f"{lab(f)} goes with more of {L} at {_n(w)}% of the places and with less at the others") + f"; the median coefficient is {_n(q['median'])} (from {_n(q['min'])} to {_n(q['max'])}). " + (f"At the median, one standard deviation more ({sd}) goes with {_n(m['median'])} times {what[0]}. " if m else f"Averaged over the observations, one standard deviation more ({sd}) goes with a share that is {_n(abs(pp))} points {'higher' if pp > 0 else 'lower'}. " if pp else "") + (f"The effect is most positive at {hi.replace('、', ', ')}. " if hi else "") + (f"It is most negative at {lo.replace('、', ', ')}." if lo else "")
            if e.get("differs_between_places_by_less_than_its_uncertainty"): s = s.rstrip() + ("各地系数的差别小于系数本身的不确定性：数据没有显示这一作用因地而异。" if zh else " The coefficients of the places differ by less than their uncertainty: the data do not show that this effect changes from place to place. ")
            elif e.get("no_common_direction"): s = s.rstrip() + ("方向因地而异，没有全区一致的“越高越多”或“越高越少”；这一贡献里可能有数据未包含的本地条件。" if zh else " The direction changes from place to place, so there is no common \"the higher, the more\"; part of this contribution may stand for local conditions that are not among the factors. ")
            if "year_highest" in e:
                a, b = e["year_highest"], e["year_lowest"]; s += (f"逐年看，这一作用在 {a['year']} 年比多年平均高 {_n(a['deviation'])}，在 {b['year']} 年低 {_n(abs(b['deviation']))}。" if zh else f" Over the years, the effect was {_n(a['deviation'])} above its long-term level in {a['year']} and {_n(abs(b['deviation']))} below it in {b['year']}.")
            b = e.get("between_years_of_one_place")
            if b: s += (f"在同一地点内部比较，{_n(b['same_direction_as_the_coefficient_at_pct_of_places'])}% 的地点{'有事件的年份' if kind == 'occurrence' else '事件多于本地平均的年份' if kind == 'count' else '高于本地平均的年份'}与其他年份的差别和系数方向一致。" if zh else f" Between the years of one place, the difference between {'years with and without events' if kind == 'occurrence' else 'years with more events than the place has on average and its other years' if kind == 'count' else 'years above the average of the place and its other years'} has the direction of the coefficient at {_n(b['same_direction_as_the_coefficient_at_pct_of_places'])}% of the places.")
            say["factors"][f] = _cap(s.strip()) if not zh and lab(f) != f else s.strip()
        if p:
            hp = p.get("highest_places") or []; names = [str(q["place"]) for q in hp[:5]]; pc = kind == "occurrence" or kind == "proportion"; dr = bool(r.get("zeros_drawn_at_random")); v = lambda a: f"{_n(100 * a)}%" if pc and not dr else _n(a); yr = p.get("year_saved"); fifth = p.get("events_in_the_highest_fifth_pct")
            unit = ((f"面积 {_n(p['area_km2'])} km² 上至少发生一次的概率" if p.get("area_km2") else "每个观测单元上至少发生一次的概率") if zh else (f"the probability of at least one event on {_n(p['area_km2'])} km²" if p.get("area_km2") else "the probability of at least one event in one observation unit")) if kind == "occurrence" else {"count": (f"每 {_per(p)} 的预期次数" if p.get("area_km2") else "每个观测单元的预期次数") if zh else (f"the expected number per {_per(p)}" if p.get("area_km2") else "the expected number per observation unit"), "proportion": "预期比例" if zh else "the expected share", "positive": "单次事件的预期规模" if zh else "the expected size of an event"}[kind]
            if dr: unit = "易发程度（0 到 1）" if zh else "the susceptibility, from 0 to 1,"
            if zh: say["prediction"] = f"在 {p['cells_with_value']:,} 个栅格上预测了“{L}”" + (f"（{yr} 年）" if yr else "") + f"：{unit}，平均 {v(p['mean'])}，最高 {v(p['max'])}。" + (f"预期最高的十分之一栅格集中了 {_n(p['top_tenth_of_cells_holds_pct_of_expected_events'])}% 的预期事件。" if p.get("top_tenth_of_cells_holds_pct_of_expected_events") and not dr else "") + ("没有事件的行是随机抽取的地点，所以这个数用来给各地排序；它的高低随抽取的点数而变，不是每年的发生概率。" if dr else "") + (f"预测最高的五分之一面积包含了已记录事件的 {_n(fifth)}%（这些事件参与了拟合）。" if fifth is not None else "") + ((f"按预测的 {_span(p, zh)} 年平均，水平最高的地点依次是{'、'.join(names)}" if p.get("mean_by_year") else f"平均水平最高的地点依次是{'、'.join(names)}") + (f"；{yr} 年当年最高的是{'、'.join(str(q['place']) for q in p.get('highest_places_in_year_saved', [])[:3])}" if p.get("mean_by_year") else "") + "。" if names else "") + (f"各年平均值在 {p['year_highest']} 年最高、{p['year_lowest']} 年最低。" if p.get("year_highest") else "")
            else: say["prediction"] = f"{L} was predicted on {p['cells_with_value']:,} grid cells" + (f" for {yr}" if yr else "") + f": {unit} is {v(p['mean'])} on average and {v(p['max'])} at the highest cell. " + (f"The tenth of the cells with the highest expectation holds {_n(p['top_tenth_of_cells_holds_pct_of_expected_events'])}% of the expected events. " if p.get("top_tenth_of_cells_holds_pct_of_expected_events") and not dr else "") + ("The rows without an event are places drawn at random, so this number ranks places; its level depends on how many were drawn and is no yearly probability. " if dr else "") + (f"The fifth of the area with the highest prediction holds {_n(fifth)}% of the recorded events, which took part in the fit. " if fifth is not None else "") + ((f"Averaged over the predicted years ({_span(p, zh)}), the places with the highest prediction are {', '.join(names)}" + f"; in {yr} alone, {', '.join(str(q['place']) for q in p.get('highest_places_in_year_saved', [])[:3])}. " if p.get("mean_by_year") else f"The places with the highest prediction are {', '.join(names)}. ") if names else "") + (f"The yearly mean is highest in {p['year_highest']} and lowest in {p['year_lowest']}." if p.get("year_highest") else "")
        u_ = r.get("units_as_a_whole")
        if u_ and p.get("area_km2"): say["units"] = (f"以上是单位面积的水平。按整个{F['unit_name'] if F['unit_name'] != 'place' else '单元'}计，{'预期有事件的年数' if kind == 'occurrence' and 'years' in u_[0] else '预期次数' if kind == 'count' else '发生概率'}最高的是{'、'.join(str(q['place']) for q in u_[:5])}（面积大的单元本来就更容易有事件）。" if zh else f"This is the level per area. Taken as whole units, the most events are expected in {', '.join(str(q['place']) for q in u_[:5])}, where size counts too.")
        w_ = r.get("year_fitted_worst")
        if w_: say["years"] = (f"逐年看，{w_['year']} 年拟合得最不够：实际{'有事件的单元 ' if kind == 'occurrence' else ' '}{w_['observed']} {'个' if kind == 'occurrence' else '次'}，模型给出 {_n(w_['fitted'])} {'个' if kind == 'occurrence' else '次'}。这类年份里可能有因子之外的原因。" if zh else f"By year, the fit is furthest off in {w_['year']}: {w_['observed']} {'units with an event' if kind == 'occurrence' else 'events'} observed, {_n(w_['fitted'])} fitted. Something beyond the factors may be at work in such years.")
        if not zh and p and L != r["name"]: say["prediction"] = _cap(say["prediction"])
        val = (F.get("validation") or {}).get("responses", {}).get(k); blocks_ = (F.get("validation") or {}).get("by") == "block"; way = ("（整片方块留出）" if zh else ", whole blocks of the region left out,") if blocks_ else ""
        if val:
            if kind == "occurrence": say["validation"] = (f"用没有参与拟合的 {val['rows_scored']:,} 行检验{way}：AUC 为 {_n(val['auc'])}（{'0.5 为随机猜测' if val['auc_of_the_area_alone'] == 0.5 else '只看面积为 ' + _n(val['auc_of_the_area_alone'])}），Brier 得分 {_n(val['brier'])}（所有地方用同一发生率为 {_n(val['brier_of_one_rate_for_all'])}，越小越好）；预测 {_n(val['expected_events'])} 次，实际 {val['observed_events']} 次。" if zh else f"On {val['rows_scored']:,} rows that took no part in the fit{way or ','} the AUC is {_n(val['auc'])} ({'0.5 is guessing' if val['auc_of_the_area_alone'] == 0.5 else _n(val['auc_of_the_area_alone']) + ' from the area alone'}) and the Brier score {_n(val['brier'])} ({_n(val['brier_of_one_rate_for_all'])} with one rate everywhere; smaller is better); {_n(val['expected_events'])} events were expected and {val['observed_events']} observed.")
            else: say["validation"] = (f"用没有参与拟合的 {val['rows_scored']:,} 行检验{way}：预测与实际的秩相关为 {_n(val['rank_correlation'])}，平均绝对误差 {_n(val['mean_absolute_error'])}（所有地方用同一平均水平为 {_n(val['mean_absolute_error_of_one_rate_for_all'])}）。" if zh else f"On {val['rows_scored']:,} rows that took no part in the fit{way or ','} the rank correlation between predicted and observed is {_n(val['rank_correlation'])} and the mean absolute error {_n(val['mean_absolute_error'])} ({_n(val['mean_absolute_error_of_one_rate_for_all'])} with one level everywhere).")
        for o_ in [q for q in F.get("more_validations", []) if val and k in q["responses"]]:
            q, by = o_["responses"][k], o_.get("by"); how = {"block": ("With whole blocks of the region left out, far from the data that remain", "把整片方块留出、离其余数据较远时"), "row": ("With single rows left out", "只留出单行时"), "place": ("With whole places left out", "把整个地点留出时")}.get(by, ("On other data left out", "另一批留出数据上"))
            say["validation"] += (f"{how[1]}，" + (f"AUC 为 {_n(q['auc'])}，Brier 得分 {_n(q['brier'])}" if kind == "occurrence" else f"秩相关为 {_n(q['rank_correlation'])}，平均绝对误差 {_n(q['mean_absolute_error'])}") + f"（{q['rows_scored']:,} 行）。" if zh else f" {how[0]}, " + (f"the AUC is {_n(q['auc'])} and the Brier score {_n(q['brier'])}" if kind == "occurrence" else f"the rank correlation is {_n(q['rank_correlation'])} and the mean absolute error {_n(q['mean_absolute_error'])}") + f" ({q['rows_scored']:,} rows).")
        if val and val.get("rows_not_scored"): say["validation"] += (f"另有 {val['rows_not_scored']} 行无法评分（{'、'.join(val['places_not_scored'][:6])}）：在其余观测的范围之外，或缺少因子、面积。" if zh else f" {val['rows_not_scored']} more rows could not be scored ({', '.join(val['places_not_scored'][:6])}): they lie outside the area of the remaining observations, or lack a factor or an area.")
        T["summary"].append(lead + ("。" if zh else "."))
        if p and names: T["summary"].append((f"“{L}”预测水平最高的地点：{'、'.join(names[:3])}。" if zh else f"The predicted level of {L} is highest around {', '.join(names[:3])}."))
        if val and kind == "occurrence": T["summary"].append(f"在未参与拟合的数据上{way} AUC 为 {_n(val['auc'])}。" if zh else f"On data left out of the fit{' (whole blocks of the region)' if blocks_ else ''} the AUC is {_n(val['auc'])}.")
    first = next(iter(F["responses"].values())); st = "years" in first; n = len(F["factors"]); fl = ("、" if zh else ", ").join(lab(f) for f in F["factors"]); rl = ("、" if zh else ", ").join(f"{r['label']}（{word[r['type']][1]}）" if zh else f"{r['label']} ({word[r['type']][0]})" for r in F["responses"].values()); ar = next((r["prediction"]["area_km2"] for r in F["responses"].values() if (r.get("prediction") or {}).get("area_km2")), None)
    rows = _rows_text(F, zh); pg = next((r["prediction"] for r in F["responses"].values() if r.get("prediction")), None)
    T["methods"] = (f"本研究用 FRESH {F['program_version']}（{F['model']}）分析{rl}。进入模型的观测：{rows}；影响因子 {n} 个：{fl}，均按观测标准化为均值 0、标准差 1。每个因子的系数是一张空间上连续变化的曲面" + ("，部分因子另有逐年偏差" if any("year_highest" in e for r in F["responses"].values() for e in r["factors"].values()) else "") + "；因子的贡献按其局部作用的幅度占总幅度的百分比计算，并给出 50% 与 95% 可信区间。" + (f"预测在 {_cells_text(F, zh)} 个栅格上逐格给出。" if pg else "")) if zh else (
        f"We analyzed {rl} with FRESH {F['program_version']} ({F['model']}). The observations in the model are {rows}; the {n} influencing factors, {fl}, were standardized over the observations to mean 0 and standard deviation 1. The coefficient of every factor is a surface that varies continuously in space" + (", with year deviations for the factors named below" if any("year_highest" in e for r in F["responses"].values() for e in r["factors"].values()) else "") + ". The contribution of a factor is the amplitude of its local effect as a percentage of the sum of all amplitudes, with 50% and 95% credible intervals." + (f" The hazard was predicted on {_cells_text(F, zh)} grid cells." if pg else ""))
    return T


# ---- figures and the page ---------------------------------------------------------------------------------------------
INK, TEAL, WINE, PALE = "#1B2A41", "#1B7F73", "#8E1B5A", "#C9D1DC"


def _picture(ax, c, v, cmap, lo, hi):
    """Values of grid cells: an image when the cells are a regular grid, points otherwise. Returns what a color bar needs."""
    lonlat = c["x"].abs().max() <= 180 and c["y"].abs().max() <= 90 and np.ptp(c["x"]) < 60
    asp = 1 / math.cos(math.radians(float(c["y"].mean()))) if lonlat else 1
    step = [float(np.median(np.diff(np.unique(c[a].round(7))))) if c[a].nunique() > 1 else 0 for a in ("x", "y")]
    if min(step) > 0:
        j, i = (c["x"] - c["x"].min()) / step[0], (c["y"] - c["y"].min()) / step[1]
        if max(np.abs(j - j.round()).max(), np.abs(i - i.round()).max()) < 0.05 and (j.max() + 1) * (i.max() + 1) < 4e7:
            a = np.full((int(i.max().round()) + 1, int(j.max().round()) + 1), np.nan)
            a[i.round().astype(int), j.round().astype(int)] = v
            box = (c["x"].min() - step[0] / 2, c["x"].max() + step[0] / 2, c["y"].min() - step[1] / 2, c["y"].max() + step[1] / 2)
            im = ax.imshow(a, origin="lower", extent=box, cmap=cmap, vmin=lo, vmax=hi, interpolation="nearest", aspect=asp)
            return im
    im = ax.scatter(c["x"], c["y"], c=v, s=max(2, 9000 / len(c)), marker="s", cmap=cmap, vmin=lo, vmax=hi, lw=0, rasterized=True)
    ax.set_aspect(asp)
    return im


def figures(run, F, dirs, zh, z):
    """Every figure of the report, drawn from the tables FRESH saved, with words in the language of the report."""
    import logging

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, ListedColormap
    from matplotlib.ticker import MaxNLocator

    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    fonts = ["Microsoft YaHei", "Segoe UI", "PingFang SC", "Noto Sans CJK SC", "DejaVu Sans"]
    plt.rcParams.update({"font.family": fonts if zh else ["Segoe UI", "Arial", *fonts], "axes.edgecolor": PALE, "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK, "ytick.color": INK,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.unicode_minus": False, "font.size": 10})
    L = lambda en, cn: cn if zh else en
    lab = lambda f: F["factors"].get(f, {}).get("label", f)
    blue = LinearSegmentedColormap.from_list("hazard", ["#F3F2EF", "#BDD7EA", "#5E9BC4", "#0B5E91", "#06304F"])
    two = LinearSegmentedColormap.from_list("effect", ["#0B4A78", "#4F93BF", "#C9DCE8", "#F5F3F1", "#F1C9D6", "#CF5F88", "#8E1B5A"])
    made, folder = {}, run / "report-figures"
    folder.mkdir(exist_ok=True)

    def keep(fig, name):
        f = folder / f"{name}.png"
        fig.savefig(f, facecolor="white")
        plt.close(fig)
        made[name] = f

    for k, r in F["responses"].items():
        # contributions
        C = r["contributions_pct"]
        names = list(C)[::-1]
        fig, ax = plt.subplots(figsize=(7.4, 0.42 * len(names) + 1.0), dpi=170)
        split = any("time" in C[f] for f in names)
        for i, f in enumerate(names):
            e = C[f]
            if "time" in e:
                ax.barh(i, e["space"], color="#0B5E91", height=0.58)
                ax.barh(i, e["mean"] - e["space"], left=e["space"], color="#8169B5", height=0.58)
            else:
                ax.barh(i, e["mean"], color=PALE if f == "Residual" else "#0B5E91", height=0.58)
            ax.plot([e["lo"], e["hi"]], [i, i], color=INK, lw=1)
            ax.plot([e["lo50"], e["hi50"]], [i, i], color=INK, lw=3)
            ax.text(e["hi"], i, f"  {e['mean']:.1f}%", va="center", fontsize=9.5)
        ax.set_yticks(range(len(names)), [L("Not explained", "未解释的部分") if f == "Residual" else lab(f) for f in names])
        ax.set_xlabel(L("contribution (%)", "贡献（%）"))
        ax.set_xlim(0, max(e["hi"] for e in C.values()) * 1.14)
        ax.tick_params(axis="y", length=0)
        if split:
            h = [plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#0B5E91", "#8169B5")]
            ax.legend(h, [L("through space", "来自空间差异"), L("through the years", "来自年际变化")], frameon=False, ncols=2, loc="lower right", bbox_to_anchor=(1, 1), fontsize=9)
        fig.tight_layout()
        keep(fig, f"{k}-contributions")
        # year deviations, with both credible intervals
        dv = Path(z) / "tables" / k / "deviations_by_year.csv"
        for n, (f, q) in enumerate(_csv(dv).groupby("factor") if dv.exists() else []):
            q = q.sort_values("year")
            fig, ax = plt.subplots(figsize=(8.2, 2.9), dpi=170)
            ax.axhline(0, color=PALE, lw=1)
            ax.fill_between(q["year"], q["lo"], q["hi"], color=WINE, alpha=0.13, lw=0, label="95%")
            ax.fill_between(q["year"], q["lo50"], q["hi50"], color=WINE, alpha=0.30, lw=0, label="50%")
            ax.plot(q["year"], q["mean"], color=WINE, lw=1.8, marker="o", ms=3)
            ax.set_ylabel(L("deviation of the coefficient", "系数的逐年偏差"))
            ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=12))
            ax.legend(frameon=False, ncols=2, loc="lower right", bbox_to_anchor=(1, 1), title=L("credible interval", "可信区间"), fontsize=9, title_fontsize=9)
            fig.tight_layout()
            keep(fig, f"{k}-deviation-{n}")
            made[f"{k}-dev-{f}"] = made[f"{k}-deviation-{n}"]
        # coefficients, every factor with its own scale
        gf = Path(z) / "tables" / k / "grid.csv"
        if gf.exists():
            G = _csv(gf)
            order = [f for f in r["order_of_factors"] if f"coefficient_{f}" in G.columns]
            c = G[G[[f"coefficient_{f}" for f in order]].notna().all(axis=1)].reset_index(drop=True) if order else G.iloc[:0]
            if len(c):
                nc = min(3, len(order))
                nr = math.ceil(len(order) / nc)
                shape = np.ptp(c["y"]) / max(np.ptp(c["x"]), 1e-9) / (math.cos(math.radians(float(c["y"].mean()))) if c["x"].abs().max() <= 180 else 1)
                w = 9.6 / nc
                fig, axs = plt.subplots(nr, nc, figsize=(9.6, nr * (min(w * shape, 6.5) + 0.85)), dpi=170, squeeze=False, layout="constrained")
                for ax, f in zip(axs.ravel(), order + [None] * (nr * nc - len(order))):
                    ax.set_axis_off()
                    if f is None:
                        continue
                    v = c[f"coefficient_{f}"].to_numpy(float)
                    m = float(np.nanpercentile(np.abs(v), 99)) or 1
                    im = _picture(ax, c, v, two, -m, m)
                    ax.set_title(lab(f), fontsize=10.5, loc="left")
                    cb = fig.colorbar(im, ax=ax, orientation="horizontal", shrink=0.72, aspect=24, pad=0.02, extend="both")
                    cb.outline.set_visible(False)
                    cb.ax.tick_params(labelsize=8, length=2)
                    cb.locator = MaxNLocator(5)
                    cb.update_ticks()
                keep(fig, f"{k}-coefficients")
        # the prediction
        p, D = r.get("prediction") or {}, dirs.get(k)
        if not D:
            continue
        dr = bool(r.get("zeros_drawn_at_random"))
        pc = r["type"] in ("occurrence", "proportion") and not dr
        m = 100 if pc else D.get("per", 1)
        what = L("susceptibility (0 to 1)", "易发程度（0 到 1）") if dr else L("prediction", "预测") + (" (%)" if pc else L(f" (per {_per(p)})", f"（每 {_per(p)}）") if r["type"] == "count" and p.get("area_km2") else "")
        c, ys = D["cells"], sorted(D["pred"])
        every = np.concatenate([D["pred"][q] for q in ys])
        top = float(np.nanpercentile(every, 98)) * m or 1
        now = D["pred"][D["saved"]] * m
        t1 = float(np.nanpercentile(now, 98)) or 1
        shape = np.ptp(c["y"]) / max(np.ptp(c["x"]), 1e-9) / (math.cos(math.radians(float(c["y"].mean()))) if c["x"].abs().max() <= 180 else 1)
        fig, ax = plt.subplots(figsize=(8.0, min(max(8.0 * shape * 0.86, 2.6), 10)), dpi=170, layout="constrained")
        im = _picture(ax, c, now, blue, 0, t1)
        ax.tick_params(length=2, labelsize=8)
        import matplotlib.patheffects as pe

        seen = []
        for q in p.get("highest_places_in_year_saved") or []:                    # names of the places, where they do not cover one another
            if all(abs(q["x"] - a) > 0.09 * np.ptp(c["x"]) or abs(q["y"] - b) > 0.045 * np.ptp(c["y"]) for a, b in seen):
                seen.append((q["x"], q["y"]))
                ax.plot(q["x"], q["y"], "o", ms=3, color=WINE)
                ax.annotate(str(q["place"]), (q["x"], q["y"]), xytext=(4, 3), textcoords="offset points", fontsize=8.5, path_effects=[pe.withStroke(linewidth=2.4, foreground="white")])
        cb = fig.colorbar(im, ax=ax, shrink=0.7, aspect=26, pad=0.015, extend="max")
        cb.outline.set_visible(False)
        cb.set_label(what)
        keep(fig, f"{k}-prediction")
        p["places_named_on_the_map"] = len(seen)
        if "fifth" in D:                                                         # five classes of equal area, with the events on them
            five = ListedColormap(["#F1F3F5", "#CFE0EA", "#94BED6", "#3F86B0", "#0B3C5D"])
            fig, ax = plt.subplots(figsize=(8.0, min(max(8.0 * shape * 0.86, 2.6), 10)), dpi=170, layout="constrained")
            im = _picture(ax, c, D["fifth"], five, -0.5, 4.5)
            ax.scatter(*D["events"], s=9 if len(D["events"][0]) < 1500 else 4, c=WINE, edgecolors="white", linewidths=0.35, zorder=4)
            ax.tick_params(length=2, labelsize=8)
            cb = fig.colorbar(im, ax=ax, shrink=0.6, aspect=22, pad=0.015, ticks=range(5))
            cb.outline.set_visible(False)
            cb.ax.set_yticklabels([L("lowest fifth", "最低"), L("second", "较低"), L("third", "中等"), L("fourth", "较高"), L("highest fifth", "最高")])
            keep(fig, f"{k}-events")
        if len(ys) > 1:
            pick = sorted({ys[0], ys[-1], p["year_highest"], p["year_lowest"], *[ys[int(q)] for q in np.linspace(0, len(ys) - 1, 6)]})
            must = {p["year_highest"], p["year_lowest"], ys[0], ys[-1]}
            while len(pick) > 6:
                pick.remove(next(q for q in pick[len(pick) // 2:] + pick if q not in must))
            nc, nr = 3, math.ceil(len(pick) / 3)
            fig, axs = plt.subplots(nr, nc, figsize=(9.6, nr * (3.1 * shape + 0.35)), dpi=170, squeeze=False, layout="constrained")
            for ax, q in zip(axs.ravel(), pick + [None] * (nr * nc - len(pick))):
                ax.set_axis_off()
                if q is not None:
                    im = _picture(ax, c, D["pred"][q] * m, blue, 0, top)
                    ax.set_title(str(q), fontsize=10.5, loc="left")
            cb = fig.colorbar(im, ax=axs, shrink=0.7, aspect=28, pad=0.01, extend="max")
            cb.outline.set_visible(False)
            cb.set_label(what)
            keep(fig, f"{k}-maps")
        E = r.get("events_by_year")
        if E:
            y = [int(q) for q in E]
            fig, ax = plt.subplots(figsize=(8.2, 2.9), dpi=170)
            ax.bar(y, [q["observed"] for q in E.values()], color=PALE, width=0.66, label=L("observed", "实际"))
            ax.plot(y, [q["fitted"] for q in E.values()], color=TEAL, lw=2, marker="o", ms=3.5, label=L("fitted", "模型拟合"))
            ax.set_ylabel(L("units with an event", "有事件的单元数") if r["type"] == "occurrence" else L("events", "次数"))
            ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=12))
            ax.legend(frameon=False, ncols=2, loc="lower right", bbox_to_anchor=(1, 1), fontsize=9)
            fig.tight_layout()
            keep(fig, f"{k}-years")
    return made


# the steps freshkit writes down, in Chinese
STEPS = [(r"read the map (.+)", r"读入地图 \1"), (r"read (.+), sheet (.+)", r"读入 \1，工作表 \2"), (r"read (.+)", r"读入 \1"), (r"'(.+)' read as numbers", r"“\1”转为数值"), (r"'(.+)' turned into decimal degrees", r"“\1”换算为十进制度"),
         (r"'(.+)' and '(.+)' were exchanged and are put right", r"“\1”与“\2”原先写反，已对调"), (r"columns renamed", "列改名"), (r"left out: the row of totals|left out: rows of totals", "去掉合计行"), (r"left out: repeated rows of (.+)", r"去掉重复记录（按 \1）"), (r"left out: repeated rows", "去掉重复行"),
         (r"left out: (.+)", r"去掉：\1"), (r"year taken from '(.+)'", r"从“\1”取年份"), (r"one column per year turned into one row per year", "一年一列改为一年一行"), (r"matched '(.+)' to '(.+)'", r"“\1”与“\2”匹配"), (r"area and an inside point of every unit", "计算每个单元的面积和内部点"),
         (r"events counted in the units they name", "按所在单元统计事件"), (r"events counted in the units", "统计每个单元内的事件"), (r"'(.+)': mean of the raster of every year over the units", r"“\1”：逐年栅格在单元内的平均"), (r"'(.+)': mean of the raster of every year over the grid cells", r"“\1”：逐年栅格在格子内的平均"),
         (r"(.+) band (\d+) summarized over the units \(share of class (.+)\)", r"\1 第 \2 波段：类别 \3 在单元内的占比"), (r"(.+) band (\d+) summarized over the units \((.+)\)", r"\1 第 \2 波段汇总到单元（\3）"), (r"(.+) band (\d+) averaged over the cells", r"\1 第 \2 波段平均到格子"), (r"(.+) band (\d+) read at the points", r"\1 第 \2 波段在点上取值"), (r"distance to the nearest feature", "计算到最近要素的距离"), (r"distance to the nearest feature of (.+)", r"计算到最近要素的距离（\1）"), (r"slope and relief from (.+) and (\d+) more", r"由 \1 及另外 \2 幅计算坡度和起伏度"), (r"slope and relief from (.+)", r"由 \1 计算坡度和起伏度"), (r"(.+) band (\d+) averaged over the cells \(share of class (.+)\)", r"\1 第 \2 波段：类别 \3 在格子中的占比"),
         (r"grid laid over the area", "在研究区铺设栅格"), (r"places repeated for every year", "把地点扩展到每一年"), (r"random places without an event", "随机抽取没有事件的地点"), (r"(.+): value of the grid cell the point lies in", r"\1：取点所在格子的值"), (r"wrote (.+)", r"写出 \1")]
KEYS = {"rows": "行数", "columns": "列", "encoding": "编码", "header_row": "表头所在行", "cleaned": "清理", "not_numbers": "非数值", "shapes": "图形数", "crs": "坐标系", "repaired": "修复", "made_missing": "记为缺失", "examples": "例", "not_understood": "未能识别", "names": "名称", "kept": "保留", "without_a_year": "无年份", "years": "年份",
        "exact": "完全相同", "by_reduced_name": "去掉后缀后相同", "by_nearest_name": "取最接近的名称", "unmatched_rows": "未匹配行", "unmatched_or_guessed": "未匹配", "unused_in_second": "对方未用到", "units": "单元数", "area_km2": "面积 km²", "events": "事件数", "outside_all_units": "在所有单元之外", "with_events": "有事件", "counted": "计入",
        "without_a_unit": "无单元", "taken_as": "对应为", "unmatched": "未匹配", "outside_the_years": "在所选年份之外", "left_as_text": "暂留为文字的列", "unit_factors": "单位换算", "read_as_missing": "含“无”一类文字、记为缺失的列", "rows_above_header_as_full_as_it": "表头之上同样填满的行", "columns_left_out": "未带入的列", "cell_m": "像元大小（米）", "slope_degrees": "坡度（度）", "relief_m": "起伏度（米）", "window_km": "窗口宽（公里）", "in_units_not_in_the_list": "所写单元不在名单中", "unknown_units": "名单中没有的单元", "day_numbers_of_a_spreadsheet": "由表格日期序号换算", "stored_scale": "文件自带的比例与偏移", "merged_numbers": "合并单元格中的数字",
        "without_a_unit_taken_as": "未写单位、按此单位计", "by_code": "按代码", "extent": "范围", "bands": "波段", "stat": "统计量", "source": "来源", "reason": "原因", "without_value": "无值", "range": "范围", "files": "文件", "cells": "格子数", "cell": "格子大小", "cell_km2": "格子面积 km²", "points": "点数", "places": "地点数", "km": "公里", "seed": "随机种子", "at_least_km_from_events": "距事件至少（公里）"}


WARN = [(r"were the rows without an event drawn at random .*", "没有事件的行是随机抽取的点，还是真正观测过的？任务文件里没有写明"), (r"(\d+) rows have the coordinates 0, 0 .*", r"\1 行的坐标是 0, 0（非洲西面的海上），多半是没有填位置"), (r"the longitudes run from (\S+) to (\S+): .*", r"经度从 \1 到 \2：如果研究区跨过 180° 经线，两侧的地点在 FRESH 看来相距很远，应改用以公里或米为单位的投影坐标，或只分析一侧"),
        (r"the coordinates look like degrees but are said to be meters", "坐标看起来是经纬度，却写成了米"), (r"'(.+)' runs from (\S+) to (\S+): is it a column of years\?", r"“\1”从 \2 到 \3：它是年份列吗？"), (r"(\d+) rows without coordinates( or a year)? are left out", r"\1 行没有坐标（或年份），没有进入模型"),
        (r"the places span (.+) km: .*", r"研究地点跨度 \1 公里，用一个平面近似这么大的范围不够准确"), (r"(\d+) rows have no area or an area of 0 or less: .*", r"\1 行没有面积或面积不大于 0，没有进入“是否发生”和“发生多少”"), (r"the areas add up to far more than the region \((.+) against (.+) km2\): .*", r"单元面积之和（\1）远大于研究区（\2 km²）：单位可能不是 km²"),
        (r"the areas are tiny against the region \((.+) against (.+) km2\): .*", r"单元面积之和（\1）与研究区（\2 km²）相比小得多：单位是 km² 吗？"), (r"rows without a value of a factor are left out: \{(.+)\}", r"缺少因子值的行没有进入模型（因子：行数）：\1"), (r"'(.+)' has no zero: .*", r"“\1”没有 0：没有发生事件的单元是不是漏在表外了？"),
        (r"the factor '(.+)' is almost the same as the response '(.+)' \(r = (.+)\): .*", r"因子“\1”与响应“\2”几乎相同（r = \3），可能是响应的另一种写法"), (r"'(.+)' looks like an identifier, .*", r"“\1”像编号、坐标或年份，不像影响因子"), (r"strongly related factors share .* apart: (.+) \(keep .*", r"高度相关的因子会分摊同一作用，系数难以区分：\1"),
        (r"(\d+) rows repeat a place( and year)?: .*", r"\1 行与别的行地点（和年份）相同：同一地点多次事件时是正常的，否则是重复记录"), (r"the grid table has no column '(.+)': .*", r"栅格表没有“\1”列：不做灾害预测，只有系数图"), (r"the grid table has no factor: .*", "栅格表没有因子：不做灾害预测，只有系数图"), (r"(\S+) of the grid rows lie outside .*", r"\1 的栅格行在观测范围之外，没有预测值"),
        (r"occurrence_area is not given \(1 km2 is used\): .* about (\S+) km2", r"没有指定概率对应的面积（按 1 km² 计）；一个栅格约为 \1 km²"), (r"occurrence_area is (\S+) km2, one grid cell is about (\S+) km2: .*", r"概率按 \1 km² 计，而一个栅格约为 \2 km²：图上不是单个栅格的概率"), (r"years outside those of the observations get no value: (.+)", r"观测年份之外的年份没有预测值：\1"),
        (r"(\d+) grid rows have no value of '(.+)' and get no prediction", r"\1 行栅格缺少“\2”，没有预测值"), (r"'(.+)' has other values in the grid \(median (.+)\) than in the observations \((.+) to (.+)\): .*", r"“\1”在栅格里的取值（中位数 \2）与观测（\3 至 \4）差别很大：单位或变量可能不同"),
        (r"(\S+) of the grid rows have '(.+)' outside the range .*", r"\1 的栅格行中“\2”超出观测的取值范围，那里的预测属于外推"), (r"only one year is present.*", "只有一个年份"), (r"the job names years to show, but no column of years", "任务里写了要显示的年份，却没有年份列"), (r"the job file has entries nobody reads: (.+)", r"任务文件里有不起作用的条目：\1")]


def warning_text(w, zh):
    """A remark of the check, in the language of the report."""
    return next((re.sub(a, b, w) for a, b in WARN if re.fullmatch(a, w)), w) if zh else w


def step_text(s, zh):
    t, more = s["step"], {k: v for k, v in s.items() if k not in ("step", "by")}
    if zh:
        for a, b in STEPS:
            if re.fullmatch(a, t):
                t = re.sub(a, b, t)
                break
    comma, many = ("、", "等 {} 项") if zh else (", ", " and {} more")
    def row(v, n=8): v = [str(q) for q in v]; return comma.join(v[:n]) + ((many.format(len(v)) if zh else many.format(len(v) - n)) if len(v) > n else "")
    def say(k, v):
        if isinstance(v, dict): return row(v) if k in ("cleaned", "not_numbers", "left_as_text", "unmatched", "read_as_missing") else row(f"{a} → {b}" if isinstance(b, str) else f"{a}: {b}" for a, b in v.items())
        if isinstance(v, list): return row(comma.join(map(str, q)) if isinstance(q, list) else q for q in v)
        if zh and k == "merged_numbers": return re.sub(r"^(\d+) numbers.*", r"\1 个数原来只写了一次、覆盖多行，现在每行都有；如果是合计，不能逐行使用", str(v))
        if zh and k == "encoding": return re.sub(r" \(a guess.*", "（推测）", re.sub(r" \(some characters lost\)", "（个别字符丢失）", str(v)))
        if zh and k == "header_row": return re.sub(r"^none.*", "无", str(v))
        return re.sub(r"(?<=\d) to (?=[-\d])", " 至 ", str(v)) if zh else str(v)
    skip = {"unmatched_rows"} if "unmatched" in more and isinstance(more["unmatched"], dict) and more.get("unmatched_rows") == len(more["unmatched"]) else set()
    d = [f"{KEYS.get(k, k.replace('_', ' ')) if zh else k.replace('_', ' ')}{'：' if zh else ': '}{say(k, v)}"[:240] for k, v in more.items() if k not in skip]
    return t + (("（" + "；".join(d) + "）" if zh else " (" + "; ".join(d) + ")") if d else "")


def blocks(run, F, T, figs, z, zh, job):
    """The report as a list of parts, for the page and for Word alike."""
    L = lambda en, cn: cn if zh else en; B = []; add = lambda *a: B.append(a); IDX = _csv(z / "figures.csv"); fig = lambda **kw: next((z / "figures" / r["file"] for _, r in IDX.iterrows() if all(str(r[a]) == str(b) for a, b in kw.items())), None); val = F.get("validation"); lab = lambda f: F["factors"].get(f, {}).get("label", f)
    add("title", T["title"]); first = next(iter(F["responses"].values())); add("facts", [(L("Model", "模型"), F["model"]), (L("Observations", "观测"), " / ".join(f"{n:,}" for n in dict.fromkeys(r["rows_in_model"] for r in F["responses"].values()))), *([(L("Years", "年份"), f"{first['years'][0]}–{first['years'][1]}")] if "years" in first else []), (L("Factors", "因子"), str(len(F["factors"]))), *([(L("Grid cells", "预测栅格"), f"{first['prediction']['cells_with_value']:,}")] if first.get("prediction") else []), (L("Program", "程序"), f"FRESH {F['program_version']}")])
    add("h", L("In short", "要点")); add("list", T["summary"])
    for k, r in F["responses"].items():
        t = T["responses"].get(k, {}); many = len(F["responses"]) > 1; pre = f"{r['label']}: " if many and not zh else (f"{r['label']}：" if many else "")
        add("h", pre + L("which factor contributes most" if pre else "Which factor contributes most", "哪个因子贡献最大")); add("p", t.get("contributions", "")); add("fig", figs.get(f"{k}-contributions"), L("Contribution of every factor. Bars: posterior mean; thick lines: 50%, thin lines: 95% credible interval.", "各因子的贡献。条形为后验均值，粗线为 50%、细线为 95% 可信区间。"), 0.78)
        add("h", pre + L("where each factor acts" if pre else "Where each factor acts", "每个因子在哪里起作用")); add("p", L("Where a map is berry, more of the factor goes with more of the hazard; where it is blue, with less. Every factor has its own scale.", "莓红处，因子越高、灾害越多；蓝色处相反。每个因子有自己的色标。")); add("fig", figs.get(f"{k}-coefficients"), L("Coefficients of the factors on the grid (Fine 1), per standard deviation of the factor", "各因子的系数在栅格上的分布（精细一），以因子的一个标准差计") + (L(f", in {r['prediction']['year_saved']}.", f"，{r['prediction']['year_saved']} 年。") if (r.get("prediction") or {}).get("year_saved") else L(".", "。")), 1.0)
        for f in r["order_of_factors"]:
            add("h3", _cap(lab(f)) if lab(f) != f else f); add("p", t.get("factors", {}).get(f, "")); add("fig", figs.get(f"{k}-dev-{f}"), L(f"Year deviations of the coefficient of {lab(f)}: posterior mean, 50% and 95% credible intervals.", f"{lab(f)}系数的逐年偏差：后验均值、50% 与 95% 可信区间。"), 0.8)
        if r.get("prediction"):
            yr = r["prediction"].get("year_saved"); add("h", pre + L("the predicted hazard, cell by cell" if pre else "The predicted hazard, cell by cell", "逐格预测的灾害")); add("p", t.get("prediction", "")); add("fig", figs.get(f"{k}-prediction"), L("Predicted hazard on the grid (Fine 2)" + (f", {yr}" if yr else "") + ("; the names are the places with the highest prediction on this map." if r["prediction"].get("places_named_on_the_map") else "."), "栅格上的灾害预测（精细二）" + (f"，{yr} 年" if yr else "") + ("；标出的是这张图上预测水平最高的地点。" if r["prediction"].get("places_named_on_the_map") else "。")), 0.92)
            add("fig", figs.get(f"{k}-events"), L("The same prediction in five classes of equal area, with the recorded events.", "同一预测按面积等分为五级，点为已记录的事件。"), 0.92)
            add("fig", figs.get(f"{k}-maps"), L("The same prediction in other years, recomputed from the saved surfaces and the factor values of each year.", "其他年份的预测，由保存的系数面与当年因子值复算。"), 1.0)
            hp = r["prediction"].get("highest_places")
            if hp:
                pc = r["type"] in ("occurrence", "proportion") and not r.get("zeros_drawn_at_random"); m = 100 if pc else 1; yrs = "mean_by_year" in r["prediction"]; pct = " (%)" if pc else L(f" (per {_per(r['prediction'])})", f"（每 {_per(r['prediction'])}）") if r["type"] == "count" and r["prediction"].get("area_km2") else ""
                rows = [[L("Place", "地点"), L("Coordinates", "坐标"), (L("Mean prediction, all years", "多年平均预测") if yrs else L("Mean prediction", "平均预测")) + pct] + ([L(f"In {yr}", f"{yr} 年") + pct] if yrs else []) + [L("Cells", "栅格数")]]
                add("table", rows + [[str(q["place"]), f"{q['x']:g}, {q['y']:g}", _n(q["mean_prediction"] * m)] + ([_n(q["in_year_saved"] * m) if q["in_year_saved"] is not None else "–"] if yrs else []) + [f"{q['cells']:,}"] for q in hp], L("Highest prediction, area for area (mean over the grid cells nearest to each place).", "按单位面积比较，预测水平最高的地点（各地点最近栅格的平均）。"))
        if t.get("units"):
            add("p", t["units"]); u = r["units_as_a_whole"]; yrs = "years" in u[0]
            add("table", [[L("Place", "地点"), L("Coordinates", "坐标")] + ([L("Years", "年数")] if yrs else []) + ([L("Years with an event, expected", "预期有事件的年数") if yrs else L("Probability of an event", "发生概率"), L("Years with an event, observed", "实际有事件的年数") if yrs else L("Observed", "实际")] if r["type"] == "occurrence" else [L("Events expected", "预期次数"), L("Events observed", "实际次数")])] + [[str(q["place"]), f"{q['x']:g}, {q['y']:g}"] + ([str(q["years"])] if yrs else []) + [_n(q["expected"]), str(q["observed"])] for q in u], L("The same for whole units, whatever their size.", "按整个单元计，不论面积大小。"))
        if t.get("years"): add("h", pre + L("year by year" if pre else "Year by year", "逐年对照")); add("p", t["years"]); add("fig", figs.get(f"{k}-years"), L("What was observed (bars) and what the model gives (line).", "实际（柱）与模型拟合（线）。"), 0.86)
        if t.get("validation"): add("h", pre + L("how well it predicts data it has not seen" if pre else "How well it predicts data it has not seen", "对没见过的数据预测得怎样")); add("p", t["validation"])
    for s in T.get("more", []): add("h", s["heading"]); [add("p", q) for q in ([s["text"]] if isinstance(s["text"], str) else s["text"])]
    add("h", L("The data, and what was done to them", "数据与处理过程")); ck = F.get("check") or {}; rows = [[L("Role", "用途"), L("Column", "列"), L("Meaning", "含义")]]
    if job.get("table"):
        u = lambda c: F["factors"].get(c, {}).get("unit") or ((job.get("about") or {}).get("units") or {}).get(c, ""); m = lambda c: " ".join(q for q in [((job.get("about") or {}).get("labels") or {}).get(c, ""), f"({u(c)})" if u(c) else ""] if q) or "–"
        kinds = {"occurrence": L("whether (0 or 1)", "是否发生（0 或 1）"), "count": L("how many (a count)", "发生多少（计数）"), "proportion": L("how large (a fraction)", "规模多大（比例）"), "positive": L("how large (an amount)", "规模多大（数量）")}
        rows += [[L("Coordinates", "坐标"), f"{job['x']}, {job['y']}", {"lonlat": L("degrees", "经纬度（度）"), "m": L("meters", "米"), "km": L("kilometers", "公里")}[job["coordinates"]]]] + ([[L("Year", "年份"), job["time"], "–"]] if job.get("time") else []) + [[L("Response", "响应"), r["column"], kinds[r["type"]]] for r in job["responses"]] + ([[L("Area", "面积"), job["area"], "km²"]] if job.get("area") else []) + [[L("Factor", "因子"), f, m(f) + (L("; also changes by year", "；作用可随年份变化") if f in (job.get("deviation") or []) else "")] for f in job["factors"]]
        add("table", rows, "")
    if F.get("preparation"): add("steps", [step_text(q, zh) for q in F["preparation"]], L("Every step from the raw files to the tables", "从原始文件到分析表的每一步"))
    if isinstance(F.get("computed"), list): add("table", [[L("Computed in addition", "另行计算"), L("Value", "数值"), L("How", "算法")]] + [[str(q.get("what", "")), str(q.get("value", "")), str(q.get("how", ""))] for q in F["computed"]], L("Numbers of this report that were computed from the saved tables.", "本报告中由保存的表另行计算的数。"))
    if ck.get("warnings"): add("p", L("To keep in mind when reading the results:", "阅读结果时请留意：")); add("list", [warning_text(w, zh) for w in ck["warnings"]])
    if F.get("sources"): add("p", L("Sources:", "数据来源：")); add("list", F["sources"])
    add("h", L("For a paper", "写进论文可以这样说")); add("quote", T["methods"]); add("p", L("Please cite:", "请引用：")); add("quote", CITE)
    add("small", L("The coefficients and contributions are associations estimated from observations. Every number of this report was compared with the files FRESH saved; they lie next to this report, with a README that names every column.", "系数与贡献是由观测估计的相关关系。报告中的每个数都与 FRESH 保存的文件核对过；这些文件就在报告旁边，附有说明每一列的 README。") + " " + SITE)
    return [b for b in B if not (b[0] == "fig" and (b[1] is None or not Path(b[1]).exists())) and not (b[0] == "p" and not b[1])]


CSS = """:root{--ink:#1B2A41;--soft:#5A6B80;--line:#C9D1DC;--pale:#F3F5F8;--teal:#1B7F73;--wine:#8E1B5A}*{box-sizing:border-box}body{margin:0;background:#fff;color:var(--ink);font:16px/1.72 "Segoe UI","Microsoft YaHei","PingFang SC",sans-serif}
main{max-width:940px;margin:0 auto;padding:0 28px 70px}header{background:var(--ink);color:#fff;padding:46px 28px 34px;margin-bottom:26px}header div{max-width:884px;margin:0 auto}h1{font-size:30px;line-height:1.3;margin:0 0 18px;font-weight:650}dl{display:flex;flex-wrap:wrap;gap:0;margin:0;border-top:1px solid #4a5a72}dl>div{padding:10px 26px 0 0;margin:0}dt{font-size:12px;color:#aebccd;letter-spacing:.04em}dd{margin:0;font-size:18px;font-weight:600}
h2{font-size:21px;margin:44px 0 10px;padding-top:12px;border-top:3px solid var(--ink)}h3{font-size:17px;margin:26px 0 4px;color:var(--teal)}p{margin:8px 0}ul.key{list-style:none;padding:0;margin:8px 0}ul.key li{padding:10px 0 10px 18px;border-bottom:1px solid var(--line);position:relative}ul.key li:before{content:"";position:absolute;left:0;top:20px;width:7px;height:7px;background:var(--wine)}
figure{margin:16px 0 22px}figure img{display:block;max-width:100%;height:auto}figcaption{font-size:13.5px;color:var(--soft);margin-top:5px}table{border-collapse:collapse;width:100%;margin:12px 0 4px;font-size:14.5px;border-top:2px solid var(--ink);border-bottom:2px solid var(--ink)}th{text-align:left;border-bottom:1px solid var(--ink);padding:7px 12px 7px 0}td{padding:6px 12px 6px 0;border-bottom:1px solid #edf0f4;overflow-wrap:anywhere}
blockquote{margin:10px 0;padding:14px 18px;background:var(--pale);border-left:3px solid var(--teal);font-size:15px}details{margin:14px 0;background:var(--pale);padding:10px 18px}summary{cursor:pointer;font-weight:600}ol{padding-left:22px;font-size:14px}ol li{margin:5px 0;overflow-wrap:anywhere}.small{font-size:13px;color:var(--soft);margin-top:34px;border-top:1px solid var(--line);padding-top:12px}@media print{header{-webkit-print-color-adjust:exact;print-color-adjust:exact}h2{break-after:avoid}figure{break-inside:avoid}}"""


def _air(t):
    """A space between Chinese characters and Latin letters or digits, as it is set in print."""
    return re.sub(r"(?<=[A-Za-z0-9%²])(?=[\u4e00-\u9fff])", " ", re.sub(r"(?<=[\u4e00-\u9fff])(?=[A-Za-z0-9−])", " ", t))


def to_html(B, zh, out):
    e = (lambda t: html.escape(_air(str(t)))) if zh else html.escape; H, k = [], False
    for b in B:
        if b[0] == "title": title = b[1]
        elif b[0] == "facts": H.append(f"<header><div><h1>{e(title)}</h1><dl>" + "".join(f"<div><dt>{e(a)}</dt><dd>{e(str(v))}</dd></div>" for a, v in b[1]) + "</dl></div></header><main>")
        elif b[0] == "h": H.append(f"<h2>{e(b[1])}</h2>")
        elif b[0] == "h3": H.append(f"<h3>{e(b[1])}</h3>")
        elif b[0] == "p": H.append(f"<p>{e(b[1])}</p>")
        elif b[0] == "list": H.append("<ul class='key'>" + "".join(f"<li>{e(str(v))}</li>" for v in b[1]) + "</ul>")
        elif b[0] == "quote": H.append(f"<blockquote>{e(b[1])}</blockquote>")
        elif b[0] == "small": H.append(f"<p class='small'>{e(b[1])}</p>")
        elif b[0] == "steps": H.append(f"<details><summary>{e(b[2])} ({len(b[1])})</summary><ol>" + "".join(f"<li>{e(v)}</li>" for v in b[1]) + "</ol></details>")
        elif b[0] == "table": H.append("<table><thead><tr>" + "".join(f"<th>{e(v)}</th>" for v in b[1][0]) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{e(str(v))}</td>" for v in r) + "</tr>" for r in b[1][1:]) + "</tbody></table>" + (f"<figcaption>{e(b[2])}</figcaption>" if b[2] else ""))
        elif b[0] == "fig": H.append(f"<figure><img style='width:{int(100 * b[3])}%' alt='{e(b[2])}' src='data:image/png;base64,{base64.b64encode(Path(b[1]).read_bytes()).decode()}'><figcaption>{e(b[2])}</figcaption></figure>")
    out.write_text(f"<!doctype html><html lang='{'zh-CN' if zh else 'en'}'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>{e(title)}</title><style>{CSS}</style></head><body>" + "\n".join(H) + "</main></body></html>", encoding="utf-8"); return out


def to_word(B, zh, out):
    from docx import Document; from docx.shared import Cm, Pt, RGBColor; from docx.oxml.ns import qn
    d = Document(); s = d.styles["Normal"]; s.font.name = "Times New Roman"; s.font.size = Pt(11); s.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    for n in ("Title", "Heading 1", "Heading 2"): q = d.styles[n]; q.font.name = "Arial"; q.font.color.rgb = RGBColor(0x1B, 0x2A, 0x41); q.element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
    for c in d.sections: c.left_margin = c.right_margin = Cm(2.4)
    for b in B:
        if b[0] == "title": d.add_heading(b[1], 0)
        elif b[0] == "facts": d.add_paragraph("; ".join(f"{a}: {v}" for a, v in b[1]))
        elif b[0] == "h": d.add_heading(b[1], 1)
        elif b[0] == "h3": d.add_heading(b[1], 2)
        elif b[0] in ("p", "small", "quote"): d.add_paragraph(b[1])
        elif b[0] == "list": [d.add_paragraph(str(v), style="List Bullet") for v in b[1]]
        elif b[0] == "steps": d.add_paragraph(b[2]); [d.add_paragraph(v, style="List Number") for v in b[1]]
        elif b[0] == "fig": d.add_picture(str(b[1]), width=Cm(16 * b[3])); d.add_paragraph(b[2])
        elif b[0] == "table":
            t = d.add_table(rows=0, cols=len(b[1][0])); t.style = "Light List Accent 1" if "Light List Accent 1" in [q.name for q in d.styles] else "Table Grid"
            for r in b[1]:
                c = t.add_row().cells
                for i, v in enumerate(r): c[i].text = str(v)
            if b[2]: d.add_paragraph(b[2])
    d.core_properties.author = ""; d.core_properties.comments = ""; d.save(out); return out


def _own_text(own, F):
    """The text with its responses under y1, y2, ... (names and labels are understood), and what has no place in the report."""
    R = F["responses"]; ids = {**{r["label"]: k for k, r in R.items()}, **{r["name"]: k for k, r in R.items()}, **{k: k for k in R}}; lost = [f"'{k}' (known are title, summary, responses, more, methods)" for k in own if k not in ("title", "summary", "responses", "more", "methods")]; out = {}
    for r, q in (own.get("responses") or {}).items():
        if r not in ids: lost.append(f"response '{r}' (there is {', '.join(k + ' = ' + v['name'] for k, v in R.items())})"); continue
        if not isinstance(q, dict): lost.append(f"response '{r}': its text belongs under contributions, factors, prediction, units, years or validation"); continue
        lost += [f"'{a}' of response '{r}' (known are contributions, factors, prediction, units, years, validation)" for a in q if a not in ("contributions", "factors", "prediction", "units", "years", "validation")]; lost += [f"factor '{f}' of response '{r}'" for f in q.get("factors", {}) if f not in F["factors"]]; out.setdefault(ids[r], {}).update(q)
    return {**own, **({"responses": out} if out else {})}, lost


def build(run, job_file=None, lang="en", text=None, word=False):
    zh = lang == "zh"; F, dirs, z = facts(run, job_file); _, job, base, _ = load(run, job_file); T = auto_text(F, zh)
    if text:
        own, lost = _own_text(json.loads(Path(text).read_text(encoding="utf-8-sig")), F)
        if lost: print("The text has parts the report has no place for: " + "; ".join(lost)); return 1
        bad = verify(own, F)
        if bad: print("The text says things the facts do not hold. Correct them (or add the number to the facts by a computation of your own that you can show):"); print(json.dumps(bad, ensure_ascii=False, indent=1)); return 1
        for k, v in own.items():
            if k == "responses":
                for r, q in v.items(): T["responses"].setdefault(r, {}).update({a: b for a, b in q.items() if a != "factors"}); T["responses"][r].setdefault("factors", {}).update(q.get("factors", {}))
            elif v: T[k] = v
    else: (run / "narrative-draft.json").write_text(json.dumps(T, ensure_ascii=False, indent=1), encoding="utf-8")
    B = blocks(run, F, T, figures(run, F, dirs, zh, z), z, zh, job); made = [to_html(B, zh, run / "report.html")]
    if word: made.append(to_word(B, zh, run / "report.docx"))
    made += geotiffs(run, F, dirs, z, job); print("written:"); [print("  ", p.resolve()) for p in made]
    if not text: print("   the text was written from the facts; a draft to improve is in narrative-draft.json (build again with --text)")
    return 0


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        try: s.reconfigure(encoding="utf-8")
        except Exception: pass
    p = argparse.ArgumentParser(prog="report.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="cmd", required=True)
    a = s.add_parser("facts"); a.add_argument("run", type=Path); a.add_argument("--job")
    a = s.add_parser("score"); a.add_argument("run", type=Path); a.add_argument("--into", type=Path)
    a = s.add_parser("verify"); a.add_argument("run", type=Path); a.add_argument("--text")
    a = s.add_parser("apply"); a.add_argument("run", type=Path); a.add_argument("--table"); a.add_argument("--change", nargs="+"); a.add_argument("--out")
    a = s.add_parser("build"); a.add_argument("run", type=Path); a.add_argument("--job"); a.add_argument("--lang", choices=["en", "zh"], default="en"); a.add_argument("--text"); a.add_argument("--word", action="store_true")
    q = p.parse_args(argv)
    if not (q.run / "result.json").exists(): print(f"{q.run} holds no result.json: is the run complete?"); return 2
    if q.cmd == "facts": F, _, _ = facts(q.run, q.job); F = {k: v for k, v in F.items() if k != "preparation"}; print(kit._json(F)); return 0
    if q.cmd == "apply":
        if not q.table and not q.change: print("give --table or --change"); return 2
        o, f = apply(q.run, q.table, q.change, q.out); print(kit._json(o)); print("written:", f); return 0
    if q.cmd == "score": o, f = score(q.run, q.into); print(kit._json(o)); print("written:", f); return 0
    if q.cmd == "verify":
        F, _, _ = facts(q.run); q.text = q.text or next((str(f) for f in (q.run / "narrative.json", q.run / "narrative-draft.json") if f.exists()), None)
        if not q.text: print("give the text: --text narrative.json"); return 2
        own, lost = _own_text(json.loads(Path(q.text).read_text(encoding="utf-8-sig")), F); bad = [{"no place in the report": w} for w in lost] + verify(own, F); print("every number is in the facts" if not bad else json.dumps(bad, ensure_ascii=False, indent=1)); return 1 if bad else 0
    return build(q.run, q.job, q.lang, q.text, q.word)


if __name__ == "__main__":
    sys.exit(main())
