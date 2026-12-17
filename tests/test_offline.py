"""Çevrimdışı testler (API anahtarı gerekmez). Çalıştırma: python -m pytest -q"""
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import _fallback_extract, load_forecaster, parse_turkish_date, run_pipeline  # noqa: E402
from rule_engine import SportsRuleEngine  # noqa: E402

TODAY = date(2026, 12, 17)  # Perşembe
engine = SportsRuleEngine(str(ROOT / "rules.json"))
fc = load_forecaster()


# --- Normal ---
def test_valid_fitness_slot_permitted():
    r = engine.evaluate({"facility": "fitness_center", "action": "reserve", "requested_time": "16:00"})
    assert r["status"] == "PERMITTED"


def test_occupancy_question_routes_to_forecast():
    p = _fallback_extract("Yarın fitness ne kadar dolu olur?", TODAY)
    assert p["query_type"] == "OCCUPANCY" and p["requested_date"] == "2026-12-18"
    out = run_pipeline("Yarın fitness ne kadar dolu olur?", engine, forecaster=fc, today=TODAY)
    assert "Doluluk tahmini" in out and "kişi bekleniyor" in out


def test_turkish_dates():
    assert parse_turkish_date("15 nisan 2027", TODAY) == "2027-04-15"
    assert parse_turkish_date("cumartesi", TODAY) == "2026-12-19"   # not read as "cuma"
    assert parse_turkish_date("cuma", TODAY) == "2026-12-18"
    assert parse_turkish_date("3 ocak", TODAY) == "2027-01-03"      # past date -> next year


# --- Edge ---
def test_invalid_start_time_denied():
    r = engine.evaluate({"facility": "fitness_center", "action": "reserve", "requested_time": "18:00"})
    assert r["status"] == "DENIED" and r["violations"][0]["rule_id"] == "invalid_start_slot"


def test_tournament_month_evening_closed():
    r = engine.evaluate({"facility": "football_pitch", "requested_time": "19:00", "requested_date": "2027-04-15"})
    assert r["status"] == "DENIED" and r["violations"][0]["rule_id"] == "tournament_closed_slot"
    occ = fc.lookup("football_pitch", "2027-04-15", "19:00")
    assert occ["slots"][0]["closed"] is True


def test_fitness_not_closed_in_tournament_month():
    r = engine.evaluate({"facility": "fitness_center", "requested_time": "17:30", "requested_date": "2027-04-15"})
    assert r["status"] == "PERMITTED"


def test_tennis_is_its_own_court():
    assert _fallback_extract("yarın tenis kortu dolu mu?", TODAY)["facility"] == "tennis_court"
    assert _fallback_extract("yurttaki tenis kortu", TODAY)["facility"] == "dorm_tennis_court"
    assert _fallback_extract("masa tenisi oynayabilir miyim", TODAY)["facility"] == "table_tennis"
    assert _fallback_extract("yurttaki masa tenisi masası", TODAY)["facility"] == "table_tennis"
    assert _fallback_extract("voleybol kortu", TODAY)["facility"] == "multi_purpose_court"


def test_date_outside_forecast():
    occ = fc.lookup("fitness_center", "2028-01-01", None)
    assert occ["status"] == "NO_FORECAST"


# --- Failure / escalation ---
def test_guests_escalate_not_guessed():
    r = engine.evaluate({"facility": "football_pitch", "requested_time": "19:00", "guest_count": 2})
    assert r["status"] == "ESCALATE"


def test_forecast_limits_hold():
    for (d, f, s), row in fc.rows.items():
        if f == "fitness":
            assert 0 <= row["exp_count"] <= 35 and 0 <= row["count_lo"] <= row["count_hi"] <= 35
        elif not row["closed"]:
            assert 0 <= row["p_booked"] <= 1
        else:
            assert row["p_booked"] is None


def test_answer_never_claims_booking():
    out = run_pipeline("15 Nisan 2027 saat 19:00'da halı saha boş mu?", engine, forecaster=fc, today=TODAY)
    assert "kapalı" in out.lower() and "booked.agu.edu.tr" in out
