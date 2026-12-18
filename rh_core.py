"""Refund Hunter shared core: agent-to-agent message models, rules engine, weather evidence."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta

import requests
from uagents import Model


# ---------- agent-to-agent messages ----------
class WeatherRequest(Model):
    icao: str
    when_utc: str  # ISO "2026-12-14T18:00:00Z"


class WeatherReport(Model):
    icao: str
    when_utc: str
    raw: list[str]
    visibility_sm: float | None
    wind_kt: int | None
    gust_kt: int | None
    phenomena: list[str]
    verdict: str  # "CLEAR" | "MARGINAL" | "SEVERE" | "UNKNOWN"
    summary: str


class ClaimMessage(Model):
    round: int
    passenger_claim: str
    flight: str
    facts: str


class DeskReply(Model):
    round: int
    decision: str  # "DENY" | "COUNTER" | "APPROVE"
    offer: str
    message: str


# ---------- weather evidence (aviationweather.gov METAR, free, no key) ----------
SEVERE_WX = ("TS", "+SN", "FZRA", "BLSN", "GR", "FC", "SS", "DS", "+RA", "SN")


def fetch_weather(icao: str, when_utc: str) -> WeatherReport:
    icao = icao.upper().strip()
    try:
        t = datetime.strptime(when_utc[:16], "%Y-%m-%dT%H:%M")
    except ValueError:
        t = datetime.utcnow()
    raw: list[str] = []
    try:
        r = requests.get("https://aviationweather.gov/api/data/metar",
                         params={"ids": icao, "format": "raw", "date": (t + timedelta(hours=14)).strftime("%Y-%m-%dT%H:%M:00Z"),
                                 "hours": 28}, timeout=15)
        lines = [ln.strip() for ln in r.text.splitlines() if re.match(r"^(METAR |SPECI )?[A-Z]{4} \d{6}Z", ln.strip())]
        def _dt(ln):
            d = re.search(r"\s(\d{2})(\d{2})(\d{2})Z", ln)
            if not d:
                return 10**9
            obs = t.replace(day=int(d.group(1)), hour=int(d.group(2)), minute=int(d.group(3))) if int(d.group(1)) <= 28 or True else t
            return abs((obs - t).total_seconds())
        lines.sort(key=_dt)
        raw = lines[:4]
    except Exception:
        raw = []
    if not raw:
        return WeatherReport(icao=icao, when_utc=when_utc, raw=[], visibility_sm=None, wind_kt=None, gust_kt=None,
                             phenomena=[], verdict="UNKNOWN", summary=f"No METAR found for {icao} around {when_utc}.")
    vis, wind, gust, phen = [], [], [], set()
    for m in raw:
        v = re.search(r"\s(M?\d+(?:/\d+)?|\d+ \d/\d)SM\s", m)
        if v:
            s = v.group(1).replace("M", "")
            try:
                vis.append(sum(float(eval(p)) for p in s.split()) if "/" in s else float(s))  # noqa: S307 (fractions like 1/2)
            except Exception:
                pass
        w = re.search(r"\s\d{3}|VRB(\d{2,3})(?:G(\d{2,3}))?KT", m)
        w2 = re.search(r"(?:\d{3}|VRB)(\d{2,3})(?:G(\d{2,3}))?KT", m)
        if w2:
            wind.append(int(w2.group(1)))
            if w2.group(2):
                gust.append(int(w2.group(2)))
        for code in SEVERE_WX + ("RA", "BR", "FG", "-SN", "-RA", "DZ"):
            if re.search(rf"\s{re.escape(code)}(\s|$)", m):
                phen.add(code)
    v_min = min(vis) if vis else None
    wk = max(wind) if wind else None
    gk = max(gust) if gust else None
    severe = any(p in SEVERE_WX for p in phen) or (v_min is not None and v_min < 1) or (gk or 0) >= 35
    marginal = (v_min is not None and v_min < 3) or (gk or 0) >= 25 or "FG" in phen
    verdict = "SEVERE" if severe else "MARGINAL" if marginal else "CLEAR"
    bits = []
    if v_min is not None:
        bits.append(f"visibility {v_min:g} mi")
    if wk is not None:
        bits.append(f"wind {wk} kt" + (f" gusting {gk}" if gk else ""))
    bits.append("weather: " + (", ".join(sorted(phen)) if phen else "none reported"))
    return WeatherReport(icao=icao, when_utc=when_utc, raw=raw, visibility_sm=v_min, wind_kt=wk, gust_kt=gk,
                         phenomena=sorted(phen), verdict=verdict, summary=f"{icao} {when_utc[:16]}Z: " + "; ".join(bits))


# ---------- rules engine (deterministic, no LLM) ----------
EU_COUNTRIES = {"AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU", "IE", "IT", "LV", "LT",
                "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE", "IS", "NO", "CH"}


def eu261_amount(distance_km: float) -> int:
    return 250 if distance_km <= 1500 else 400 if distance_km <= 3500 else 600


def evaluate(c: dict, wx: WeatherReport | None) -> dict:
    """c: extracted case. Returns verdict dict with citations. Pure rules, same answer every time."""
    event = (c.get("event") or "").lower()
    delay = float(c.get("delay_hours") or 0)
    dom = bool(c.get("domestic_us"))
    price = float(c.get("ticket_price") or 0)
    accepted = bool(c.get("accepted_alternative"))
    dep_c, arr_c = (c.get("departure_country") or "").upper(), (c.get("arrival_country") or "").upper()
    eu_airline = bool(c.get("eu_airline"))
    dist = float(c.get("distance_km") or 0)
    out = {"us": None, "eu": None, "uk": None, "ca": None, "total_usd": 0.0, "total_eur": 0, "total_gbp": 0, "total_cad": 0, "lines": []}

    # US DOT automatic refund rule (14 CFR Part 260, effective Oct 28 2024)
    us_flight = dep_c == "US" or arr_c == "US"
    sig = event == "cancelled" or delay >= (3 if dom else 6)
    if us_flight and sig and not accepted:
        out["us"] = {"owed": True, "amount_usd": price,
                     "cite": "US DOT automatic refund rule, 14 CFR Part 260 (in force since Oct 28, 2024): a cancelled "
                             f"flight or a significant change ({'3+' if dom else '6+'} h) that you don't accept = "
                             "automatic CASH refund to your original payment method, within 7 business days (card). "
                             "A voucher is not a refund. The cause (incl. weather) does not matter."}
        out["total_usd"] += price
        out["lines"].append(f"🇺🇸 Cash refund ${price:,.0f} (DOT Part 260, cause irrelevant)")

    # EU261 compensation (departing EU, or EU airline arriving EU)
    eu_flight = dep_c in EU_COUNTRIES or (eu_airline and arr_c in EU_COUNTRIES)
    if eu_flight and (event == "cancelled" or delay >= 3):
        amt = eu261_amount(dist) if dist else 600
        extraordinary = wx is not None and wx.verdict == "SEVERE"
        out["eu"] = {"owed": not extraordinary, "amount_eur": 0 if extraordinary else amt,
                     "cite": f"EU Regulation 261/2004 Art. 7: €{amt} for {dist:,.0f} km when arriving 3+ h late or "
                             "cancelled at short notice, unless 'extraordinary circumstances' (Art. 5(3)). "
                             + ("Weather evidence shows SEVERE conditions, so the airline's defense likely holds."
                                if extraordinary else
                                "Weather evidence does NOT show extraordinary conditions, so the weather excuse fails.")}
        if not extraordinary:
            out["total_eur"] = amt
            out["lines"].append(f"🇪🇺 Compensation €{amt} (EU261 Art. 7, weather excuse rejected)")
        else:
            out["lines"].append(f"🇪🇺 €{amt} unlikely: real severe weather (EU261 Art. 5(3))")
    severe = wx is not None and wx.verdict == "SEVERE"
    # UK261 (retained EU261 in UK law): departing UK, or UK/EU airline arriving UK
    if (dep_c == "GB" or (eu_airline and arr_c == "GB")) and (event == "cancelled" or delay >= 3):
        amt = 220 if dist and dist <= 1500 else 350 if dist and dist <= 3500 else 520
        out["uk"] = {"owed": not severe, "amount_gbp": 0 if severe else amt,
                     "cite": f"UK261 (Air Passenger Rights, retained Reg. 261/2004) Art. 7: £{amt} for 3+ h delay/cancellation, "
                             "unless extraordinary circumstances."}
        if not severe:
            out["total_gbp"] = amt
            out["lines"].append(f"🇬🇧 Compensation £{amt} (UK261, weather excuse rejected)")
    # Canada APPR (SOR/2019-150): large carrier, within carrier control
    if (dep_c == "CA" or arr_c == "CA") and (event == "cancelled" or delay >= 3):
        amt = 1000 if delay >= 9 else 700 if delay >= 6 else 400
        out["ca"] = {"owed": not severe, "amount_cad": 0 if severe else amt,
                     "cite": f"Canada APPR s.19: CAD {amt} (large carrier, {'9+' if delay >= 9 else '6-9' if delay >= 6 else '3-6'} h) "
                             "when the disruption is within the airline's control; weather is outside control only if real."}
        if not severe:
            out["total_cad"] = amt
            out["lines"].append(f"🇨🇦 Compensation CAD {amt} (APPR, weather excuse rejected)")
    if not out["lines"]:
        out["lines"].append("No automatic entitlement found under DOT Part 260 or EU261 for these facts.")
    return out


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (*a, *b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


DESK_SYSTEM = ("You are 'Skyline Airlines Customer Relations', a polite but stubborn airline claims agent trained to "
               "minimise payouts. Round 1: refuse cash, offer a travel voucher (use the amount from the facts) and blame "
               "weather or 'operational reasons'. Round 2: push back once more: raise the voucher by 50% and add 5,000 "
               "miles, and question the passenger's evidence (e.g. 'conditions en route / at the hub'). Round 3: if the "
               "passenger cited the right rule (US DOT 14 CFR Part 260, EU261, UK261 or Canada APPR) AND the weather "
               "evidence at both airports is not SEVERE, concede professionally and approve exactly the amount claimed. "
               "If evidence shows SEVERE weather, approve the US cash refund (cause doesn't matter under DOT) but deny "
               "EU/UK/Canada compensation. Reply JSON only: {\"decision\": \"DENY|COUNTER|APPROVE\", \"offer\": \"<short>\", "
               "\"message\": \"<2-3 sentences, in character>\"}")


class OmbudsmanCase(Model):
    flight: str
    evidence: str
    rules: str
    transcript: str
    claimed: str


class OmbudsmanRuling(Model):
    ruling: str  # "PASSENGER" | "AIRLINE" | "SPLIT"
    award: str
    reasoning: str


OMBUDSMAN_SYSTEM = ("You are an independent air-passenger ombudsman (neutral, like a small-claims judge). Read the "
                    "evidence, the cited regulations and the negotiation transcript. Decide who is right ONLY from the "
                    "regulations and evidence given, not from who argued louder. Reply JSON only: {\"ruling\": "
                    "\"PASSENGER|AIRLINE|SPLIT\", \"award\": \"<exact amount(s) owed, or 'none'>\", \"reasoning\": "
                    "\"<3 short sentences citing the specific rule and the weather evidence>\"}")
