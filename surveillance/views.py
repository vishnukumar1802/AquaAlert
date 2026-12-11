import json
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import Role, get_role

from . import ai, demo, engine, water_standards
from .forms import AdvisoryForm, AssociationForm, CaseReportForm, InvestigationForm, WaterTestForm, testers
from .models import ActivityLog, Alert, CaseReport, Investigation, Village, WaterSource, WaterTest, log

W, O, T, A = Role.HEALTH_WORKER, Role.HEALTH_OFFICER, Role.WATER_TESTER, Role.ADMIN


# ---------------------------------------------------------------------------
# Health worker
# ---------------------------------------------------------------------------

def _worker_village(request):
    return getattr(request.user.profile, "village", None)


@role_required(W)
def worker_dashboard(request):
    village = _worker_village(request)
    if village is None:
        messages.error(request, "No village is assigned to your account. Ask the admin.")
        return render(request, "surveillance/worker_dashboard.html", {})
    start, end = engine.window_for(timezone.localdate())
    cases = engine.counted_cases().filter(village=village)
    labels, values = engine.weekly_trend(village=village)
    return render(request, "surveillance/worker_dashboard.html", {
        "village": village,
        "week_count": cases.filter(onset_date__range=(start, end)).count(),
        "my_count": CaseReport.objects.filter(reported_by=request.user).count(),
        "flagged": CaseReport.objects.filter(village=village, status=CaseReport.Status.SUBMITTED).count(),
        "recent": CaseReport.objects.filter(village=village).prefetch_related("symptoms")[:10],
        "alerts": Alert.objects.filter(village=village, status__in=Alert.OPEN_STATUSES),
        "trend_labels": json.dumps(labels), "trend_values": json.dumps(values),
    })


@role_required(W)
def case_new(request):
    village = _worker_village(request)
    if village is None:
        messages.error(request, "No village is assigned to your account.")
        return redirect("worker_dashboard")
    form = CaseReportForm(request.POST or None, village=village)
    if request.method == "POST" and form.is_valid():
        case = form.save(commit=False)
        case.village = village
        case.reported_by = request.user
        case.report_date = timezone.localdate()
        case.save()
        form.save_m2m()
        engine.auto_check_case(case)
        log(request.user, f"Case {case.pk} reported", f"{case.patient_code}, {case.symptom_list()}")
        if case.auto_verified:
            messages.success(request, f"Case {case.patient_code} saved and verified automatically.")
        else:
            messages.warning(request, f"Case saved and sent to the Health Officer for review: {case.review_reason}.")
        new_alerts = engine.check_village(village, user=request.user)
        for a in new_alerts:
            messages.error(request, f"New alert raised: {a}. The Health Officer has been notified.")
        return redirect("case_new" if "save_add" in request.POST else "worker_dashboard")
    return render(request, "surveillance/case_form.html", {"form": form, "village": village})


@role_required(W)
@require_POST
def case_extract(request):
    """Voice / text → form fields (AI with rule-based fallback). Returns JSON for the page's JavaScript."""
    village = _worker_village(request)
    try:
        transcript = json.loads(request.body).get("transcript", "")
    except ValueError:
        transcript = ""
    transcript = transcript.strip()[:2000]
    if not transcript or village is None:
        return JsonResponse({"error": "Nothing to read."}, status=400)
    fields, used_ai = ai.extract_case_fields(transcript, village)
    return JsonResponse({"fields": fields, "used_ai": used_ai})


@role_required(W, O, A)
def case_list(request):
    qs = CaseReport.objects.select_related("village", "primary_source").prefetch_related("symptoms")
    if get_role(request.user) == W:
        qs = qs.filter(village=_worker_village(request))
    village_id, status = request.GET.get("village"), request.GET.get("status")
    if village_id:
        qs = qs.filter(village_id=village_id)
    if status:
        qs = qs.filter(status=status)
    return render(request, "surveillance/case_list.html", {
        "cases": qs[:300], "villages": Village.objects.all(), "statuses": CaseReport.Status.choices,
        "sel_village": village_id or "", "sel_status": status or "",
    })


# ---------------------------------------------------------------------------
# Health officer
# ---------------------------------------------------------------------------

@role_required(O, A)
def officer_dashboard(request):
    today = timezone.localdate()
    start, end = engine.window_for(today)
    week_cases = engine.counted_cases().filter(onset_date__range=(start, end))

    # trend per village (one line each)
    datasets = []
    labels = None
    for v in Village.objects.all():
        labels, values = engine.weekly_trend(village=v)
        datasets.append({"label": v.name, "data": values})

    # water-source risk table (the project's main new feature)
    sources = []
    for v in Village.objects.prefetch_related("water_sources"):
        total = week_cases.filter(village=v).count()
        for src, n in engine.source_counts(v, today):
            latest = src.latest_test
            sources.append({
                "src": src, "cases": n, "share": round(100 * n / total) if total else 0,
                "attack": round(100 * n / src.households_served, 1) if src.households_served else 0,
                "latest": latest,
                "open_alert": src.alerts.filter(status__in=Alert.OPEN_STATUSES).first(),
            })
    sources.sort(key=lambda r: (-r["cases"], r["src"].code))

    return render(request, "surveillance/officer_dashboard.html", {
        "week_count": week_cases.count(),
        "open_alerts": Alert.objects.filter(status__in=Alert.OPEN_STATUSES).select_related("village", "water_source"),
        "pending_review": CaseReport.objects.filter(status=CaseReport.Status.SUBMITTED).count(),
        "unsafe_sources": WaterSource.objects.filter(
            association_status__in=[WaterSource.AssociationStatus.UNDER_INVESTIGATION,
                                    WaterSource.AssociationStatus.SUPPORTED]
        ).count(),
        "sources": sources,
        "trend_labels": json.dumps(labels or []),
        "trend_datasets": json.dumps(datasets),
        "source_labels": json.dumps([r["src"].code for r in sources if r["cases"]]),
        "source_values": json.dumps([r["cases"] for r in sources if r["cases"]]),
        "map_points": json.dumps([
            {"code": r["src"].code, "name": r["src"].name, "village": r["src"].village.name,
             "lat": float(r["src"].latitude), "lng": float(r["src"].longitude), "cases": r["cases"],
             "status": r["src"].get_association_status_display(), "risk": r["src"].association_status}
            for r in sources if r["src"].latitude is not None
        ]),
        "window": (start, end),
    })


@role_required(O, A)
def review_queue(request):
    cases = CaseReport.objects.filter(status=CaseReport.Status.SUBMITTED).select_related(
        "village", "primary_source", "reported_by").prefetch_related("symptoms")
    return render(request, "surveillance/review_queue.html", {"cases": cases})


@role_required(O)
@require_POST
def case_review(request, pk):
    case = get_object_or_404(CaseReport, pk=pk)
    decision = request.POST.get("decision")
    if decision in ("verified", "rejected"):
        case.status = decision
        case.save(update_fields=["status"])
        log(request.user, f"Case {case.pk} {decision}", case.review_reason)
        messages.success(request, f"Case {case.patient_code} marked {decision}.")
        engine.check_village(case.village, user=request.user)
    return redirect("review_queue")


@role_required(O, A)
def alert_list(request):
    status = request.GET.get("status", "")
    qs = Alert.objects.select_related("village", "water_source")
    if status:
        qs = qs.filter(status=status)
    return render(request, "surveillance/alert_list.html",
                  {"alerts": qs, "statuses": Alert.Status.choices, "sel_status": status})


def _auto_assign_tester():
    """Pick the water testing officer with the fewest open investigations."""
    return testers().annotate(
        open_count=Count("investigations", filter=~Q(investigations__status=Investigation.Status.ACTION_COMPLETED))
    ).order_by("open_count", "id").first()


@role_required(O, T, A)
def alert_detail(request, pk):
    alert = get_object_or_404(Alert.objects.select_related("village", "water_source"), pk=pk)
    role = get_role(request.user)
    investigation = getattr(alert, "investigation", None)
    if role == T and (investigation is None or investigation.assigned_tester_id != request.user.id):
        messages.error(request, "This alert is not assigned to you.")
        return redirect("tester_dashboard")

    cases = engine.counted_cases().filter(
        village=alert.village, onset_date__range=(alert.window_start, alert.window_end)
    ).select_related("primary_source").prefetch_related("symptoms", "other_sources")
    if alert.water_source:
        cases = cases.filter(Q(primary_source=alert.water_source) | Q(other_sources=alert.water_source)).distinct()

    if request.method == "POST" and role == O:
        return _alert_action(request, alert, investigation)

    return render(request, "surveillance/alert_detail.html", {
        "alert": alert,
        "investigation": investigation,
        "inv_form": InvestigationForm(instance=investigation) if investigation else None,
        "adv_form": AdvisoryForm(instance=alert),
        "assoc_form": AssociationForm(initial={"association_status": alert.water_source.association_status})
        if alert.water_source else None,
        "cases": cases,
        "tests": WaterTest.objects.filter(water_source=alert.water_source) if alert.water_source else [],
        "steps": Investigation.Status.choices,
        "history": ActivityLog.objects.filter(action__startswith=f"Alert #{alert.pk} ")[:20],
    })


def _alert_action(request, alert, investigation):
    action = request.POST.get("action")
    user = request.user
    src = alert.water_source

    if action == "approve" and alert.status == Alert.Status.PENDING_REVIEW:
        alert.status, alert.reviewed_by = Alert.Status.APPROVED, user
        alert.save()
        tester = _auto_assign_tester()
        Investigation.objects.get_or_create(
            alert=alert, defaults={"assigned_tester": tester, "status": Investigation.Status.STARTED}
        )
        if src:
            src.association_status = WaterSource.AssociationStatus.UNDER_INVESTIGATION
            src.save(update_fields=["association_status"])
        log(user, f"Alert #{alert.pk} approved", f"Investigation auto-assigned to {tester or 'nobody'}")
        messages.success(request, f"Alert approved. Investigation assigned to {tester or 'no tester (add one)'}.")

    elif action == "dismiss" and alert.status == Alert.Status.PENDING_REVIEW:
        alert.status, alert.reviewed_by = Alert.Status.DISMISSED, user
        alert.save()
        if src and src.association_status == WaterSource.AssociationStatus.POSSIBLE:
            src.association_status = WaterSource.AssociationStatus.NOT_INVESTIGATED
            src.save(update_fields=["association_status"])
        log(user, f"Alert #{alert.pk} dismissed", request.POST.get("reason", ""))
        messages.info(request, "Alert dismissed.")

    elif action == "regenerate":
        alert.ai_summary, alert.ai_generated = ai.summarize_alert(alert)
        if not alert.advisory_approved:
            alert.advisory_en, alert.advisory_ta, _ = ai.draft_advisory(alert)
        alert.save()
        log(user, f"Alert #{alert.pk} summary regenerated", "AI" if alert.ai_generated else "rules")
        messages.success(request, "Summary regenerated" + (" by AI." if alert.ai_generated else " (built-in rules)."))

    elif action == "advisory":
        form = AdvisoryForm(request.POST, instance=alert)
        if form.is_valid():
            alert = form.save(commit=False)
            alert.advisory_approved = True
            alert.save()
            log(user, f"Alert #{alert.pk} advisory approved", alert.advisory_en[:200])
            messages.success(request, "Advisory approved and ready to share with the village.")

    elif action == "investigation" and investigation:
        form = InvestigationForm(request.POST, instance=investigation)
        if form.is_valid():
            form.save()
            log(user, f"Alert #{alert.pk} investigation updated", investigation.get_status_display())
            messages.success(request, "Investigation updated.")

    elif action == "confirm_test":
        test = get_object_or_404(WaterTest, pk=request.POST.get("test_id"), water_source=src)
        result = request.POST.get("result")
        if result in WaterTest.Result.values:
            test.result, test.confirmed_by = result, user
            test.save(update_fields=["result", "confirmed_by"])
            log(user, f"Alert #{alert.pk} water test confirmed", f"{test} → {test.get_result_display()}")
            messages.success(request, f"Water test result confirmed as {test.get_result_display()}.")

    elif action == "association" and src:
        form = AssociationForm(request.POST)
        if form.is_valid():
            src.association_status = form.cleaned_data["association_status"]
            src.save(update_fields=["association_status"])
            log(user, f"Alert #{alert.pk} source status set", src.get_association_status_display())
            messages.success(request, f"{src.code}: {src.get_association_status_display()}.")

    elif action == "close" and alert.status == Alert.Status.APPROVED:
        alert.status = Alert.Status.CLOSED
        alert.save()
        if investigation and investigation.status != Investigation.Status.ACTION_COMPLETED:
            investigation.status = Investigation.Status.ACTION_COMPLETED
            investigation.save()
        log(user, f"Alert #{alert.pk} closed", "")
        messages.success(request, "Alert closed.")

    return redirect("alert_detail", pk=alert.pk)


@role_required(O, A)
@require_POST
def run_detection_view(request):
    alerts = engine.run_detection(user=request.user)
    log(request.user, "Detection run manually", f"{len(alerts)} new alert(s)")
    messages.info(request, f"Detection finished: {len(alerts)} new alert(s).")
    return redirect(request.POST.get("next") or "officer_dashboard")


# ---------------------------------------------------------------------------
# Water testing officer
# ---------------------------------------------------------------------------

@role_required(T)
def tester_dashboard(request):
    mine = Investigation.objects.filter(assigned_tester=request.user).select_related(
        "alert__village", "alert__water_source")
    return render(request, "surveillance/tester_dashboard.html", {
        "open": mine.exclude(status=Investigation.Status.ACTION_COMPLETED),
        "done": mine.filter(status=Investigation.Status.ACTION_COMPLETED)[:10],
        "tests": WaterTest.objects.filter(tested_by=request.user).select_related("water_source")[:10],
    })


@role_required(T)
@require_POST
def mark_sample_collected(request, pk):
    inv = get_object_or_404(Investigation, pk=pk, assigned_tester=request.user)
    if inv.status in (Investigation.Status.PENDING, Investigation.Status.STARTED):
        inv.status = Investigation.Status.SAMPLE_COLLECTED
        inv.save()
        log(request.user, f"Alert #{inv.alert_id} sample collected", str(inv.alert.water_source or ""))
        messages.success(request, "Marked as sample collected. Enter the result when the lab report arrives.")
    return redirect("tester_dashboard")


@role_required(T)
def watertest_new(request):
    alert = None
    initial = {"sample_date": timezone.localdate()}
    if request.GET.get("alert"):
        alert = get_object_or_404(Alert, pk=request.GET["alert"], investigation__assigned_tester=request.user)
        initial["water_source"] = alert.water_source
    form = WaterTestForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        test = form.save(commit=False)
        test.tested_by = request.user
        test.alert = alert
        test.suggested_result, findings = water_standards.evaluate(test)
        test.findings = "\n".join(findings)
        test.save()
        if alert and hasattr(alert, "investigation"):
            inv = alert.investigation
            inv.status = Investigation.Status.RESULT_RECEIVED
            inv.save()
        prefix = f"Alert #{alert.pk} " if alert else ""
        log(request.user, f"{prefix}water test entered".strip(),
            f"{test.water_source.code}: suggested {test.get_suggested_result_display()}")
        level = {"safe": messages.SUCCESS, "attention": messages.WARNING, "unsafe": messages.ERROR}[test.suggested_result]
        messages.add_message(request, level, f"Saved. Suggested result (IS 10500): {test.get_suggested_result_display()}."
                             " The Health Officer will confirm it.")
        return redirect("tester_dashboard")
    return render(request, "surveillance/watertest_form.html", {"form": form, "alert": alert})


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------

@role_required(A)
def admin_dashboard(request):
    return render(request, "surveillance/admin_dashboard.html", {
        "counts": {
            "Villages": Village.objects.count(),
            "Water sources": WaterSource.objects.count(),
            "Users": User.objects.count(),
            "Case reports": CaseReport.objects.count(),
            "Alerts": Alert.objects.count(),
            "Water tests": WaterTest.objects.count(),
        },
        "ai": ai.ai_status(),
        "log": ActivityLog.objects.select_related("user")[:40],
        "users": User.objects.select_related("profile", "profile__village").order_by("profile__role", "username"),
    })


@role_required(A)
@require_POST
def demo_outbreak(request):
    if CaseReport.objects.filter(is_demo=True, patient_code__startswith=demo.OUTBREAK_CASE_PREFIX,
                                 onset_date__gte=timezone.localdate() - timedelta(days=6)).count() >= 20:
        messages.warning(request, "The outbreak scenario is already loaded. Use 'Reset demo data' first.")
        return redirect("admin_dashboard")
    alerts = demo.create_outbreak()
    messages.success(request, f"{demo.OUTBREAK_VILLAGE} outbreak scenario loaded (22 simulated cases). {len(alerts)} alert(s) raised.")
    return redirect("admin_dashboard")


@role_required(A)
@require_POST
def demo_reset(request):
    n = demo.reset_cases()
    log(request.user, "Demo data reset", f"{n} background cases reloaded")
    messages.success(request, f"Demo data reset: cases, alerts and tests cleared; {n} normal past cases reloaded.")
    return redirect("admin_dashboard")
