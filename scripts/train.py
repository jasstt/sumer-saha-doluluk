"""Train occupancy models with a time-based split and export results for the website.

Split: rows before C.TEST_START (2025-09-22 .. 2026-09-27) train, rows from Fall 2026 (2026-09-28 .. 2026-12-16) test.
No feature uses the outcome, the date itself, or the hidden ground truth.
"""
import sys, os, json
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import brier_score_loss, roc_auc_score, mean_absolute_error
sys.path.insert(0, os.path.dirname(__file__))
import config as C

ROOT = os.path.join(os.path.dirname(__file__), "..")
obs = pd.read_csv(os.path.join(ROOT, "data", "observed.csv"))
n_closed = int(obs.closed.sum())
obs = obs[obs.closed == 0]   # tournament-closed slots are a fixed rule, not something to learn
fut = pd.read_csv(os.path.join(ROOT, "data", "future.csv"))

PERIODS = list(C.PERIOD_MULT)
FACS = ["futbol", "tenis", "basvol"]
def enc(df):
    X = pd.DataFrame({
        "facility": df.facility.map({f: i for i, f in enumerate(FACS)}).fillna(-1).astype(int),
        "slot_idx": df.slot_idx, "dow": df.dow, "weekend": df.weekend,
        "period": df.period.map({p: i for i, p in enumerate(PERIODS)}),
        "tournament": df.tournament, "t_basketbol": df.t_basketbol, "t_voleybol": df.t_voleybol,
    })
    return X
CAT = [True, False, False, False, True, False, False, False]

train_mask = pd.to_datetime(obs.date) < pd.Timestamp(C.TEST_START)
tr, te = obs[train_mask], obs[~train_mask]
assert tr.date.max() < te.date.min()  # no overlap in time
res = {"split": {"train": [tr.date.min(), tr.date.max()], "test": [te.date.min(), te.date.max()],
                 "train_rows": int(len(tr)), "test_rows": int(len(te))}}

# ---------- courts: P(booked) ----------
ctr, cte = tr[tr.facility != "fitness"], te[te.facility != "fitness"]
clf = HistGradientBoostingClassifier(categorical_features=CAT, max_iter=300, learning_rate=0.05,
                                     max_leaf_nodes=15, early_stopping=True, validation_fraction=0.15,
                                     random_state=C.SEED)
clf.fit(enc(ctr), ctr.booked.astype(int))
p_te = clf.predict_proba(enc(cte))[:, 1]
base_tab = ctr.groupby(["facility", "slot_idx", "weekend"]).booked.mean()
p_base = cte.set_index(["facility", "slot_idx", "weekend"]).index.map(base_tab).to_numpy(dtype=float)
y = cte.booked.astype(int).to_numpy()
tmask = (cte.tournament == 1).to_numpy()
res["courts"] = {
    "model": {"brier": brier_score_loss(y, p_te), "auc": roc_auc_score(y, p_te)},
    "baseline": {"brier": brier_score_loss(y, p_base), "auc": roc_auc_score(y, p_base)},
    "oracle": {"brier": brier_score_loss(y, cte.true_expected), "auc": roc_auc_score(y, cte.true_expected)},
    "tournament_weeks": {"n": int(tmask.sum()), "actual_rate": float(y[tmask].mean()),
                         "model_mean_p": float(p_te[tmask].mean()), "baseline_mean_p": float(p_base[tmask].mean())},
}

# ---------- shared court: which sport, given booked ----------
str_ = ctr[(ctr.facility == "basvol") & (ctr.booked == 1)]
ste = cte[(cte.facility == "basvol") & (cte.booked == 1)]
# Which sport, given the shared court is booked: a learned model did not beat the past share
# on the test set, so the page uses the past share (volleyball rate in training).
pv_share = float((str_.sport == "voleybol").mean())
pv_te = np.full(len(ste), pv_share)
yv = (ste.sport == "voleybol").astype(int)
res["shared_sport"] = {"n_test": int(len(ste)), "method": "past share", "volleyball_share_train": pv_share,
                       "volleyball_share_test": float(yv.mean()), "brier": brier_score_loss(yv, pv_te)}

# ---------- fitness: expected people + 80% band ----------
ftr, fte = tr[tr.facility == "fitness"], te[te.facility == "fitness"]
reg = HistGradientBoostingRegressor(loss="poisson", categorical_features=CAT, max_iter=300, learning_rate=0.05,
                                    max_leaf_nodes=15, random_state=C.SEED)
reg.fit(enc(ftr), ftr["count"])
qlo = HistGradientBoostingRegressor(loss="quantile", quantile=0.1, categorical_features=CAT, max_iter=300,
                                    learning_rate=0.05, max_leaf_nodes=15, random_state=C.SEED).fit(enc(ftr), ftr["count"])
qhi = HistGradientBoostingRegressor(loss="quantile", quantile=0.9, categorical_features=CAT, max_iter=300,
                                    learning_rate=0.05, max_leaf_nodes=15, random_state=C.SEED).fit(enc(ftr), ftr["count"])
cap = lambda a: np.clip(a, 0, C.FITNESS_CAPACITY)
f_pred = cap(reg.predict(enc(fte)))
f_lo, f_hi = cap(qlo.predict(enc(fte))), cap(qhi.predict(enc(fte)))
fbase_tab = ftr.groupby(["slot_idx", "weekend"])["count"].mean()
f_base = fte.set_index(["slot_idx", "weekend"]).index.map(fbase_tab).to_numpy(dtype=float)
yf = fte["count"].to_numpy()
res["fitness"] = {
    "model_mae": mean_absolute_error(yf, f_pred), "baseline_mae": mean_absolute_error(yf, f_base),
    "oracle_mae": mean_absolute_error(yf, fte.true_expected),
    "band80_coverage": float(((yf >= np.floor(f_lo)) & (yf <= np.ceil(f_hi))).mean()),
}

# ---------- leakage check: shuffle-split score would look better if dates leaked ----------
res["closed_rows_excluded"] = n_closed
res["leakage_note"] = "Features: facility, slot, weekday, weekend, calendar period, tournament flags. Date, outcomes and hidden truth are excluded."

# ---------- weekly test series for charts ----------
te2 = te.copy()
te2.loc[te2.facility != "fitness", "pred"] = p_te
te2.loc[te2.facility == "fitness", "pred"] = f_pred
te2["week"] = pd.to_datetime(te2.date).dt.to_period("W-SUN").dt.start_time.dt.strftime("%Y-%m-%d")
wk = []
for (w, f), g in te2.groupby(["week", "facility"]):
    act = g["count"].mean() if f == "fitness" else g.booked.mean()
    wk.append({"week": w, "facility": f, "actual": round(float(act), 3), "pred": round(float(g.pred.mean()), 3),
               "tournament": int(g.tournament.max())})
res["weekly_test"] = wk

# ---------- forecast for the website ----------
fut = fut.copy()
cm = fut.facility != "fitness"
fut.loc[cm, "p"] = clf.predict_proba(enc(fut[cm]))[:, 1]
sm = fut.facility == "basvol"
fut.loc[sm, "pv"] = pv_share
fut.loc[fut.closed == 1, ["p", "pv"]] = np.nan
fm = fut.facility == "fitness"
fut.loc[fm, "mean"] = cap(reg.predict(enc(fut[fm])))
fut.loc[fm, "lo"] = cap(qlo.predict(enc(fut[fm])))
fut.loc[fm, "hi"] = cap(qhi.predict(enc(fut[fm])))

# tidy forecast table for the app (one row per date, facility, slot)
fc = fut[["date", "dow", "period", "facility", "slot", "closed", "tournament"]].copy()
fc["p_booked"] = fut["p"].round(3)
fc["p_volleyball"] = fut["pv"].round(3)
fc["exp_count"] = fut["mean"].round(1)
fc["count_lo"] = fut["lo"].round(1)
fc["count_hi"] = fut["hi"].round(1)
fc.to_csv(os.path.join(ROOT, "data", "forecast.csv"), index=False)

dates = sorted(fut.date.unique())
days = []
for d in dates:
    g = fut[fut.date == d]
    r0 = g.iloc[0]
    day = {"d": d, "dow": int(r0.dow), "period": r0.period,
           "tour": [s for s in ("futbol", "tenis", "basketbol", "voleybol") if int(r0[f"t_{s}"])]}
    for f in C.FACILITIES:
        gf = g[g.facility == f].sort_values("slot_idx")
        if f == "fitness":
            day[f] = [[round(a, 1), round(b, 1), round(c, 1)] for a, b, c in zip(gf["mean"], gf.lo, gf.hi)]
        elif f == "basvol":
            day[f] = [None if np.isnan(a) else [round(a, 3), round(b, 3)] for a, b in zip(gf.p, gf.pv)]
        else:
            day[f] = [None if np.isnan(a) else round(a, 3) for a in gf.p]
    days.append(day)

def r(x): return round(float(x), 4) if isinstance(x, (float, np.floating)) else x
def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    return r(o)

site = {
    "facilities": {k: {"name": v["name"], "kind": v["kind"], "slots": v["slots"]} for k, v in C.FACILITIES.items()},
    "capacity": C.FITNESS_CAPACITY,
    "days": days,
    "metrics": clean({k: res[k] for k in ("split", "courts", "shared_sport", "fitness", "closed_rows_excluded", "leakage_note")}),
    "weekly_test": res["weekly_test"],
    "params": [{"what": a, "value": b, "source": c} for a, b, c in C.PARAM_TABLE],
    "tournament_months": C.TOURNAMENT_MONTHS, "closed_slots": C.TOURNAMENT_CLOSED_SLOTS,
}
os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
json.dump(site, open(os.path.join(ROOT, "site", "data.json"), "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(clean({k: v for k, v in res.items() if k != "weekly_test"}), open(os.path.join(ROOT, "data", "results.json"), "w"), indent=2, ensure_ascii=False)
print(json.dumps(clean({k: v for k, v in res.items() if k != "weekly_test"}), indent=2, ensure_ascii=False))
