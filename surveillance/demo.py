"""
Simulated demo data. Every record created here has is_demo=True and is shown as
"Sample data" in the app. The villages are real (Thondamuthur block, Coimbatore); the people, cases
and test results are simulated.
"""
import random
from datetime import timedelta

from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from accounts.models import Profile, Role

from .models import ActivityLog, Alert, CaseReport, Symptom, Village, WaterSource, WaterTest, log

DEMO_PASSWORD = "demo1234"

SYMPTOMS = {
    "Diarrhoea": "diarrhea, diarrhoea, loose motion, loose stool, motions, watery stool, வயிற்றுப்போக்கு, பேதி",
    "Vomiting": "vomit, vomiting, throwing up, வாந்தி",
    "Fever": "fever, temperature, காய்ச்சல்",
    "Abdominal pain": "stomach pain, abdominal pain, stomach ache, cramps, வயிற்று வலி",
    "Nausea": "nausea, nauseous, குமட்டல்",
    "Dehydration": "dehydration, dehydrated, very weak, நீர்ச்சத்து",
    "Jaundice": "jaundice, yellow eyes, yellow skin, மஞ்சள் காமாலை",
    "Blood in stool": "blood in stool, bloody stool, bloody motion, ரத்தம்",
}

# Real villages of Thondamuthur block, Coimbatore district, Tamil Nadu (west of Coimbatore city).
# Populations: Census of India 2011 for Madampatti and Thondamuthur; Alandurai is rounded.
# Water-source names follow the usual Tamil Nadu pattern (panchayat OHT, Siruvani supply, school borewell,
# kovil-street hand pump). Their positions are approximate and only for drawing the demo map.
VILLAGES = [
    {
        "name": "Madampatti", "district": "Coimbatore", "block": "Thondamuthur", "population": 6771,
        "sources": [
            ("MDP-W01", "Panchayat Overhead Tank (OHT)", "tank", 180, 10.9745, 76.8620),
            ("MDP-W02", "Government School Borewell", "borewell", 120, 10.9762, 76.8655),
            ("MDP-W03", "Vinayagar Kovil Street Hand Pump", "handpump", 60, 10.9722, 76.8640),
        ],
    },
    {
        "name": "Thondamuthur", "district": "Coimbatore", "block": "Thondamuthur", "population": 3837,
        "sources": [
            ("TDM-W01", "Siruvani Drinking Water Supply", "piped", 300, 10.9925, 76.8400),
            ("TDM-W02", "Bus Stand Borewell", "borewell", 150, 10.9895, 76.8440),
        ],
    },
    {
        "name": "Alandurai", "district": "Coimbatore", "block": "Thondamuthur", "population": 3000,
        "sources": [
            ("ALD-W01", "Noyyal Riverside Open Well", "openwell", 90, 10.9520, 76.7880),
            ("ALD-W02", "Mariamman Kovil Hand Pump", "handpump", 70, 10.9560, 76.7925),
        ],
    },
]

# The outbreak scenario used in demos and tests.
OUTBREAK_VILLAGE = "Madampatti"
OUTBREAK_SOURCES = ("MDP-W01", "MDP-W02", "MDP-W03")   # the tank is the one linked to the outbreak
OUTBREAK_CASE_PREFIX = "MDP-H2"

USERS = [
    ("admin", "District", "Admin (Coimbatore)", Role.ADMIN, None),
    ("worker1", "Kavitha", "(Madampatti)", Role.HEALTH_WORKER, "Madampatti"),
    ("worker2", "Selvi", "(Thondamuthur)", Role.HEALTH_WORKER, "Thondamuthur"),
    ("worker3", "Ramesh", "(Alandurai)", Role.HEALTH_WORKER, "Alandurai"),
    ("officer1", "Dr. Arun", "(Block Medical Officer)", Role.HEALTH_OFFICER, None),
    ("tester1", "Priya", "(Water Testing)", Role.WATER_TESTER, None),
]


def reset_all():
    """Delete all AquaAlert data and demo users (used by `seed_demo --reset`)."""
    with transaction.atomic():
        ActivityLog.objects.all().delete()
        WaterTest.objects.all().delete()
        Alert.objects.all().delete()
        CaseReport.objects.all().delete()
        WaterSource.objects.all().delete()
        Village.objects.all().delete()
        Symptom.objects.all().delete()
        User.objects.filter(username__in=[u[0] for u in USERS]).delete()


@transaction.atomic
def reset_cases():
    """Keep villages, sources and users; delete cases, alerts, tests and the log; reload normal history."""
    ActivityLog.objects.all().delete()
    WaterTest.objects.all().delete()
    Alert.objects.all().delete()
    CaseReport.objects.all().delete()
    WaterSource.objects.update(association_status=WaterSource.AssociationStatus.NOT_INVESTIGATED)
    return create_baseline()


@transaction.atomic
def create_master_data():
    for name, keywords in SYMPTOMS.items():
        Symptom.objects.update_or_create(name=name, defaults={"keywords": keywords})
    for v in VILLAGES:
        village, _ = Village.objects.update_or_create(
            name=v["name"], defaults={"district": v["district"], "block": v["block"], "population": v["population"]}
        )
        for code, name, stype, hh, lat, lng in v["sources"]:
            WaterSource.objects.update_or_create(
                code=code,
                defaults={"name": name, "village": village, "source_type": stype, "households_served": hh,
                          "latitude": lat, "longitude": lng},
            )
    for username, first, last, role, village_name in USERS:
        user, created = User.objects.get_or_create(username=username, defaults={"first_name": first, "last_name": last})
        if created:
            user.set_password(DEMO_PASSWORD)
        if role == Role.ADMIN:
            user.is_staff = user.is_superuser = True
        user.save()
        village = Village.objects.get(name=village_name) if village_name else None
        Profile.objects.update_or_create(user=user, defaults={"role": role, "village": village})


def _make_case(village, code, onset, primary, symptoms, others=(), worker=None, exposure=""):
    rng = random.Random(code)
    case = CaseReport.objects.create(
        patient_code=code,
        age=rng.randint(2, 75),
        gender=rng.choice(["M", "F"]),
        village=village,
        onset_date=onset,
        report_date=min(onset + timedelta(days=rng.randint(0, 1)), timezone.localdate()),
        primary_source=primary,
        other_exposures=exposure,
        status=CaseReport.Status.VERIFIED,
        auto_verified=True,
        reported_by=worker,
        is_demo=True,
    )
    case.symptoms.set(symptoms)
    if others:
        case.other_sources.set(others)
    return case


@transaction.atomic
def create_baseline(today=None, weeks=8, seed=42):
    """Normal background level: 0–3 cases per village per week for the previous `weeks` weeks."""
    today = today or timezone.localdate()
    rng = random.Random(seed)
    sym = {s.name: s for s in Symptom.objects.all()}
    common = [sym["Diarrhoea"], sym["Fever"], sym["Abdominal pain"], sym["Vomiting"]]
    n = 0
    for village in Village.objects.all():
        sources = list(village.water_sources.all())
        worker = User.objects.filter(profile__village=village, profile__role=Role.HEALTH_WORKER).first()
        prefix = village.water_sources.first().code.split("-")[0]
        for week in range(1, weeks + 1):
            for _ in range(rng.randint(0, 3)):
                onset = today - timedelta(days=7 * week + rng.randint(0, 6))
                n += 1
                _make_case(
                    village, f"{prefix}-H{rng.randint(100, 499)}-{rng.randint(1, 5)}", onset,
                    rng.choice(sources), rng.sample(common, rng.randint(1, 2)), worker=worker,
                )
    # One routine water test so the testing module is not empty.
    WaterTest.objects.get_or_create(
        water_source=WaterSource.objects.get(code="TDM-W01"),
        sample_date=today - timedelta(days=20),
        defaults={"ph": 7.2, "turbidity": 0.8, "tds": 310, "residual_chlorine": 0.4, "total_coliform": 0, "e_coli": 0,
                  "suggested_result": "safe", "result": "safe", "remarks": "Routine monthly test (sample data)"},
    )
    return n


@transaction.atomic
def create_outbreak(today=None):
    """
    The Madampatti scenario: 22 cases in 4 days, most of them drinking from the panchayat tank MDP-W01.
    Returns the list of alerts raised by the detection engine.
    """
    from .engine import run_detection

    today = today or timezone.localdate()
    village = Village.objects.get(name=OUTBREAK_VILLAGE)
    w01, w02, w03 = (WaterSource.objects.get(code=c) for c in OUTBREAK_SOURCES)
    sym = {s.name: s for s in Symptom.objects.all()}
    worker = User.objects.filter(username="worker1").first()
    rng = random.Random(7)
    plan = [(w01, ())] * 17 + [(w02, (w01,))] * 2 + [(w03, ())] * 3  # 19 of 22 used W01
    rng.shuffle(plan)
    per_day = [3, 5, 6, 8]  # rising: 3, 5, 6, 8 cases on 4 consecutive days
    i = 0
    for day_offset, count in zip(range(3, -1, -1), per_day):
        for _ in range(count):
            primary, others = plan[i]
            i += 1
            symptoms = [sym["Diarrhoea"]] + rng.sample([sym["Vomiting"], sym["Abdominal pain"], sym["Fever"],
                                                        sym["Dehydration"]], rng.randint(1, 2))
            exposure = "Attended temple festival meal" if i in (4, 15) else ""
            _make_case(village, f"{OUTBREAK_CASE_PREFIX}{i:02d}-{rng.randint(1, 4)}", today - timedelta(days=day_offset),
                       primary, symptoms, others, worker, exposure)
    log(None, f"Demo: {OUTBREAK_VILLAGE} outbreak scenario loaded", "22 simulated cases")
    return run_detection(today=today, villages=[village])
