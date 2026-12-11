"""
AquaAlert outbreak detection engine.

Algorithms used (all explained in the README):
 1. Case counting          – cases per village / per water source in the current window (default 7 days)
 2. Threshold check         – alert when the count reaches a fixed threshold (VILLAGE_THRESHOLD)
 3. Historical comparison   – z-score of the current count against the previous BASELINE_WEEKS windows
 4. Water-source clustering – share of the village's cases that used one source (primary or other)
 5. Attack rate             – cases per household served by that source
 6. Severity scoring        – Low / Medium / High from the numbers above (+ an unsafe water test)
 7. Duplicate suppression   – an open alert for the same target is updated instead of creating a new one

Rejected case reports are never counted. Submitted and verified reports both count,
because early warning needs speed.
"""
import statistics
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from .models import Alert, CaseReport, Village, WaterSource, WaterTest, log


def cfg(key):
    return settings.DETECTION[key]


def counted_cases():
    return CaseReport.objects.exclude(status=CaseReport.Status.REJECTED)


def window_for(today, weeks_back=0):
    """Start and end dates of a window. weeks_back=0 is the current window."""
    days = cfg("WINDOW_DAYS")
    end = today - timedelta(days=days * weeks_back)
    return end - timedelta(days=days - 1), end


def village_counts(village, today):
    """Current window count and the list of baseline window counts for one village."""
    qs = counted_cases().filter(village=village)
    start, end = window_for(today)
    current = qs.filter(onset_date__range=(start, end)).count()
    baseline = []
    for k in range(1, cfg("BASELINE_WEEKS") + 1):
        s, e = window_for(today, k)
        baseline.append(qs.filter(onset_date__range=(s, e)).count())
    return current, baseline


def z_score(current, baseline):
    """How many standard deviations the current count is above the usual level.
    The standard deviation is floored at 1 so a perfectly flat history does not divide by zero."""
    if not baseline:
        return 0.0, 0.0
    mean = statistics.mean(baseline)
    sd = max(statistics.pstdev(baseline), 1.0)
    return (current - mean) / sd, mean


def source_counts(village, today):
    """Cases in the current window per water source (a case counts for every source it used)."""
    start, end = window_for(today)
    base = counted_cases().filter(village=village, onset_date__range=(start, end))
    result = []
    for src in village.water_sources.filter(is_active=True):
        n = base.filter(Q(primary_source=src) | Q(other_sources=src)).distinct().count()
        result.append((src, n))
    return result


def severity_for(count, z, share=0.0, unsafe_test=False):
    if unsafe_test or count >= 20 or z >= 4 or (share >= 0.8 and count >= 10):
        return Alert.Severity.HIGH
    if count >= 10 or z >= 3:
        return Alert.Severity.MEDIUM
    return Alert.Severity.LOW


def _upsert_alert(alert_type, village, water_source, values, user):
    """Create a new alert, or update the open one for the same target (no duplicate alerts)."""
    existing = Alert.objects.filter(
        alert_type=alert_type, village=village, water_source=water_source, status__in=Alert.OPEN_STATUSES
    ).first()
    if existing:
        changed = existing.case_count != values["case_count"]
        for k, v in values.items():
            if k == "window_start":
                continue  # keep the original start so the alert covers the whole episode
            setattr(existing, k, v)
        existing.save()
        if changed:
            log(None, f"Alert #{existing.pk} updated", f"Case count now {existing.case_count}")
        return existing, False

    alert = Alert.objects.create(alert_type=alert_type, village=village, water_source=water_source, **values)

    # AI writes the summary and a draft advisory; the officer reviews both.
    from .ai import draft_advisory, summarize_alert

    alert.ai_summary, alert.ai_generated = summarize_alert(alert)
    alert.advisory_en, alert.advisory_ta, _ = draft_advisory(alert)
    alert.save()

    if water_source and water_source.association_status in (
        WaterSource.AssociationStatus.NOT_INVESTIGATED,
        WaterSource.AssociationStatus.NO_ASSOCIATION,
    ):
        water_source.association_status = WaterSource.AssociationStatus.POSSIBLE
        water_source.save(update_fields=["association_status"])

    log(None, f"Alert #{alert.pk} raised automatically", str(alert))
    return alert, True


def check_village(village, today=None, user=None):
    today = today or timezone.localdate()
    start, end = window_for(today)
    created = []

    current, baseline = village_counts(village, today)
    z, mean = z_score(current, baseline)
    if current < cfg("MIN_CASES"):
        return created

    # --- village-level unusual increase -----------------------------------
    if current >= cfg("VILLAGE_THRESHOLD") or z >= cfg("Z_SCORE"):
        alert, is_new = _upsert_alert(
            Alert.AlertType.VILLAGE_SPIKE,
            village,
            None,
            {
                "window_start": start,
                "window_end": end,
                "case_count": current,
                "baseline_mean": mean,
                "z_score": z,
                "severity": severity_for(current, z),
            },
            user,
        )
        if is_new:
            created.append(alert)

    # --- water-source clusters --------------------------------------------
    for src, n in source_counts(village, today):
        share = n / current if current else 0
        if n < cfg("MIN_CASES") or share < cfg("SOURCE_SHARE"):
            continue
        unsafe = WaterTest.objects.filter(water_source=src, result=WaterTest.Result.UNSAFE).exists()
        attack = n / src.households_served if src.households_served else 0
        alert, is_new = _upsert_alert(
            Alert.AlertType.SOURCE_CLUSTER,
            src.village,
            src,
            {
                "window_start": start,
                "window_end": end,
                "case_count": n,
                "baseline_mean": mean,
                "z_score": z,
                "source_share": share,
                "attack_rate": attack,
                "severity": severity_for(n, z, share, unsafe),
            },
            user,
        )
        if is_new:
            created.append(alert)
    return created


def run_detection(today=None, user=None, villages=None):
    """Run every check for every village (or the given ones). Returns the list of NEW alerts."""
    created = []
    for village in villages or Village.objects.all():
        created += check_village(village, today, user)
    return created


# ---------------------------------------------------------------------------
# Automatic checks on each new case report ("AI verification")
# ---------------------------------------------------------------------------

def auto_check_case(case):
    """
    Decide whether a new report can be verified automatically or needs the officer.
    Flags: possible duplicate, impossible dates, unusual age, burst of reports from one worker.
    """
    reasons = []
    window = timedelta(days=cfg("DUPLICATE_DAYS"))
    dup = (
        counted_cases()
        .filter(
            village=case.village,
            patient_code__iexact=case.patient_code,
            onset_date__range=(case.onset_date - window, case.onset_date + window),
        )
        .exclude(pk=case.pk)
        .exists()
    )
    if dup:
        reasons.append("Possible duplicate: same patient code reported within a few days")
    if case.onset_date > case.report_date:
        reasons.append("Symptom onset date is after the report date")
    if (case.report_date - case.onset_date).days > 30:
        reasons.append("Symptoms started more than 30 days before the report")
    if case.age > 105:
        reasons.append("Unusual age")
    if case.reported_by_id and not case.is_demo:
        recent = CaseReport.objects.filter(
            reported_by_id=case.reported_by_id, created_at__gte=timezone.now() - timedelta(minutes=10)
        ).count()
        if recent > 15:
            reasons.append("Many reports from one account in 10 minutes")

    case.possible_duplicate = dup
    case.review_reason = "; ".join(reasons)
    case.auto_verified = not reasons
    case.status = CaseReport.Status.VERIFIED if not reasons else CaseReport.Status.SUBMITTED
    case.save(update_fields=["possible_duplicate", "review_reason", "auto_verified", "status"])
    return case


# ---------------------------------------------------------------------------
# Numbers for charts
# ---------------------------------------------------------------------------

def weekly_trend(weeks=8, today=None, village=None):
    """Labels and counts for the last `weeks` windows, oldest first."""
    today = today or timezone.localdate()
    qs = counted_cases()
    if village:
        qs = qs.filter(village=village)
    labels, values = [], []
    for k in range(weeks - 1, -1, -1):
        s, e = window_for(today, k)
        labels.append(f"{s:%d %b}–{e:%d %b}")
        values.append(qs.filter(onset_date__range=(s, e)).count())
    return labels, values
