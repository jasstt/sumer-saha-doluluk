import argparse
import json
import os
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Dict, List

from i18n import t
from occupancy import OccupancyForecaster
from rule_engine import SportsRuleEngine

# Optional Gemini SDK (pip install google-genai)
try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

MODEL_CANDIDATES = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]


def create_gemini_client(api_key: str | None) -> Any:
    """12 saniye zaman aşımı ve tek deneme ile takılmayı önleyen Gemini istemcisi."""
    if not (HAS_GENAI and api_key):
        return None
    try:
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=12_000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
    except Exception:
        return genai.Client(api_key=api_key, http_options={"timeout": 12_000})


# --- 1. Resmi Bilgi Tabanı (AGU Sümer Campus Sports Facilities Knowledge Base) ---
KNOWLEDGE_CHUNKS: List[Dict[str, str]] = [
    {"article": "Section 1 (Envanter & İletişim)", "text": "Sümer Kampüsü Ana Alan: 1 Fitness Spor Merkezi, 1 halı saha (football pitch), 1 basketbol-voleybol ortak kortu (bir seansta yalnızca biri), 1 tenis kortu. Ana Hizmet Binası ve Ortak Alanlar: 1 badminton alanı, 2 bilardo masası, 5 masa tenisi masası. Öğrenci Yurtları: 1 basketbol sahası, 1 tenis kortu, 1 açık halı saha, açık masa tenisi masaları. Resmi rezervasyon portalı: booked.agu.edu.tr | Resmi e-posta: spor@agu.edu.tr."},
    {"article": "Section 2 (Fitness Seansları)", "text": "Rezervasyonlar booked.agu.edu.tr üzerinden yapılır. Fitness Merkezi seans süresi sabit 1 saat 30 dakika (90 dakika) olup yalnızca şu başlangıç saatleri seçilebilir: 10:00, 11:30, 13:00, 14:30, 16:00 ve 17:30 (son seans 17:30-19:00)."},
    {"article": "Section 2 (Futbol, Voleybol, Basketbol, Tenis Seansları)", "text": "Futbol (halı saha), voleybol, basketbol ve tenis sahalarının randevu saatleri 08:30, 10:00, 11:30, 13:00, 14:30, 16:00, 17:30, 19:00 ve 20:30 olup her seans sabit 90 dakika sürer (son seans 20:30-22:00)."},
    {"article": "Section 3 - Article 1", "text": "Salona girerken mutlaka galoş giyiniz."},
    {"article": "Section 3 - Article 2", "text": "Üniversite kimlik kartınızı mutlaka yanınızda bulundurunuz. Kimliksiz hiçbir AGÜ mensubu salona alınmayacaktır."},
    {"article": "Section 3 - Article 3", "text": "Dışarda giyinerek geldiğiniz spor ayakkabılarınızı asla salon içerisinde kullanmayınız."},
    {"article": "Section 3 - Article 4", "text": "Spor Merkezi'nde temiz salon spor ayakkabısı ve uygun spor kıyafeti kullanınız."},
    {"article": "Section 3 - Article 5", "text": "Tesis ve üyelikle ilgili soru ve sorunlarınızı resepsiyona danışınız."},
    {"article": "Section 3 - Article 6", "text": "Tesise su dışında yiyecek ve içecek getirmeyiniz."},
    {"article": "Section 3 - Article 7", "text": "Değerli eşyalarınızı yanınızda getirmemenizi tavsiye ederiz. Kaybolan eşyalardan yönetim sorumlu değildir."},
    {"article": "Section 3 - Article 8-9", "text": "Spor çantanız ve eşyalarınız için soyunma odasındaki dolapları kullanınız; diğer kullanıcılara engel olmayacak şekilde hareket ediniz."},
    {"article": "Section 3 - Article 10", "text": "Duş ve lavaboları diğer üyeleri de düşünerek seri ve temiz kullanınız."},
    {"article": "Section 3 - Article 11", "text": "Salonda sessiz olunuz, yüksek sesle konuşmayınız ve Fitness Merkezi'ndeyken konuşma üslubunuza özen gösteriniz."},
    {"article": "Section 3 - Article 12", "text": "Salonlara hangi etkinlik için gidiyorsanız o etkinliğin özel ekipmanını yanınızda bulundurunuz (jimnastik patiği/pisi pisi, uygun spor ayakkabısı vb.)."},
    {"article": "Section 3 - Article 13-14", "text": "Spor Merkezi'nde yanınızda mutlaka ter havlusu bulundurunuz; havlusuz cihaz, makine ve serbest ağırlık kullanımına izin verilmez. Terliyken oturduğunuz veya yaslandığınız alana mutlaka ter havlusu seriniz."},
    {"article": "Section 3 - Article 15", "text": "Spor Merkezi'ne ve salonlara terlik, atlet, dışarıda giyilmiş spor ayakkabısı ve ıslak kıyafetlerle girmeyiniz."},
    {"article": "Section 3 - Article 16-17", "text": "Çalışmalarınızı eğitmen rehberliğinde planlayınız; sorunlarda salon sorumlularından yardım isteyiniz."},
    {"article": "Section 3 - Article 18-20", "text": "Sıra bekleyenler varken cihazları makul sürede kullanınız; ağırlıkları yere atarak değil yavaşça bırakınız ve kullanım sonrası ekipmanları (dambıl, plaka, bar) yerlerine bırakınız."},
    {"article": "Section 3 - Article 21-22", "text": "Spor merkezine aşırı tok veya aşırı aç gelmeyiniz, aralarda su tüketiniz. Bireysel çalışmalardaki sağlık sorunları kişinin kendi sorumluluğundadır."},
    {"article": "Section 3 - Article 23", "text": "Spor Merkezi'ni kullanacak her üye geçerli bir sağlık raporunu ibraz etmek zorundadır."},
    {"article": "Turnuva Dönemi (Ekim & Nisan)", "text": "Turnuvalar Ekim ve Nisan aylarında oynanır. Bu aylarda ana alandaki halı saha, basketbol-voleybol kortu ve tenis kortunun 17:30, 19:00 ve 20:30 seansları turnuva maçları nedeniyle rezervasyona kapalıdır; açık kalan seanslarda antrenman talebi artar. Fitness Merkezi etkilenmez."},
    {"article": "Doluluk Tahmini", "text": "Asistan fitness, halı saha, basketbol-voleybol kortu ve tenis kortu için seans bazında doluluk tahmini verir. Tahmin; tesis, saat, gün, akademik takvim dönemi ve turnuva ayına göre eğitilmiş bir modelden gelir. Kesin müsaitlik yalnızca booked.agu.edu.tr takviminde görülür."},
    {"article": "Section 4 (Kapsam Dışı & Yönlendirme)", "text": "Kampüs dışı misafir kotaları/izinleri ve iptal süreleri resmi belgede sayısal olarak yer almamaktadır. Misafir izni için spor@agu.edu.tr veya resepsiyona, iptal kuralları için booked.agu.edu.tr takvimine veya spor@agu.edu.tr adresine yönlendiriniz."},
]

# İngilizce bilgi tabanı: KNOWLEDGE_CHUNKS ile aynı sırada
KNOWLEDGE_EN: List[Dict[str, str]] = [
    {"article": "Section 1 (Inventory & Contact)", "text": "Sümer Campus main area: 1 Fitness Sports Centre, 1 artificial-turf football pitch, 1 shared basketball-volleyball court (only one sport per session), 1 tennis court. Main Service Building and common areas: 1 badminton area, 2 billiards tables, 5 table tennis tables. Student dormitories: 1 basketball court, 1 tennis court, 1 outdoor football pitch, outdoor table tennis tables. Official booking portal: booked.agu.edu.tr | Official e-mail: spor@agu.edu.tr."},
    {"article": "Section 2 (Fitness Sessions)", "text": "Bookings are made on booked.agu.edu.tr. Fitness Centre sessions last a fixed 1 hour 30 minutes (90 minutes) and can only start at 10:00, 11:30, 13:00, 14:30, 16:00 and 17:30 (last session 17:30-19:00)."},
    {"article": "Section 2 (Football, Volleyball, Basketball, Tennis Sessions)", "text": "Football pitch, volleyball, basketball and tennis court sessions start at 08:30, 10:00, 11:30, 13:00, 14:30, 16:00, 17:30, 19:00 and 20:30 and each lasts a fixed 90 minutes (last session 20:30-22:00)."},
    {"article": "Section 3 - Article 1", "text": "Always wear shoe covers (galoshes) when entering the hall."},
    {"article": "Section 3 - Article 2", "text": "Always carry your university ID card. AGÜ members without an ID card will not be admitted to the hall."},
    {"article": "Section 3 - Article 3", "text": "Never use sports shoes you wore outside inside the hall."},
    {"article": "Section 3 - Article 4", "text": "Use clean indoor sports shoes and suitable sportswear in the Sports Centre."},
    {"article": "Section 3 - Article 5", "text": "Ask the reception about facility and membership questions or problems."},
    {"article": "Section 3 - Article 6", "text": "Do not bring food or drinks other than water into the facility."},
    {"article": "Section 3 - Article 7", "text": "We recommend not bringing valuables. The management is not responsible for lost items."},
    {"article": "Section 3 - Article 8-9", "text": "Use the lockers in the changing room for your bag and belongings; do not get in other users' way."},
    {"article": "Section 3 - Article 10", "text": "Use the showers and sinks quickly and keep them clean, thinking of other members."},
    {"article": "Section 3 - Article 11", "text": "Keep quiet in the hall, do not talk loudly and mind your language in the Fitness Centre."},
    {"article": "Section 3 - Article 12", "text": "Bring the special equipment for the activity you are going to (gymnastics slippers, suitable sports shoes, etc.)."},
    {"article": "Section 3 - Article 13-14", "text": "Always carry a sweat towel in the Sports Centre; machines, equipment and free weights cannot be used without a towel. Lay your towel on any surface you sit or lean on while sweating."},
    {"article": "Section 3 - Article 15", "text": "Do not enter the Sports Centre or halls in slippers, sleeveless undershirts, shoes worn outside or wet clothes."},
    {"article": "Section 3 - Article 16-17", "text": "Plan your workouts with an instructor's guidance; ask hall staff for help if there is a problem."},
    {"article": "Section 3 - Article 18-20", "text": "When others are waiting, use machines for a reasonable time; put weights down gently instead of dropping them, and return dumbbells, plates and bars to their place after use."},
    {"article": "Section 3 - Article 21-22", "text": "Do not come to the Sports Centre very full or very hungry, and drink water during breaks. Health problems during individual workouts are the person's own responsibility."},
    {"article": "Section 3 - Article 23", "text": "Every member using the Sports Centre must present a valid health report."},
    {"article": "Tournament Period (October & April)", "text": "Tournaments are played in October and April. In these months the 17:30, 19:00 and 20:30 sessions of the main-area football pitch, basketball-volleyball court and tennis court are closed to bookings for tournament matches; demand for training rises in the remaining sessions. The Fitness Centre is not affected."},
    {"article": "Occupancy Forecast", "text": "The assistant gives a per-session occupancy forecast for the fitness centre, football pitch, basketball-volleyball court and tennis court. The forecast comes from a model trained on facility, time, weekday, academic calendar period and tournament month. Actual availability is only shown in the booked.agu.edu.tr calendar."},
    {"article": "Section 4 (Out of Scope & Referral)", "text": "Off-campus guest quotas/permissions and cancellation deadlines are not given as numbers in the official document. For guest permission refer to spor@agu.edu.tr or the reception; for cancellation rules refer to the booked.agu.edu.tr calendar or spor@agu.edu.tr."},
]
assert len(KNOWLEDGE_EN) == len(KNOWLEDGE_CHUNKS)

SYNONYMS: Dict[str, List[str]] = {
    "bağır": ["yüksek", "sesle", "sessiz", "konuş"],
    "gürültü": ["yüksek", "sesle", "sessiz", "konuş"],
    "yemek": ["yiyecek", "içecek"],
    "kahve": ["yiyecek", "içecek", "su"],
    "kola": ["yiyecek", "içecek", "su"],
    "saat": ["08:30", "10:00", "11:30", "13:00", "14:30", "16:00", "17:30", "19:00", "20:30", "seans"],
    "seans": ["08:30", "10:00", "11:30", "13:00", "14:30", "16:00", "17:30", "19:00", "20:30", "90"],
    "misafir": ["kimliksiz", "spor@agu.edu.tr", "resepsiyon"],
    "iptal": ["booked.agu.edu.tr", "spor@agu.edu.tr"],
    "nerede": ["kampüs", "bina", "yurt"],
    "kaç": ["1", "2", "5", "90"],
    "turnuva": ["ekim", "nisan", "turnuva"],
    "dolu": ["doluluk", "tahmin", "booked.agu.edu.tr"],
    "boş": ["doluluk", "tahmin"],
    "kalabalık": ["doluluk", "tahmin"],
    "yoğun": ["doluluk", "tahmin"],
    # English
    "noise": ["loudly", "quiet", "talk"], "loud": ["loudly", "quiet", "talk"], "shout": ["loudly", "quiet"],
    "food": ["drinks", "water"], "coffee": ["drinks", "water"], "drink": ["drinks", "water"],
    "time": ["08:30", "10:00", "11:30", "13:00", "14:30", "16:00", "17:30", "19:00", "20:30", "session"],
    "guest": ["referral", "spor@agu.edu.tr", "reception", "guest"], "friend": ["guest", "referral"],
    "cancel": ["cancellation", "booked.agu.edu.tr"], "where": ["campus", "building", "dormitories"],
    "busy": ["occupancy", "forecast"], "crowded": ["occupancy", "forecast"], "free": ["occupancy", "forecast"],
    "available": ["occupancy", "forecast"], "tournament": ["october", "april", "tournament"],
    "gym": ["fitness", "centre"], "towel": ["sweat", "towel"], "slipper": ["slippers"], "shoe": ["shoes"],
}


def _stem_tokens(text: str) -> set[str]:
    words = re.findall(r"\w+", text.lower())
    stems: set[str] = set()
    for w in words:
        stems.add(w)
        if len(w) >= 5:
            stems.add(w[:5])
        elif len(w) >= 4:
            stems.add(w[:4])
        for key, extras in SYNONYMS.items():
            if w.startswith(key):
                stems.update(extras)
    return stems


def retrieve_relevant_clauses(query: str, top_k: int = 3, lang: str = "tr") -> List[Dict[str, str]]:
    """Soru Türkçe ya da İngilizce olabilir: her madde iki dildeki metniyle eşleştirilir, seçilen dilde döner."""
    query_stems = _stem_tokens(query)
    scored = []
    for tr_chunk, en_chunk in zip(KNOWLEDGE_CHUNKS, KNOWLEDGE_EN):
        chunk_stems = _stem_tokens(" ".join([tr_chunk["text"], tr_chunk["article"], en_chunk["text"], en_chunk["article"]]))
        score = len(query_stems & chunk_stems)
        scored.append((score, en_chunk if lang == "en" else tr_chunk))
    scored.sort(key=lambda x: x[0], reverse=True)
    matched = [item[1] for item in scored if item[0] > 0][:top_k]
    return matched if matched else [item[1] for item in scored[:top_k]]


def _call_gemini_with_fallback(client: Any, contents: str, config: Any) -> str | None:
    """503/yoğunluk hatalarında yedek modeli dener; başarısız olursa None döner (çökmez)."""
    for model_name in MODEL_CANDIDATES:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            return response.text
        except Exception:
            continue
    return None


# --- 2. Parametre Çıkarımı ---
EXTRACTION_SYSTEM_PROMPT = """
Sen AGÜ Sümer Kampüsü Spor Tesisleri Asistanının parametre çıkarım modülüsün.
Kullanıcının sorusundan aşağıdaki JSON şemasını çıkar. Yalnızca geçerli JSON döndür.

Kurallar:
- Saat, süre, misafir sayısı, rezervasyon, iptal veya belge/ekipman (galoş, kimlik, havlu, sağlık raporu, terlik, atlet, yiyecek) kontrolü gerekiyorsa "query_type": "RULE_CHECK" seç.
- Davranış, düzen, konum/envanter veya genel bilgi sorusuysa "query_type": "POLICY_QA" seç.
- Soru bir tesisin/seansın ne kadar dolu, boş, kalabalık veya müsait olacağıyla ilgiliyse "query_type": "OCCUPANCY" seç.
- Soru Türkçe veya İngilizce olabilir; şema anahtarları ve değerleri aynı kalır.
- Mesajın başında bugünün tarihi verilir. "yarın", "cuma", "15 Nisan" gibi ifadeleri bu tarihe göre YYYY-MM-DD biçimine çevir; gün belirtilmemişse null bırak.

Tesis anahtarları:
"fitness_center" | "football_pitch" | "multi_purpose_court" (basketbol-voleybol) | "tennis_court" (ana alan tenis) | "badminton_area" | "billiards" | "table_tennis" | "dorm_basketball_court" | "dorm_tennis_court" | "dorm_football_pitch" | null

Şema:
{
  "query_type": "RULE_CHECK" | "POLICY_QA" | "OCCUPANCY",
  "facility": "...",
  "action": "reserve" | "use" | "cancel",
  "requested_time": "HH:MM" | null,
  "requested_date": "YYYY-MM-DD" | null,
  "duration_minutes": int | null,
  "guest_count": int,
  "has_agu_id": bool | null,
  "has_health_report": bool | null,
  "has_sweat_towel": bool | null,
  "has_clean_indoor_shoes": bool | null,
  "has_galoshes": bool | null,
  "items_brought": ["terlik" | "atlet" | "islak_kiyafet" | "disarida_giyilmis_ayakkabi" | "su_disinda_yiyecek_icecek"]
}
"""


AYLAR = ["ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül", "ekim", "kasım", "aralık"]
GUNLER = ["pazartesi", "salı", "çarşamba", "perşembe", "cuma", "cumartesi", "pazar"]
OCCUPANCY_WORDS = ("dolu", "boş", "bos", "kalabalık", "yoğun", "müsait", "doluluk", "kaç kişi",
                   "busy", "crowded", "full", "free", "available", "empty", "occupancy", "how many people")
MONTHS_EN = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
             "october", "november", "december"]
DAYS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def parse_turkish_date(q: str, today: date) -> str | None:
    """'bugün', 'yarın', 'öbür gün', gün adı, '15 Nisan', '15.04.2027' veya '2027-04-15' -> YYYY-MM-DD."""
    q = q.lower()
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", q)
    if m:
        return m.group(0)
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", q)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    m = re.search(r"\b(\d{1,2})\s+(" + "|".join(AYLAR) + r")\w*(?:\s+(\d{4}))?", q)
    if m:
        year = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(year, AYLAR.index(m.group(2)) + 1, int(m.group(1)))
        except ValueError:
            return None
        if not m.group(3) and d < today:
            d = d.replace(year=d.year + 1)
        return d.isoformat()
    month_names = "|".join(MONTHS_EN)
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(" + month_names + r")(?:\s+(\d{4}))?", q) or \
        re.search(r"\b(" + month_names + r")\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?", q)
    if m:
        g = m.groups()
        day_s, mon_s = (g[0], g[1]) if g[0].isdigit() else (g[1], g[0])
        year = int(g[2]) if g[2] else today.year
        try:
            d = date(year, MONTHS_EN.index(mon_s) + 1, int(day_s))
        except ValueError:
            return None
        if not g[2] and d < today:
            d = d.replace(year=d.year + 1)
        return d.isoformat()
    if "day after tomorrow" in q:
        return (today + timedelta(days=2)).isoformat()
    if "tomorrow" in q:
        return (today + timedelta(days=1)).isoformat()
    if "today" in q or "tonight" in q or "this evening" in q:
        return today.isoformat()
    for i, name in enumerate(DAYS_EN):
        if re.search(r"\b" + name, q):
            return (today + timedelta(days=(i - today.weekday()) % 7)).isoformat()
    if "öbür gün" in q or "ertesi gün" in q:
        return (today + timedelta(days=2)).isoformat()
    if "yarın" in q:
        return (today + timedelta(days=1)).isoformat()
    if "bugün" in q or "bu akşam" in q:
        return today.isoformat()
    # longest names first so "cumartesi" is not read as "cuma"
    for name in sorted(GUNLER, key=len, reverse=True):
        if re.search(r"\b" + name, q):
            ahead = (GUNLER.index(name) - today.weekday()) % 7
            return (today + timedelta(days=ahead)).isoformat()
    return None


def _fallback_extract(user_query: str, today: date | None = None) -> Dict[str, Any]:
    today = today or date.today()
    q = user_query.lower()
    facility = "fitness_center"
    dorm = "yurt" in q or "dorm" in q
    football = any(w in q for w in ("halı saha", "futbol", "football", "soccer", "pitch"))
    basket = "basketbol" in q or "basketball" in q
    tennis = "tenis" in q or "tennis" in q
    if "masa tenisi" in q or "table tennis" in q or "ping pong" in q:
        facility = "table_tennis"
    elif dorm and football:
        facility = "dorm_football_pitch"
    elif dorm and basket:
        facility = "dorm_basketball_court"
    elif dorm and tennis:
        facility = "dorm_tennis_court"
    elif football:
        facility = "football_pitch"
    elif tennis:
        facility = "tennis_court"
    elif basket or "voleybol" in q or "volleyball" in q:
        facility = "multi_purpose_court"
    elif "badminton" in q:
        facility = "badminton_area"
    elif "bilardo" in q or "billiard" in q or "pool table" in q:
        facility = "billiards"

    time_match = re.search(r"\b(\d{1,2}[:.]\d{2})\b", q)
    requested_time = time_match.group(1).replace(".", ":") if time_match else None
    if requested_time and len(requested_time) == 4:
        requested_time = "0" + requested_time

    dur_match = re.search(r"(\d+)\s*(?:dakika|dk|minutes?|mins?)\b", q)
    duration_minutes = int(dur_match.group(1)) if dur_match else None

    guest_match = re.search(r"(\d+)\s*(?:misafir|arkadaş|guests?|friends?)", q)
    guest_count = int(guest_match.group(1)) if guest_match else 0

    items_brought = []
    if "terlik" in q or "slipper" in q or "flip-flop" in q:
        items_brought.append("terlik")
    if "atlet" in q or "tank top" in q or "undershirt" in q:
        items_brought.append("atlet")
    if any(w in q for w in ("kahve", "kola", "yiyecek", "yemek", "coffee", "coke", "food", "snack")):
        items_brought.append("su_disinda_yiyecek_icecek")

    requested_date = parse_turkish_date(q, today)
    asks_occupancy = any(w in q for w in OCCUPANCY_WORDS)
    has_sweat_towel = False if any(w in q for w in ("havlusuz", "havlu yok", "without a towel", "no towel", "without towel")) else None
    has_agu_id = False if any(w in q for w in ("kimliksiz", "kimliğim yok", "without my id", "without an id", "no id card", "without id")) else None
    has_health_report = False if any(w in q for w in ("sağlık raporu yok", "raporsuz", "no health report", "without a health report")) else None
    is_cancel = "iptal" in q or "cancel" in q
    is_reserve = any(w in q for w in ("rezervasyon", "kirala", "book", "reserve", "rent")) or is_cancel

    has_structured_check = any([
        requested_time is not None,
        duration_minutes is not None,
        guest_count > 0,
        bool(items_brought),
        has_sweat_towel is False,
        has_agu_id is False,
        has_health_report is False,
        is_cancel,
    ])

    if asks_occupancy:
        query_type = "OCCUPANCY"
    else:
        query_type = "RULE_CHECK" if has_structured_check else "POLICY_QA"
    return {
        "query_type": query_type,
        "facility": facility,
        "action": "cancel" if is_cancel else ("reserve" if is_reserve else "use"),
        "requested_time": requested_time,
        "requested_date": requested_date,
        "duration_minutes": duration_minutes,
        "guest_count": guest_count,
        "has_sweat_towel": has_sweat_towel,
        "has_agu_id": has_agu_id,
        "has_health_report": has_health_report,
        "items_brought": items_brought,
    }


def extract_request_params(user_query: str, client: Any = None, today: date | None = None) -> Dict[str, Any]:
    today = today or date.today()
    if client is not None:
        raw = _call_gemini_with_fallback(
            client,
            contents=f"Bugünün tarihi: {today.isoformat()} ({GUNLER[today.weekday()]})\nSoru: {user_query}",
            config=types.GenerateContentConfig(
                system_instruction=EXTRACTION_SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        if raw:
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                pass
    return _fallback_extract(user_query, today)


# --- 3. Kaynaklı Yanıt Üretimi ---
RESPONSE_SYSTEM_PROMPT = """
Sen AGÜ Sümer Kampüsü Spor Tesisleri Karar Destek Asistanısın.
Kurallar:
1. Kural motorunun verdiği `status` (PERMITTED / DENIED / ESCALATE) kararını ASLA değiştirme.
2. `ESCALATE` durumunda kesinlikle sayısal tahminde bulunma; kullanıcıyı booked.agu.edu.tr veya spor@agu.edu.tr adresine yönlendir.
3. Her yanıtta ilgili bölüm/madde numarasına atıf yap.
4. Doluluk tahmini verilmişse bunun bir TAHMİN olduğunu söyle; sayıları değiştirme, bir seansı asla kesin "boş" veya "dolu" diye ilan etme. Kesin müsaitlik için booked.agu.edu.tr'ye yönlendir. Kapalı (turnuva) seansları kapalı olarak bildir.
5. Yanıtı mesajda belirtilen dilde (Türkçe ya da İngilizce) yaz.
6. Yanıtın sonunda sistemin yalnızca bilgilendirme amaçlı olduğunu ve resmi rezervasyonların booked.agu.edu.tr üzerinden yapılması gerektiğini belirt.
"""


def generate_grounded_response(
    user_query: str,
    query_type: str,
    rule_result: Dict[str, Any] | None,
    rag_clauses: List[Dict[str, str]],
    client: Any = None,
    occupancy_result: Dict[str, Any] | None = None,
    lang: str = "tr",
) -> str:
    if client is not None:
        prompt = (
            f"Yanıt dili: {'English' if lang == 'en' else 'Türkçe'}\n"
            f"Kullanıcı Sorusu: {user_query}\n"
            f"Soru Tipi: {query_type}\n\n"
            f"Deterministik Kural Motoru Çıktısı:\n{json.dumps(rule_result, ensure_ascii=False, indent=2)}\n\n"
            f"Doluluk Tahmini (model çıktısı, kesin değil):\n{json.dumps(occupancy_result, ensure_ascii=False, indent=2)}\n\n"
            f"İlgili Bilgi Tabanı Maddeleri (RAG):\n{json.dumps(rag_clauses, ensure_ascii=False, indent=2)}"
        )
        text = _call_gemini_with_fallback(
            client,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=RESPONSE_SYSTEM_PROMPT,
                temperature=0.2,
            ),
        )
        if text:
            return text

    lines: List[str] = []
    if occupancy_result is not None:
        lines.extend(format_occupancy(occupancy_result, lang))
    if rule_result is not None:
        lines.append(t("r_decision", lang, s=rule_result["status"], f=rule_result["facility"]))
        if rule_result["violations"]:
            lines.append(t("r_violations", lang))
            for v in rule_result["violations"]:
                lines.append(f"- [{v['article']}] {v['reason']}")
        if rule_result["escalations"]:
            lines.append(t("r_escalations", lang))
            for e in rule_result["escalations"]:
                lines.append(f"- [{e['article']}] {e['reason']}")
        if rule_result.get("missing_info"):
            lines.extend(f"- {m}" for m in rule_result["missing_info"])
        elif not rule_result["violations"] and not rule_result["escalations"]:
            lines.append(t("r_ok", lang))
    elif occupancy_result is None:
        lines.append(t("r_kb", lang))

    if rag_clauses:
        lines.append(t("r_clauses", lang))
        for c in rag_clauses:
            lines.append(f"- **{c['article']}:** {c['text']}")

    lines.append(t("r_note", lang))
    # Markdown: separate blocks with blank lines so headings and notes don't merge into one paragraph or bullet
    out: List[str] = []
    for line in lines:
        if out and not (out[-1].startswith("- ") and line.startswith("- ")):
            out.append("")
        out.append(line)
    return "\n".join(out)


def format_occupancy(occ: Dict[str, Any], lang: str = "tr") -> List[str]:
    if occ["status"] != "OK":
        return [t("o_head", lang, r=occ["reason"])]
    lines = [t("o_title", lang, f=occ["facility"], d=occ["date"], p=occ["period"])]
    for s in occ["slots"]:
        lines.append(f"- {s['slot']}: {s['text']}")
    if occ["least_busy_slot"] and len(occ["slots"]) > 1:
        lines.append(t("o_least", lang, s=occ["least_busy_slot"]))
    lines.append(t("o_note", lang))
    return lines


def run_pipeline(
    user_query: str,
    engine: SportsRuleEngine,
    client: Any = None,
    forecaster: OccupancyForecaster | None = None,
    today: date | None = None,
    lang: str = "tr",
) -> str:
    rag_clauses = retrieve_relevant_clauses(user_query, lang=lang)
    params = extract_request_params(user_query, client=client, today=today)
    query_type = params.get("query_type", "RULE_CHECK")
    occupancy_result = None
    if query_type == "OCCUPANCY":
        if forecaster is not None:
            occupancy_result = forecaster.lookup(params.get("facility"), params.get("requested_date"),
                                                 params.get("requested_time"), lang=lang)
        else:
            occupancy_result = {"status": "NO_FORECAST", "reason": t("o_unavailable", lang)}
    # Rule engine runs for rule checks, and for occupancy questions that name a time (e.g. tournament closures)
    rule_result = None
    if query_type == "RULE_CHECK" or (query_type == "OCCUPANCY" and params.get("requested_time")):
        rule_result = engine.evaluate(params, lang=lang)
    return generate_grounded_response(user_query, query_type, rule_result, rag_clauses, client=client,
                                      occupancy_result=occupancy_result, lang=lang)


def load_forecaster() -> OccupancyForecaster | None:
    path = Path(__file__).with_name("data") / "forecast.csv"
    return OccupancyForecaster(path) if path.exists() else None


def main() -> None:
    parser = argparse.ArgumentParser(description="AGÜ Spor Tesisleri Hibrit Asistan Prototipi")
    parser.add_argument("--demo", action="store_true", help="Örnek senaryoları çalıştırır")
    args = parser.parse_args()

    rules_file = Path(__file__).with_name("rules.json")
    engine = SportsRuleEngine(str(rules_file))
    forecaster = load_forecaster()

    api_key = os.getenv("GEMINI_API_KEY")
    client = create_gemini_client(api_key)
    mode = f"Gemini API ({MODEL_CANDIDATES[0]})" if client else "Çevrimdışı Test Modu (GEMINI_API_KEY ayarlı değil)"
    print(f"Çalışma Modu: {mode}\n")

    if args.demo:
        samples = [
            "Saat 18:00 için Fitness Merkezi rezervasyonu yapabilir miyim?",
            "Saat 20:30 için halı saha rezervasyonu yapabilir miyim?",
            "Saat 20:00 için voleybol kortu kiralayabilir miyim?",
            "İçerde yüksek sesle konuşabilir miyim?",
            "15 Nisan 2027'de halı saha ne kadar dolu olur?",
        ]
        for q in samples:
            print(f"Soru: {q}")
            print(run_pipeline(q, engine, client, forecaster))
            print("-" * 60)
        return

    while True:
        try:
            user_query = input("\nSorunuz (çıkmak için 'q'): ").strip()
        except EOFError:
            break
        if not user_query or user_query.lower() == "q":
            break
        print("\n" + run_pipeline(user_query, engine, client, forecaster))


if __name__ == "__main__":
    main()