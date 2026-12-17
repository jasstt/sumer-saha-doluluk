"""Doluluk tahmini katmanı.

`data/forecast.csv` dosyasındaki model tahminlerini okur (üretmek için: scripts/generate.py + scripts/train.py)
ve asistanın kullandığı tesis anahtarlarıyla (rules.json) sorgulanabilir hale getirir.

Bu katman yalnızca TAHMİN verir. Bir slotun gerçekten boş olup olmadığını yalnızca
booked.agu.edu.tr gösterir; rezervasyon kararı ve onayı her zaman insandadır.
"""
import csv
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

# rules.json tesis anahtarı -> tahmin tablosundaki tesis
FACILITY_MAP = {
    "fitness_center": "fitness",
    "football_pitch": "futbol",
    "multi_purpose_court": "basvol",
    "tennis_court": "tenis",
}
DISPLAY_L = {
    "tr": {"fitness": "Fitness Merkezi", "futbol": "Futbol (halı saha)",
           "basvol": "Basketbol / Voleybol ortak saha", "tenis": "Tenis kortu (ana alan)"},
    "en": {"fitness": "Fitness Centre", "futbol": "Football pitch",
           "basvol": "Shared basketball / volleyball court", "tenis": "Tennis court (main area)"},
}
PERIOD_L = {
    "tr": {"lecture": "ders dönemi", "exam": "final haftası", "break": "ara tatil",
           "holiday": "resmî tatil", "summer_school": "yaz okulu", "summer": "yaz tatili"},
    "en": {"lecture": "teaching weeks", "exam": "final exams", "break": "break",
           "holiday": "public holiday", "summer_school": "summer school", "summer": "summer holiday"},
}
DISPLAY, PERIOD_TR = DISPLAY_L["tr"], PERIOD_L["tr"]   # geriye dönük uyumluluk
MSG = {
    "no_fc": {"tr": "Bu tesis için doluluk tahmini yok.", "en": "There is no occupancy forecast for this facility."},
    "need_day": {"tr": "Doluluk tahmini için gün gerekli (ör. yarın, 15 Nisan).", "en": "Please give a day for the forecast (e.g. tomorrow, 15 April)."},
    "range": {"tr": "Tahmin yalnızca {a} – {b} arası için var.", "en": "Forecasts are only available from {a} to {b}."},
    "bad_slot": {"tr": "{s} bu tesis için geçerli bir başlangıç saati değil.", "en": "{s} is not a valid start time for this facility."},
    "closed": {"tr": "Turnuva maçları nedeniyle rezervasyona kapalı", "en": "Closed to bookings for tournament matches"},
    "fit": {"tr": "≈{m} kişi bekleniyor ({lo}–{hi} arası), kapasite {c}", "en": "≈{m} people expected (range {lo}–{hi}), capacity {c}"},
    "court": {"tr": "Dolu olma ihtimali %{p}", "en": "{p}% chance of being booked"},
    "shared": {"tr": " (dolarsa voleybol %{v}, basketbol %{b})", "en": " (if booked: volleyball {v}%, basketball {b}%)"},
}
FITNESS_CAPACITY = 35


def _f(x: str) -> Optional[float]:
    return float(x) if x not in ("", None) else None


class OccupancyForecaster:
    def __init__(self, path: str | Path) -> None:
        self.rows: Dict[tuple, Dict[str, Any]] = {}
        with open(path, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                r["closed"] = r["closed"] == "1"
                r["tournament"] = r["tournament"] == "1"
                for k in ("p_booked", "p_volleyball", "exp_count", "count_lo", "count_hi"):
                    r[k] = _f(r[k])
                self.rows[(r["date"], r["facility"], r["slot"])] = r
        dates = sorted({k[0] for k in self.rows})
        self.first, self.last = dates[0], dates[-1]

    def covers(self, facility_key: str | None) -> bool:
        return facility_key in FACILITY_MAP

    def in_range(self, day: str) -> bool:
        return self.first <= day <= self.last

    def day(self, facility_key: str, day: str) -> List[Dict[str, Any]]:
        fac = FACILITY_MAP.get(facility_key)
        out = [r for (d, f, _), r in self.rows.items() if d == day and f == fac]
        return sorted(out, key=lambda r: r["slot"])

    def lookup(self, facility_key: str | None, day: str | None, slot: str | None, lang: str = "tr") -> Dict[str, Any]:
        """Tek slot ya da (slot yoksa) bütün gün için tahmin özeti döndürür."""
        if not self.covers(facility_key):
            return {"status": "NO_FORECAST", "reason": MSG["no_fc"][lang]}
        if not day:
            return {"status": "NEEDS_INFO", "reason": MSG["need_day"][lang]}
        if not self.in_range(day):
            return {"status": "NO_FORECAST", "reason": MSG["range"][lang].format(a=self.first, b=self.last)}
        rows = self.day(facility_key, day)
        if slot:
            rows = [r for r in rows if r["slot"] == slot]
            if not rows:
                return {"status": "NEEDS_INFO", "reason": MSG["bad_slot"][lang].format(s=slot)}
        fac = FACILITY_MAP[facility_key]
        slots = [summarize(fac, r, lang) for r in rows]
        open_slots = [s for s in slots if not s["closed"]]
        best = min(open_slots, key=lambda s: s["share"])["slot"] if open_slots else None
        r0 = rows[0]
        return {"status": "OK", "facility": DISPLAY_L[lang][fac], "date": day, "period": PERIOD_L[lang][r0["period"]],
                "tournament_month": r0["tournament"] or any(s["closed"] for s in slots),
                "slots": slots, "least_busy_slot": best}


def summarize(fac: str, r: Dict[str, Any], lang: str = "tr") -> Dict[str, Any]:
    if r["closed"]:
        return {"slot": r["slot"], "closed": True, "share": None, "text": MSG["closed"][lang]}
    if fac == "fitness":
        share = r["exp_count"] / FITNESS_CAPACITY
        text = MSG["fit"][lang].format(m=round(r["exp_count"]), lo=round(r["count_lo"]), hi=round(r["count_hi"]),
                                      c=FITNESS_CAPACITY)
    else:
        share = r["p_booked"]
        text = MSG["court"][lang].format(p=round(share * 100))
        if fac == "basvol":
            text += MSG["shared"][lang].format(v=round(r["p_volleyball"] * 100), b=round((1 - r["p_volleyball"]) * 100))
    return {"slot": r["slot"], "closed": False, "share": round(share, 3), "text": text}


def is_tournament_closed(rules: Dict[str, Any], facility_key: str | None, day: str | None, slot: str | None) -> bool:
    """rules.json'daki turnuva kuralı: Ekim ve Nisan'da sahaların akşam slotları kapalı."""
    t = rules.get("tournament_closures")
    if not (t and facility_key and day and slot):
        return False
    month = date.fromisoformat(day).month
    return facility_key in t["facilities"] and month in t["months"] and slot in t["closed_start_times"]
