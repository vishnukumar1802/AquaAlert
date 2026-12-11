"""
AI helper for AquaAlert (all free options).

Provider is chosen with AI_PROVIDER in .env:
  ollama  – free, runs on your laptop (install from ollama.com, then `ollama pull llama3.2:3b`)
  gemini  – Google Gemini free tier (needs GEMINI_API_KEY)
  none    – no AI model; use the built-in rules only

Every function here has a rule-based fallback, so the project keeps working
if the AI model is not installed, not running, slow, or returns bad output.
Each function returns its result plus `used_ai` so the UI can say which one produced it.
"""
import json
import logging
import re
import time
from datetime import timedelta

import requests
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Low-level model call
# ---------------------------------------------------------------------------

_unavailable_until = 0.0  # after a connection failure, skip the AI for a minute so pages stay fast


def _call_ollama(prompt, want_json):
    body = {"model": settings.OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}}
    if want_json:
        body["format"] = "json"
    # (connect timeout, read timeout): fail fast if Ollama is not running, wait longer for the answer
    r = requests.post(f"{settings.OLLAMA_URL}/api/generate", json=body, timeout=(2, settings.AI_TIMEOUT_SECONDS))
    r.raise_for_status()
    return r.json()["response"]


def _call_gemini(prompt, want_json):
    if not settings.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is empty")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0.2}}
    if want_json:
        body["generationConfig"]["responseMimeType"] = "application/json"
    r = requests.post(
        url, json=body, headers={"x-goog-api-key": settings.GEMINI_API_KEY}, timeout=(5, settings.AI_TIMEOUT_SECONDS)
    )
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def call_model(prompt, want_json=False):
    """Return the model's text, or None if AI is off or anything goes wrong."""
    global _unavailable_until
    provider = settings.AI_PROVIDER
    if provider not in ("ollama", "gemini") or time.monotonic() < _unavailable_until:
        return None
    try:
        if provider == "ollama":
            return _call_ollama(prompt, want_json)
        return _call_gemini(prompt, want_json)
    except requests.ConnectionError as exc:
        _unavailable_until = time.monotonic() + 60
        logger.warning("AI provider %s not reachable, using rules for 60 s: %s", provider, exc)
    except Exception as exc:  # model missing, bad key, timeout, unexpected reply...
        logger.warning("AI provider %s failed: %s", provider, exc)
    return None


def _parse_json(text):
    if not text:
        return None
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.S)  # models sometimes wrap JSON in ``` fences
    try:
        return json.loads(match.group(0) if match else text)
    except (ValueError, AttributeError):
        return None


def ai_status():
    """Small status dict for the admin dashboard."""
    provider = settings.AI_PROVIDER
    status = {"provider": provider, "ready": False, "detail": ""}
    if provider == "ollama":
        try:
            r = requests.get(f"{settings.OLLAMA_URL}/api/tags", timeout=2)
            models = [m["name"] for m in r.json().get("models", [])]
            status["ready"] = any(m.split(":")[0] == settings.OLLAMA_MODEL.split(":")[0] for m in models)
            status["detail"] = (
                f"Model {settings.OLLAMA_MODEL} ready."
                if status["ready"]
                else f"Ollama is running but model {settings.OLLAMA_MODEL} is not pulled. Run: ollama pull {settings.OLLAMA_MODEL}."
            )
        except Exception:
            status["detail"] = "Ollama is not running – using built-in rules. Install it from ollama.com to enable AI."
    elif provider == "gemini":
        status["ready"] = bool(settings.GEMINI_API_KEY)
        status["detail"] = f"Gemini ({settings.GEMINI_MODEL})." if status["ready"] else "GEMINI_API_KEY is missing in .env."
    else:
        status["detail"] = "AI is turned off (AI_PROVIDER=none) – using built-in rules."
    return status


# ---------------------------------------------------------------------------
# 1. Voice / free text → case form fields
# ---------------------------------------------------------------------------

# Words are matched as whole words. English and Tanglish words (Latin letters) must match exactly;
# Tamil-script words may carry a suffix (தொட்டியில், கிணற்றில்), so only their start is checked.
# Workers often speak Tanglish, so each list has English, Tanglish (Tamil in English letters)
# and Tamil-script spellings, including English words the Tamil speech engine writes in Tamil letters.
TAMIL = "஀-௿"

MALE = [
    "male", "man", "boy", "son", "father", "husband", "grandfather", "brother", "he", "him", "his", "gents",
    "paiyan", "payyan", "magan", "makan", "aan", "aambala", "ambala", "appa", "thatha", "thaatha", "anna",
    "annan", "thambi", "purushan", "kanavar",
    "ஆண்", "மகன்", "அப்பா", "தாத்தா", "பையன்", "ஆம்பள", "ஆம்பளை", "அண்ணன்", "அண்ணா", "தம்பி", "கணவர்",
    "புருஷன்", "சிறுவன்", "பாய்",
]
FEMALE = [
    "female", "woman", "lady", "girl", "daughter", "mother", "wife", "grandmother", "sister", "she", "her", "ladies",
    "ponnu", "pennu", "penn", "magal", "makal", "amma", "paati", "paatti", "patti", "akka", "thangachi",
    "thangai", "pombala", "pombalai", "manaivi",
    "பெண்", "மகள்", "அம்மா", "பாட்டி", "சிறுமி", "பொண்ணு", "பொம்பள", "பொம்பளை", "அக்கா", "தங்கச்சி",
    "தங்கை", "மனைவி", "கேர்ள்", "லேடி",
]

# Extra words for each symptom, on top of the keywords stored with the symptom (admin can add more there).
SYMPTOM_EXTRA_WORDS = {
    "Diarrhoea": ["loose", "motion", "motions", "bedhi", "bethi", "pedhi", "vayitru pokku", "vayathu pokku",
                  "vayiru pokku", "லூஸ் மோஷன்", "லூஸ்மோஷன்", "மோஷன்", "பேதி", "வயித்துப்போக்கு",
                  "வயிற்று போக்கு"],
    "Vomiting": ["vaanthi", "vanthi", "vaandhi", "vandhi", "vomit", "vamit", "வாமிட்", "வாந்தி"],
    "Fever": ["kaichal", "kaaichal", "kaychal", "juram", "jwaram", "suram", "fever", "ஜுரம்", "ஜூரம்", "சுரம்",
              "ஃபீவர்", "பீவர்", "காய்ச்சல்"],
    "Abdominal pain": ["vayiru vali", "vayitru vali", "vayathu vali", "vayithu vali", "stomach vali",
                       "stomach pain", "வயிறு வலி", "வயித்து வலி", "வயிற்றுவலி", "ஸ்டமக் பெயின்"],
    "Nausea": ["kumattal", "kumatal", "kumattu", "குமட்டல்", "குமட்டுது"],
    "Dehydration": ["sorvu", "sorva", "soarvu", "romba weak", "romba tired", "thanni satthu", "dehydrate",
                    "சோர்வு", "சோர்வா", "டிஹைட்ரேஷன்"],
    "Jaundice": ["manjal kamalai", "manjal kaamaalai", "manjal kaamalai", "kannu manjal", "காமாலை",
                 "மஞ்சள் காமாலை"],
    "Blood in stool": ["ratham", "rattham", "blood motion", "blood", "ரத்தம்", "இரத்தம்", "ப்ளட்"],
}

SOURCE_TYPE_WORDS = {
    "tank": ["tank", "overhead", "thotti", "thottila", "thottiyila", "thottiyil", "tankla",
             "தொட்டி", "டேங்க்", "டாங்க்", "ஓவர்ஹெட்", "மேல்நிலை"],
    "borewell": ["borewell", "bore well", "bore", "borela", "boring", "ஆழ்துளை", "போர்வெல்", "போர்", "போரிங்"],
    "handpump": ["hand pump", "handpump", "pump", "adi pump", "adi pambu", "pambu", "pumpla",
                 "அடி பம்பு", "கை பம்பு", "பம்பு", "பம்ப்", "ஹேண்ட் பம்ப்"],
    "openwell": ["open well", "well", "kinaru", "kenaru", "kinathu", "kinatru", "kinathula", "கிணறு", "கிணற்",
                 "கிணத்து"],
    "river": ["river", "canal", "aatru", "aathu", "vaaikkal", "vaikal", "ஆற்று", "ஆத்து", "கால்வாய்"],
    "pond": ["pond", "lake", "kulam", "kolam", "eri", "yeri", "குளம்", "குளத்து", "ஏரி"],
    "piped": ["pipe", "tap", "piped", "kuzhai", "kozhai", "pipela", "tapla", "குழாய்", "பைப்", "டேப்"],
}

EXPOSURE_WORDS = [
    "outside food", "hotel", "street food", "function", "marriage", "wedding", "festival", "party", "restaurant",
    "kalyanam", "kalyaanam", "virundhu", "virunthu", "thiruvizha", "kovil", "kadai saapadu",
    "veliya saapadu", "veliya saapitom", "veliya saapittan", "biryani", "parotta",
    "விருந்து", "ஹோட்டல்", "திருமணம்", "கல்யாணம்", "திருவிழா", "கோவில்", "கடை சாப்பாடு", "பங்ஷன்", "பிரியாணி",
]

AGE_UNIT = r"(?:years?|yrs?|year-old|ஆண்டு|வயது|வயசு|வயசான|vayasu|vayasaana|vayadhu|vayathu)"

# Number words (English, Tanglish, Tamil) for "2 days", "rendu naala", "இரண்டு நாட்களாக".
NUMBER_WORDS = {
    "one": 1, "oru": 1, "onnu": 1, "ஒரு": 1, "ஒன்று": 1, "ஒண்ணு": 1,
    "two": 2, "rendu": 2, "irandu": 2, "randu": 2, "இரண்டு": 2, "ரெண்டு": 2,
    "three": 3, "moonu": 3, "munu": 3, "moondru": 3, "மூன்று": 3, "மூணு": 3,
    "four": 4, "naalu": 4, "nalu": 4, "naangu": 4, "நான்கு": 4, "நாலு": 4,
    "five": 5, "anju": 5, "ainthu": 5, "aindhu": 5, "ஐந்து": 5, "அஞ்சு": 5,
    "six": 6, "aaru": 6, "ஆறு": 6,
    "seven": 7, "ezhu": 7, "elu": 7, "ஏழு": 7,
}
DAY_WORDS = (r"(?:days?|naal|naala|naalaa|naalaga|naalaaga|naatkal|naatkalaaga|naalave"
             r"|நாள்|நாளா|நாளாக|நாளாய்|நாட்கள்|நாட்களாக|நாட்களா)")

DAY_BEFORE_YESTERDAY = ["day before yesterday", "munthanaal", "munthanal", "munthaanaal", "munthanam",
                        "முந்தாநாள்", "முந்தா நாள்", "நேற்று முன்தினம்", "நேத்து முன்தினம்"]
YESTERDAY = ["yesterday", "last night", "nethu", "nethiku", "nethikku", "netru", "nettu", "neththu",
             "நேற்று", "நேத்து", "நேத்திக்கு"]
TODAY = ["today", "this morning", "innaiku", "inniku", "innaikku", "innikku", "inaiku", "indru", "kaalaila",
         "kaalayila", "இன்று", "இன்னைக்கு", "இன்னிக்கு", "காலையில"]
WEEK = ["a week", "one week", "oru vaaram", "oru varam", "ஒரு வாரம்"]


def _word_pattern(word, whole=False):
    """Regex for a word or phrase: exact for Latin words; for Tamil script the start is checked,
    and the end too when `whole` is set (otherwise suffixes such as -இல், -ஆக are allowed)."""
    pattern = rf"(?<![\w{TAMIL}]){re.escape(word)}"
    if whole or not re.search(f"[{TAMIL}]", word):
        pattern += rf"(?![\w{TAMIL}])"
    return pattern


def _find(words, text, whole=False):
    """Position of the earliest word from `words` found in `text`, or -1."""
    best = -1
    for w in words:
        m = re.search(_word_pattern(w, whole), text)
        if m and (best == -1 or m.start() < best):
            best = m.start()
    return best


def _onset_days(low):
    """How many days ago the symptoms started, or None."""
    if _find(DAY_BEFORE_YESTERDAY, low) >= 0:
        return 2
    if _find(YESTERDAY, low) >= 0:
        return 1
    if _find(TODAY, low) >= 0:
        return 0
    m = re.search(rf"(\d{{1,2}})\s*{DAY_WORDS}", low)
    if m:
        return int(m.group(1))
    numbers = "|".join(sorted((re.escape(w) for w in NUMBER_WORDS), key=len, reverse=True))
    m = re.search(rf"(?<![\w{TAMIL}])({numbers})\s*{DAY_WORDS}", low)
    if m:
        return NUMBER_WORDS[m.group(1)]
    if _find(WEEK, low) >= 0:
        return 7
    return None


def _rule_based_extract(text, symptoms, sources):
    low = text.lower()
    today = timezone.localdate()
    out = {}

    m = (re.search(rf"(\d{{1,3}})\s*(?:-|\s)?{AGE_UNIT}", low)
         or re.search(r"\bage\s*(?:is|:)?\s*(\d{1,3})", low)
         or re.search(r"(?:vayasu|vayathu|vayadhu|வயது|வயசு)\s*(?:is|:)?\s*(\d{1,3})", low))
    if m and 0 < int(m.group(1)) < 120:
        out["age"] = int(m.group(1))

    # Gender words must be whole words (ஆண் = male, but not ஆண்டு = year).
    female, male = _find(FEMALE, low, whole=True), _find(MALE, low, whole=True)
    if female >= 0 and (male < 0 or female < male):
        out["gender"] = "F"
    elif male >= 0:
        out["gender"] = "M"

    found = []
    for s in symptoms:
        words = [s.name.lower()] + [w.strip().lower() for w in s.keywords.split(",") if w.strip()]
        if any(w and w in low for w in words) or _find(SYMPTOM_EXTRA_WORDS.get(s.name, []), low) >= 0:
            found.append(s.id)
    out["symptoms"] = found

    days = _onset_days(low)
    if days is not None and days <= 30:
        out["onset_date"] = (today - timedelta(days=days)).isoformat()

    matched = []
    for src in sources:
        short = src.code.split("-")[-1].lower()
        name_hit = src.name.lower() in low or src.code.lower() in low or re.search(rf"\b{re.escape(short)}\b", low)
        type_pos = _find(SOURCE_TYPE_WORDS.get(src.source_type, []), low)
        if name_hit:
            matched.insert(0, (low.find(src.name.lower()), src.id, 2))
        elif type_pos >= 0:
            matched.append((type_pos, src.id, 1))
    # strongest match first, then the order mentioned in the sentence
    matched.sort(key=lambda t: (-t[2], t[0]))
    ids = list(dict.fromkeys(t[1] for t in matched))
    if ids:
        out["primary_source"] = ids[0]
        out["other_sources"] = ids[1:]

    exposures = [w for w in EXPOSURE_WORDS if _find([w], low) >= 0]
    if exposures:
        out["other_exposures"] = ", ".join(exposures)
    return out


def extract_case_fields(transcript, village):
    """
    Turn a spoken/written description into case-form values.
    Returns (fields_dict, used_ai). IDs in the dict refer to Symptom / WaterSource rows.
    """
    from .models import Symptom

    symptoms = list(Symptom.objects.all())
    sources = list(village.water_sources.filter(is_active=True))
    rules = _rule_based_extract(transcript, symptoms, sources)

    today = timezone.localdate()
    prompt = f"""You help a village health worker fill a disease report form. Today is {today.isoformat()}.
The worker said (it may be English, Tamil, or Tanglish – Tamil written in English letters or mixed with
English words, e.g. "paiyan" = boy, "ponnu" = girl, "vayasu" = age, "nethu" = yesterday, "rendu naala" = for 2 days,
"kaichal" = fever, "vaanthi" = vomiting, "bedhi" / "loose motion" = diarrhoea, "thotti" = tank, "kinaru" = well;
English words may also appear in Tamil letters, e.g. "லூஸ் மோஷன்", "டேங்க்"):
\"\"\"{transcript}\"\"\"

Allowed symptoms: {", ".join(s.name for s in symptoms)}
Water sources in this village (code: name, type): {"; ".join(f"{s.code}: {s.name}, {s.get_source_type_display()}" for s in sources)}

Reply with JSON only, using exactly these keys:
{{"age": number or null, "gender": "M" or "F" or "O" or null,
 "symptoms": [names from the allowed list only],
 "onset_date": "YYYY-MM-DD" or null (convert words like yesterday / 2 days ago using today's date),
 "primary_source": source code or null (main drinking water),
 "other_sources": [other source codes mentioned],
 "other_exposures": short text about outside food etc. or ""}}
Do not guess values that were not said."""
    data = _parse_json(call_model(prompt, want_json=True))
    if not isinstance(data, dict):
        return rules, False

    by_name = {s.name.lower(): s.id for s in symptoms}
    by_code = {s.code.lower(): s.id for s in sources}
    by_code.update({s.code.split("-")[-1].lower(): s.id for s in sources})
    ai = {}
    try:
        if isinstance(data.get("age"), (int, float)) and 0 < data["age"] < 120:
            ai["age"] = int(data["age"])
        if data.get("gender") in ("M", "F", "O"):
            ai["gender"] = data["gender"]
        ai["symptoms"] = [by_name[n.lower()] for n in data.get("symptoms") or [] if str(n).lower() in by_name]
        if data.get("onset_date") and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(data["onset_date"])):
            if str(data["onset_date"]) <= today.isoformat():
                ai["onset_date"] = data["onset_date"]
        if str(data.get("primary_source") or "").lower() in by_code:
            ai["primary_source"] = by_code[str(data["primary_source"]).lower()]
        ai["other_sources"] = [
            by_code[str(c).lower()] for c in data.get("other_sources") or [] if str(c).lower() in by_code
        ]
        if data.get("other_exposures"):
            ai["other_exposures"] = str(data["other_exposures"])[:200]
    except (TypeError, AttributeError, KeyError):
        return rules, False

    # Use the AI's answer, and fill anything it left empty from the rules.
    merged = {**rules, **{k: v for k, v in ai.items() if v not in (None, [], "")}}
    if merged.get("primary_source") in merged.get("other_sources", []):
        merged["other_sources"].remove(merged["primary_source"])
    return merged, True


# ---------------------------------------------------------------------------
# 2. Alert summary for the Health Officer
# ---------------------------------------------------------------------------

def _alert_facts(alert):
    from .models import CaseReport

    cases = CaseReport.objects.filter(
        village=alert.village, onset_date__range=(alert.window_start, alert.window_end)
    ).exclude(status=CaseReport.Status.REJECTED)
    if alert.water_source:
        cases = cases.filter(Q(primary_source=alert.water_source) | Q(other_sources=alert.water_source)).distinct()
    symptom_counts = {}
    for c in cases.prefetch_related("symptoms"):
        for s in c.symptoms.all():
            symptom_counts[s.name] = symptom_counts.get(s.name, 0) + 1
    top = sorted(symptom_counts.items(), key=lambda kv: -kv[1])[:3]
    src = alert.water_source
    latest = src.latest_test if src else None
    return {
        "village": alert.village.name,
        "type": alert.get_alert_type_display(),
        "period": f"{alert.window_start:%d %b} to {alert.window_end:%d %b %Y}",
        "cases": alert.case_count,
        "baseline": round(alert.baseline_mean, 1),
        "z": round(alert.z_score, 1),
        "source": f"{src.code} ({src.name}, {src.get_source_type_display()})" if src else None,
        "share": round(alert.source_share * 100),
        "attack_rate": round(alert.attack_rate * 100, 1),
        "households": src.households_served if src else None,
        "top_symptoms": ", ".join(f"{n} ({c})" for n, c in top) or "not recorded",
        "severity": alert.get_severity_display(),
        "latest_test": f"{latest.get_result_display() or latest.get_suggested_result_display()} on {latest.sample_date:%d %b}"
        if latest
        else "no test on record",
    }


def _template_summary(f):
    lines = [
        f"{f['village']}: {f['cases']} cases with onset between {f['period']} "
        f"(average in previous weeks: {f['baseline']} per week). Most reported symptoms: {f['top_symptoms']}."
    ]
    if f["source"]:
        lines.append(
            f"{f['share']}% of these cases report drinking from {f['source']}, "
            f"about {f['attack_rate']} cases per 100 households served. Latest water test: {f['latest_test']}."
        )
        steps = [
            f"Collect a water sample from {f['source'].split(' ')[0]} for bacteriological testing (coliform / E. coli).",
            "Advise households using this source to boil drinking water until results are available.",
            "Check the source and nearby pipelines for sewage leakage; arrange chlorination.",
            "Ask health workers to look for more cases and record other exposures (food, functions).",
        ]
    else:
        lines.append(f"This is about {f['z']} standard deviations above the usual level for this village.")
        steps = [
            "Ask health workers to confirm the reports and record the water sources used by each patient.",
            "Check whether the cases share a common water source, food or event.",
            "Arrange a medical camp if cases continue to increase.",
        ]
    lines.append(f"Severity: {f['severity']}. This is a possible association that needs investigation, "
                 "not a confirmed cause.")
    lines.append("Recommended steps:\n" + "\n".join(f"- {s}" for s in steps))
    return "\n\n".join(lines)


def summarize_alert(alert):
    """Returns (summary_text, used_ai)."""
    facts = _alert_facts(alert)
    prompt = f"""You are assisting a district public-health officer in India.
Write a short alert briefing (max 120 words) and then 3-4 recommended investigation steps as a bullet list.
Use only these facts; do not invent numbers. Say clearly that this is a possible association needing
investigation, NOT a confirmed cause or diagnosis. Plain text, no markdown headings.
Facts: {json.dumps(facts)}"""
    text = call_model(prompt)
    if text and len(text.strip()) > 40:
        return text.strip(), True
    return _template_summary(facts), False


# ---------------------------------------------------------------------------
# 3. Public advisory in English and Tamil
# ---------------------------------------------------------------------------

def _template_advisory(alert):
    src = alert.water_source
    if src:
        en = (
            f"Health advisory for {alert.village.name}: Please do not drink water from {src.name} ({src.code}) "
            "until further notice. Boil drinking water for at least one minute and let it cool before use. "
            "Wash hands with soap before eating and after using the toilet. If you have diarrhoea, vomiting or fever, "
            "visit the nearest Primary Health Centre (PHC) immediately. – Health Department"
        )
        ta = (
            f"{alert.village.name} சுகாதார அறிவிப்பு: மறு அறிவிப்பு வரும் வரை {src.name} ({src.code}) "
            "நீரைக் குடிக்க வேண்டாம். குடிநீரை குறைந்தது ஒரு நிமிடம் கொதிக்க வைத்து, ஆற வைத்துப் பருகவும். "
            "சாப்பிடும் முன்பும் கழிப்பறை சென்ற பின்பும் சோப்பால் கை கழுவவும். வயிற்றுப்போக்கு, வாந்தி அல்லது "
            "காய்ச்சல் இருந்தால் உடனே அருகிலுள்ள ஆரம்ப சுகாதார நிலையத்தை அணுகவும். – சுகாதாரத் துறை"
        )
    else:
        en = (
            f"Health advisory for {alert.village.name}: More cases of diarrhoea and related illness are being reported. "
            "Drink only boiled and cooled water, wash hands with soap, and avoid uncovered or outside food. "
            "If you have diarrhoea, vomiting or fever, visit the nearest Primary Health Centre (PHC). – Health Department"
        )
        ta = (
            f"{alert.village.name} சுகாதார அறிவிப்பு: வயிற்றுப்போக்கு போன்ற நோய்கள் அதிகரித்து வருகின்றன. "
            "கொதிக்க வைத்து ஆறிய நீரை மட்டும் பருகவும், சோப்பால் கை கழுவவும், மூடப்படாத வெளி உணவைத் தவிர்க்கவும். "
            "வயிற்றுப்போக்கு, வாந்தி அல்லது காய்ச்சல் இருந்தால் அருகிலுள்ள ஆரம்ப சுகாதார நிலையத்தை அணுகவும். – சுகாதாரத் துறை"
        )
    return en, ta


def draft_advisory(alert):
    """Returns (english, tamil, used_ai). The officer must approve before it is shared."""
    facts = _alert_facts(alert)
    prompt = f"""Write a short public health advisory (max 70 words each) for villagers in Tamil Nadu, India,
in simple English and in Tamil. Do not say the water is confirmed contaminated; say it is being tested.
Include: which source to avoid (if any), boil water, hand washing, visit the nearest PHC if sick.
Facts: {json.dumps(facts)}
Reply as JSON: {{"english": "...", "tamil": "..."}}"""
    data = _parse_json(call_model(prompt, want_json=True))
    if isinstance(data, dict) and data.get("english") and data.get("tamil"):
        return str(data["english"]).strip(), str(data["tamil"]).strip(), True
    en, ta = _template_advisory(alert)
    return en, ta, False
