"""Single source of truth for everything the synthetic data is built from.

Every number has a `source` tag:
  - "AGU_TAKVIM"  : AGÜ official academic calendar (oidb-en.agu.edu.tr)
  - "EKIP"        : stated by the team (opening hours, capacity, shared court, tournament effect direction)
  - "VARSAYIM"    : made-up scenario value for the synthetic data. Replace with real data when available.
  - "ORNEK"       : placeholder date that must be replaced with the real one
"""
from datetime import date

# ---------------- Facilities (EKIP) ----------------
FIELD_SLOTS = ["08:30", "10:00", "11:30", "13:00", "14:30", "16:00", "17:30", "19:00", "20:30"]  # 08:30-22:00, 1.5 h, no gaps
FITNESS_SLOTS = ["10:00", "11:30", "13:00", "14:30", "16:00", "17:30"]                            # 10:00-19:00, 1.5 h
FITNESS_CAPACITY = 35

FACILITIES = {
    "fitness":  {"name": "Fitness Merkezi", "kind": "count", "slots": FITNESS_SLOTS},
    "futbol":   {"name": "Futbol Sahası",   "kind": "court", "slots": FIELD_SLOTS},
    "tenis":    {"name": "Tenis Kortu",     "kind": "court", "slots": FIELD_SLOTS},
    "basvol":   {"name": "Basketbol / Voleybol (ortak saha)", "kind": "shared", "slots": FIELD_SLOTS},
}

# ---------------- Calendar (AGU_TAKVIM) ----------------
# period types: lecture, exam, break, holiday, summer_school, summer
def D(s): return date.fromisoformat(s)

CAL_RANGES = [
    # 2025-2026
    ("2025-09-22", "2026-01-02", "lecture"),
    ("2025-11-10", "2025-11-14", "break"),          # fall break
    ("2026-01-05", "2026-01-14", "exam"),           # fall finals
    ("2026-01-15", "2026-02-08", "break"),          # between semesters
    ("2026-02-09", "2026-05-22", "lecture"),
    ("2026-03-16", "2026-03-19", "break"),          # spring break
    ("2026-05-23", "2026-06-02", "break"),          # end of classes -> finals
    ("2026-06-03", "2026-06-12", "exam"),           # spring finals
    ("2026-06-13", "2026-06-28", "summer"),
    ("2026-06-29", "2026-08-12", "summer_school"),  # summer school + its finals
    ("2026-08-13", "2026-09-27", "summer"),
    # 2026-2027
    ("2026-09-28", "2027-01-08", "lecture"),
    ("2026-11-16", "2026-11-20", "break"),          # fall break
    ("2027-01-11", "2027-01-20", "exam"),
    ("2027-01-21", "2027-02-14", "break"),
    ("2027-02-15", "2027-06-04", "lecture"),
    ("2027-06-07", "2027-06-16", "exam"),
]
HOLIDAYS = [  # AGU_TAKVIM public holidays inside the data range
    "2025-10-29", "2026-01-01", "2026-03-20", "2026-03-21", "2026-03-22", "2026-04-23",
    "2026-05-01", "2026-05-19", "2026-05-27", "2026-05-28", "2026-05-29", "2026-05-30",
    "2026-07-15", "2026-08-30", "2026-10-29", "2027-01-01", "2027-03-09", "2027-03-10",
    "2027-03-11", "2027-04-23", "2027-05-01", "2027-05-15", "2027-05-16", "2027-05-17",
    "2027-05-18", "2027-05-19",
]

OBSERVED_START, OBSERVED_END = D("2025-09-22"), D("2026-12-16")   # "past" synthetic records
FORECAST_START, FORECAST_END = D("2026-12-17"), D("2027-06-16")   # website forecast horizon
TEST_START = D("2026-09-28")                                       # time split: Fall 2026 is the test set

# ---------------- Tournaments (EKIP) ----------------
# Tournaments are played in October and April. In those months the evening field slots
# (17:30-22:00) host the matches and are closed to reservations. Fitness is not affected.
TOURNAMENT_MONTHS = [10, 4]
TOURNAMENT_CLOSED_SLOTS = ["17:30", "19:00", "20:30"]

# ---------------- Demand scenario (VARSAYIM) ----------------
# Courts: probability that a slot gets booked, before multipliers
COURT_BASE_WEEKDAY = [0.10, 0.15, 0.20, 0.30, 0.30, 0.45, 0.65, 0.75, 0.60]
COURT_BASE_WEEKEND = [0.15, 0.30, 0.45, 0.50, 0.50, 0.50, 0.50, 0.45, 0.30]
COURT_FACILITY_MULT = {"futbol": 1.0, "voleybol": 0.5, "tenis": 0.45, "basketbol": 0.3}  # EKIP: order (futbol > voleybol > basketbol); VARSAYIM: sizes
# Fitness: share of the 35 places taken, before multipliers
FITNESS_BASE_WEEKDAY = [0.35, 0.40, 0.50, 0.55, 0.75, 0.85]
FITNESS_BASE_WEEKEND = [0.45, 0.55, 0.55, 0.50, 0.45, 0.40]
PERIOD_MULT = {"lecture": 1.0, "exam": 0.5, "break": 0.4, "holiday": 0.3, "summer_school": 0.35, "summer": 0.2}
TOURNAMENT_MULT = 1.6          # open field slots in tournament months: more training bookings (EKIP: direction; VARSAYIM: size)
DAY_NOISE_SD = 0.15            # day-to-day random variation (log scale)
SHARED_MAX_P = 0.97            # cap so the shared court is never certain
SEED = 2026

PERIOD_TR = {"lecture": "ders", "exam": "final", "break": "ara tatil", "holiday": "resmî tatil", "summer_school": "yaz okulu", "summer": "yaz tatili"}
PARAM_TABLE = [  # shown on the website
    ("Açılış saatleri, 1,5 saatlik aralıksız slotlar", "Sahalar 08:30–22:00 (9 slot), fitness 10:00–19:00 (6 slot)", "EKIP"),
    ("Fitness kapasitesi", "35 kişi / slot", "EKIP"),
    ("Basketbol ve voleybol aynı saha", "Bir slotta yalnızca biri rezerve edilebilir", "EKIP"),
    ("Turnuva ayları", "Ekim ve Nisan; bu aylarda sahaların 17:30–22:00 slotları maçlar için rezervasyona kapalı", "EKIP"),
    ("Turnuva aylarında antrenman talebi artar", f"Yön ekipten; büyüklük ×{TOURNAMENT_MULT} (açık slotlarda)", "EKIP + VARSAYIM"),
    ("Sporların yoğunluk sırası", "Futbol en yoğun, voleybol basketboldan fazla. Çarpanlar: " + ", ".join(f"{k} ×{v}" for k, v in COURT_FACILITY_MULT.items()), "EKIP + VARSAYIM"),
    ("Dönemler, sınav haftaları, tatiller", "2025-26 ve 2026-27 AGÜ akademik takvimi", "AGU_TAKVIM"),
    ("Saatlere göre temel doluluk (hafta içi / hafta sonu)", "Akşam saatleri yoğun", "VARSAYIM"),
    ("Dönem çarpanları", ", ".join(f"{PERIOD_TR[k]} ×{v}" for k, v in PERIOD_MULT.items()), "VARSAYIM"),
    ("Günlük dalgalanma", f"log-normal, sd {DAY_NOISE_SD}", "VARSAYIM"),
]
