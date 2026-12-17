"""Generate synthetic reservation records for Sümer Kampüsü sports facilities.

Output:
  data/observed.csv   one row per (date, facility, slot) from OBSERVED_START to OBSERVED_END, with outcomes
  data/future.csv     same rows for the forecast horizon, calendar features only (no outcomes)
"""
import sys, os
from datetime import timedelta
import numpy as np
import pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import config as C

OUT = os.path.join(os.path.dirname(__file__), "..", "data")


def period_of(d):
    if d.isoformat() in C.HOLIDAYS:
        return "holiday"
    p = "summer"
    for a, b, t in C.CAL_RANGES:
        if C.D(a) <= d <= C.D(b):
            p = t  # later entries override earlier ones (breaks inside a semester)
    return p


def tournament_sports(d):
    return {"futbol", "tenis", "basketbol", "voleybol"} if d.month in C.TOURNAMENT_MONTHS else set()


def frame(start, end):
    rows = []
    d = start
    while d <= end:
        per = period_of(d)
        tour = tournament_sports(d)
        dow = d.weekday()
        for fac, info in C.FACILITIES.items():
            for si, slot in enumerate(info["slots"]):
                rows.append(dict(
                    date=d.isoformat(), dow=dow, weekend=int(dow >= 5), facility=fac, slot=slot, slot_idx=si,
                    period=per,
                    t_futbol=int("futbol" in tour), t_tenis=int("tenis" in tour),
                    t_basketbol=int("basketbol" in tour), t_voleybol=int("voleybol" in tour),
                ))
        d += timedelta(days=1)
    df = pd.DataFrame(rows)
    # tournament flag relevant to this facility
    df["closed"] = ((df.facility != "fitness") & (df.t_futbol == 1) & df.slot.isin(C.TOURNAMENT_CLOSED_SLOTS)).astype(int)
    df["tournament"] = np.select(
        [df.facility == "futbol", df.facility == "tenis", df.facility == "basvol"],
        [df.t_futbol, df.t_tenis, (df.t_basketbol | df.t_voleybol)], 0)
    return df


def simulate(df, rng):
    dates = df.date.unique()
    day_eff = dict(zip(dates, np.exp(rng.normal(0, C.DAY_NOISE_SD, len(dates)))))
    e = df.date.map(day_eff).to_numpy()
    per = df.period.map(C.PERIOD_MULT).to_numpy()
    si = df.slot_idx.to_numpy()
    wk = df.weekend.to_numpy().astype(bool)
    cb = np.where(wk, np.array(C.COURT_BASE_WEEKEND)[np.minimum(si, 8)], np.array(C.COURT_BASE_WEEKDAY)[np.minimum(si, 8)])
    fb = np.where(wk, np.array(C.FITNESS_BASE_WEEKEND)[np.minimum(si, 5)], np.array(C.FITNESS_BASE_WEEKDAY)[np.minimum(si, 5)])
    tm = lambda flag: np.where(flag == 1, C.TOURNAMENT_MULT, 1.0)

    booked = np.zeros(len(df), dtype=int)
    sport = np.array([""] * len(df), dtype=object)
    count = np.full(len(df), np.nan)
    p_true = np.full(len(df), np.nan)

    for fac in ("futbol", "tenis"):
        m = (df.facility == fac).to_numpy()
        p = np.clip(cb[m] * C.COURT_FACILITY_MULT[fac] * per[m] * tm(df[f"t_{fac}"].to_numpy()[m]) * e[m], 0, 0.97)
        b = rng.random(m.sum()) < p
        booked[m] = b; sport[m] = np.where(b, fac, ""); p_true[m] = p

    m = (df.facility == "basvol").to_numpy()
    pb = np.clip(cb[m] * C.COURT_FACILITY_MULT["basketbol"] * per[m] * tm(df.t_basketbol.to_numpy()[m]) * e[m], 0, 0.97)
    pv = np.clip(cb[m] * C.COURT_FACILITY_MULT["voleybol"] * per[m] * tm(df.t_voleybol.to_numpy()[m]) * e[m], 0, 0.97)
    pt = np.minimum(C.SHARED_MAX_P, 1 - (1 - pb) * (1 - pv))
    b = rng.random(m.sum()) < pt
    is_b = rng.random(m.sum()) < pb / (pb + pv)
    booked[m] = b
    sport[m] = np.where(b, np.where(is_b, "basketbol", "voleybol"), "")   # one sport per slot: shared court rule
    p_true[m] = pt

    m = (df.facility == "fitness").to_numpy()
    q = np.clip(fb[m] * per[m] * e[m], 0, 1)
    count[m] = rng.binomial(C.FITNESS_CAPACITY, q)
    p_true[m] = q * C.FITNESS_CAPACITY

    out = df.copy()
    out["booked"] = np.where(m, np.nan, booked)
    closed = out.closed.to_numpy() == 1          # tournament matches: slot not open to reservations
    out.loc[closed, "booked"] = np.nan
    sport[closed] = "turnuva"
    p_true[closed] = np.nan
    out["sport"] = sport
    out["count"] = count
    out["true_expected"] = p_true   # hidden ground truth (probability or expected count); NOT a model feature
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    rng = np.random.default_rng(C.SEED)
    obs = simulate(frame(C.OBSERVED_START, C.OBSERVED_END), rng)
    fut = frame(C.FORECAST_START, C.FORECAST_END)
    obs.to_csv(os.path.join(OUT, "observed.csv"), index=False)
    fut.to_csv(os.path.join(OUT, "future.csv"), index=False)
    # sanity checks on real limits
    fit = obs[obs.facility == "fitness"]
    assert fit["count"].between(0, C.FITNESS_CAPACITY).all()
    sh = obs[obs.facility == "basvol"]
    assert (sh.groupby(["date", "slot"]).size() == 1).all()          # one record per shared-court slot
    assert set(sh.loc[sh.booked == 1, "sport"]) <= {"basketbol", "voleybol"}
    cl = obs[obs.closed == 1]
    assert cl.booked.isna().all() and set(cl.slot) == set(C.TOURNAMENT_CLOSED_SLOTS)
    assert set(pd.to_datetime(cl.date).dt.month) == set(C.TOURNAMENT_MONTHS)
    print("observed rows", len(obs), "future rows", len(fut))
    print(obs.groupby("period").date.nunique())
