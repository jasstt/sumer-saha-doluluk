import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional


REQ_MAP_TR = {
    "galoshes_required": ("has_galoshes", "Salona girerken mutlaka galoş giyilmelidir."),
    "agu_id_card_required": ("has_agu_id", "Üniversite kimlik kartı bulundurulmalıdır; kimliksiz AGÜ mensubu salona alınmaz."),
    "clean_indoor_shoes_required": ("has_clean_indoor_shoes", "Dışarıda giyilen spor ayakkabıları salonda kullanılamaz; temiz salon ayakkabısı zorunludur."),
    "sweat_towel_required": ("has_sweat_towel", "Spor esnasında ter havlusu bulundurulması zorunludur; havlusuz cihaz kullanımına izin verilmez."),
    "health_report_required": ("has_health_report", "Spor Merkezi'ni kullanacak her üyenin geçerli sağlık raporunu ibraz etmesi zorunludur."),
}
REQ_MAP_EN = {
    "galoshes_required": ("has_galoshes", "Shoe covers (galoshes) must be worn when entering the hall."),
    "agu_id_card_required": ("has_agu_id", "You must carry your university ID card; AGÜ members without an ID are not admitted."),
    "clean_indoor_shoes_required": ("has_clean_indoor_shoes", "Sports shoes worn outside cannot be used in the hall; clean indoor shoes are required."),
    "sweat_towel_required": ("has_sweat_towel", "A sweat towel is required during exercise; equipment cannot be used without one."),
    "health_report_required": ("has_health_report", "Every member using the Sports Centre must present a valid health report."),
}
ITEM_EN = {
    "terlik": "slippers", "atlet": "a sleeveless undershirt", "islak_kiyafet": "wet clothes",
    "disarida_giyilmis_ayakkabi": "shoes worn outside", "su_disinda_yiyecek_icecek": "food or drinks other than water",
}


def _msg(rule: Dict[str, Any], lang: str) -> str:
    return rule.get("message_en", rule["message"]) if lang == "en" else rule["message"]


class SportsRuleEngine:
    """Deterministic rule-based verification layer grounded in AGU Official Knowledge Base."""

    def __init__(self, rules_path: str = "rules.json") -> None:
        path = Path(rules_path)
        if not path.exists():
            raise FileNotFoundError(f"Rules file not found: {rules_path}")
        with path.open("r", encoding="utf-8") as f:
            self.config: Dict[str, Any] = json.load(f)
        self.metadata = self.config.get("metadata", {})
        self.facilities = self.config.get("facilities", {})
        self.escalation_rules = self.config.get("escalation_rules", {})
        self.tournament = self.config.get("tournament_closures")

    def evaluate(self, request: Dict[str, Any], lang: str = "tr") -> Dict[str, Any]:
        """
        Evaluates a structured user request against official AGU Sümer Campus rules.

        Returns status:
          - 'PERMITTED': All checked deterministic constraints pass.
          - 'DENIED': One or more hard rules are violated.
          - 'ESCALATE': Topic is out of official document scope (e.g. guest quotas,
                        cancellation windows) -> direct to portal/email.
          - 'NEEDS_INFO': Required facility key is missing or unknown.
        """
        facility_key = request.get("facility")
        if not facility_key or facility_key not in self.facilities:
            return {
                "status": "NEEDS_INFO",
                "facility": facility_key,
                "violations": [],
                "escalations": [],
                "missing_info": [
                    (f"Geçerli bir tesis seçilmelidir: {', '.join(self.facilities.keys())}" if lang == "tr"
                     else f"Please choose a valid facility: {', '.join(self.facilities.keys())}")
                ],
                "advisory_notice": self.metadata.get("advisory_disclaimer"),
                "official_portal_url": self.metadata.get("official_portal_url"),
                "official_email": self.metadata.get("official_email"),
            }

        facility = self.facilities[facility_key]
        violations: List[Dict[str, str]] = []
        escalations: List[Dict[str, str]] = []

        action = request.get("action", "use")
        requested_time = request.get("requested_time")
        requested_date = request.get("requested_date")
        duration = request.get("duration_minutes")
        guest_count = request.get("guest_count") or 0

        # 1. Section 4 Escalation: Off-Campus Guests
        if guest_count > 0:
            esc = self.escalation_rules["off_campus_guests"]
            escalations.append({
                "rule_id": "off_campus_guests",
                "article": esc["article"],
                "reason": _msg(esc, lang),
            })

        # 2. Section 4 Escalation: Cancellation Windows
        if action == "cancel":
            esc = self.escalation_rules["cancellation_windows"]
            escalations.append({
                "rule_id": "cancellation_windows",
                "article": esc["article"],
                "reason": _msg(esc, lang),
            })

        # 3. Section 2: Fixed Reservation Slots & 90-Min Duration Check
        allowed_slots: Optional[List[str]] = facility.get("allowed_start_times")
        fixed_duration: Optional[int] = facility.get("session_duration_minutes")
        final_end: Optional[str] = facility.get("final_session_end_time")

        if requested_time:
            if allowed_slots is not None:
                if requested_time not in allowed_slots:
                    end_note = (
                        f" (son seans {allowed_slots[-1]} - {final_end})"
                        if final_end
                        else ""
                    )
                    violations.append({
                        "rule_id": "invalid_start_slot",
                        "article": "Section 2 (Allowed Start Times)",
                        "reason": (
                            f"{facility['display_name']} için yalnızca şu başlangıç saatleri seçilebilir: "
                            f"{', '.join(allowed_slots)}{end_note}. "
                            f"İstenen saat ({requested_time}) uygun değildir."
                        ) if lang == "tr" else (
                            f"{facility['display_name']} can only be booked at these start times: "
                            f"{', '.join(allowed_slots)}{end_note.replace('son seans', 'last session')}. "
                            f"The requested time ({requested_time}) is not available."
                        ),
                    })
            else:
                esc = self.escalation_rules["outdoor_time_slots"]
                escalations.append({
                    "rule_id": "outdoor_time_slots",
                    "article": esc["article"],
                    "reason": _msg(esc, lang),
                })

        # 3b. Tournament months: evening field sessions are closed (October & April)
        t = self.tournament
        if t and requested_time and requested_date and facility_key in t["facilities"]:
            try:
                month = date.fromisoformat(requested_date).month
            except ValueError:
                month = None
            if month in t["months"] and requested_time in t["closed_start_times"]:
                violations.append({
                    "rule_id": "tournament_closed_slot",
                    "article": t["article"] if lang == "tr" else t.get("article_en", t["article"]),
                    "reason": _msg(t, lang),
                })

        if duration is not None and fixed_duration is not None:
            if duration != fixed_duration:
                violations.append({
                    "rule_id": "fixed_session_duration",
                    "article": "Section 2 (Session Duration)",
                    "reason": (
                        f"{facility['display_name']} rezervasyonları sabit {fixed_duration} dakika "
                        f"(1 saat 30 dakika) olarak yapılır (istenen: {duration} dk)."
                    ) if lang == "tr" else (
                        f"{facility['display_name']} bookings are always {fixed_duration} minutes "
                        f"(1 h 30 min) long (requested: {duration} min)."
                    ),
                })

        # 4. Section 3: Mandatory Requirements (Article 1 - 23)
        req_map = REQ_MAP_TR if lang == "tr" else REQ_MAP_EN
        mandatory_cfg = facility.get("mandatory_requirements", {})
        for rule_key, (req_field, err_msg) in req_map.items():
            rule_obj = mandatory_cfg.get(rule_key)
            if rule_obj and rule_obj.get("value"):
                if request.get(req_field) is False:
                    violations.append({
                        "rule_id": rule_key,
                        "article": rule_obj["article"],
                        "reason": err_msg,
                    })

        # 5. Section 3: Prohibited Items (Article 3, 6, 15)
        prohibited_cfg = facility.get("prohibited_items", {})
        banned = set(prohibited_cfg.get("items", []))
        for item in request.get("items_brought", []):
            if item in banned:
                violations.append({
                    "rule_id": f"prohibited_item_{item}",
                    "article": prohibited_cfg.get("article", "Article 6, 15"),
                    "reason": (f"'{item}' ile tesise giriş/kullanım yasaktır." if lang == "tr"
                               else f"Entering or using the facility with {ITEM_EN.get(item, item)} is not allowed."),
                })

        # Final Decision Priority: DENIED > ESCALATE > PERMITTED
        if violations:
            status = "DENIED"
        elif escalations:
            status = "ESCALATE"
        else:
            status = "PERMITTED"

        return {
            "status": status,
            "facility": facility["display_name"],
            "location": facility["location"],
            "violations": violations,
            "escalations": escalations,
            "advisory_notice": self.metadata.get("advisory_disclaimer"),
            "official_portal_url": self.metadata.get("official_portal_url"),
            "official_email": self.metadata.get("official_email"),
        }


if __name__ == "__main__":
    engine = SportsRuleEngine(str(Path(__file__).with_name("rules.json")))

    tests = [
        ("Test 1: Fitness 18:00 (Geçersiz Saat)", {
            "facility": "fitness_center",
            "action": "reserve",
            "requested_time": "18:00",
        }),
        ("Test 2: Halı Saha 20:30, 90 dk (İzinli)", {
            "facility": "football_pitch",
            "action": "reserve",
            "requested_time": "20:30",
            "duration_minutes": 90,
        }),
        ("Test 3: Voleybol/Tenis Kortu 20:00 (Geçersiz Saat)", {
            "facility": "multi_purpose_court",
            "action": "reserve",
            "requested_time": "20:00",
        }),
        ("Test 4: Halı Saha 19:00, 2 Misafir (Section 4 Escalate)", {
            "facility": "football_pitch",
            "action": "reserve",
            "requested_time": "19:00",
            "guest_count": 2,
        }),
        ("Test 5: Halı Saha 15 Nisan 2027 19:00 (Turnuva - Kapalı)", {
            "facility": "football_pitch",
            "action": "reserve",
            "requested_time": "19:00",
            "requested_date": "2027-04-15",
        }),
    ]

    for title, payload in tests:
        print(f"--- {title} ---")
        print(json.dumps(engine.evaluate(payload), ensure_ascii=False, indent=2))
        print()