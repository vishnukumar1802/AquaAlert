"""
Run with:  python manage.py test
AI is switched off in tests so they are fast and do not need Ollama or internet.
"""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from surveillance import ai, demo, engine, water_standards
from surveillance.models import Alert, CaseReport, Investigation, Symptom, Village, WaterSource


class WaterStandardTests(TestCase):
    def test_safe_water(self):
        result, findings = water_standards.evaluate(
            {"ph": 7.1, "turbidity": 0.5, "tds": 300, "residual_chlorine": 0.4, "total_coliform": 0, "e_coli": 0})
        self.assertEqual(result, "safe")
        self.assertEqual(findings, [])

    def test_ecoli_is_unsafe(self):
        result, findings = water_standards.evaluate({"ph": 7.0, "e_coli": 12})
        self.assertEqual(result, "unsafe")
        self.assertTrue(any("E. coli" in f for f in findings))

    def test_high_turbidity_needs_attention(self):
        result, _ = water_standards.evaluate({"turbidity": 3, "tds": 450})
        self.assertEqual(result, "attention")

    def test_missing_values_are_skipped(self):
        self.assertEqual(water_standards.evaluate({})[0], "safe")


@override_settings(AI_PROVIDER="none")
class DetectionTests(TestCase):
    def setUp(self):
        demo.create_master_data()
        demo.create_baseline()

    def test_normal_history_raises_no_alert(self):
        self.assertEqual(engine.run_detection(), [])

    def test_outbreak_raises_village_and_source_alerts(self):
        alerts = demo.create_outbreak()
        types = {(a.alert_type, a.water_source.code if a.water_source else None) for a in alerts}
        self.assertIn((Alert.AlertType.VILLAGE_SPIKE, None), types)
        self.assertIn((Alert.AlertType.SOURCE_CLUSTER, "MDP-W01"), types)
        cluster = Alert.objects.get(alert_type=Alert.AlertType.SOURCE_CLUSTER)
        self.assertEqual(cluster.case_count, 19)          # 17 primary + 2 "other source" users of MDP-W01
        self.assertEqual(cluster.severity, Alert.Severity.HIGH)
        self.assertTrue(cluster.ai_summary)
        self.assertTrue(cluster.advisory_ta)
        self.assertEqual(WaterSource.objects.get(code="MDP-W01").association_status, "possible")

    def test_no_duplicate_alerts(self):
        demo.create_outbreak()
        before = Alert.objects.count()
        self.assertEqual(engine.run_detection(), [])
        self.assertEqual(Alert.objects.count(), before)

    def test_open_alert_is_updated_with_new_cases(self):
        demo.create_outbreak()
        village = Village.objects.get(name="Madampatti")
        w01 = WaterSource.objects.get(code="MDP-W01")
        case = CaseReport.objects.create(patient_code="MDP-H999-1", age=30, gender="F", village=village,
                                         onset_date=timezone.localdate(), primary_source=w01)
        case.symptoms.set([Symptom.objects.get(name="Diarrhoea")])
        engine.run_detection()
        self.assertEqual(Alert.objects.get(alert_type=Alert.AlertType.SOURCE_CLUSTER).case_count, 20)

    def test_rejected_cases_are_not_counted(self):
        demo.create_outbreak()
        CaseReport.objects.filter(onset_date__gte=timezone.localdate() - timedelta(days=3)).update(status="rejected")
        start, end = engine.window_for(timezone.localdate())
        self.assertEqual(engine.counted_cases().filter(onset_date__range=(start, end)).count(), 0)

    def test_duplicate_report_is_flagged(self):
        village = Village.objects.get(name="Thondamuthur")
        src = village.water_sources.first()
        kwargs = dict(patient_code="TDM-H1-1", age=40, gender="M", village=village,
                      onset_date=timezone.localdate(), primary_source=src)
        engine.auto_check_case(CaseReport.objects.create(**kwargs))
        second = engine.auto_check_case(CaseReport.objects.create(**kwargs))
        self.assertTrue(second.possible_duplicate)
        self.assertEqual(second.status, CaseReport.Status.SUBMITTED)

    def test_z_score(self):
        z, mean = engine.z_score(28, [2, 2, 2, 2])
        self.assertEqual(mean, 2)
        self.assertEqual(z, 26)  # std floored at 1


@override_settings(AI_PROVIDER="none")
class RuleBasedExtractionTests(TestCase):
    def setUp(self):
        demo.create_master_data()
        self.village = Village.objects.get(name="Madampatti")

    def test_english_sentence(self):
        fields, used_ai = ai.extract_case_fields(
            "8 year old boy with loose motion and vomiting since yesterday, they drink from the overhead tank",
            self.village)
        self.assertFalse(used_ai)
        self.assertEqual(fields["age"], 8)
        self.assertEqual(fields["gender"], "M")
        names = set(Symptom.objects.filter(id__in=fields["symptoms"]).values_list("name", flat=True))
        self.assertEqual(names, {"Diarrhoea", "Vomiting"})
        self.assertEqual(fields["onset_date"], (timezone.localdate() - timedelta(days=1)).isoformat())
        self.assertEqual(WaterSource.objects.get(id=fields["primary_source"]).code, "MDP-W01")

    def test_source_code_and_other_source(self):
        fields, _ = ai.extract_case_fields(
            "woman aged 35, fever 2 days, uses W03 at home and the borewell at school", self.village)
        self.assertEqual(fields["gender"], "F")
        self.assertEqual(WaterSource.objects.get(id=fields["primary_source"]).code, "MDP-W03")
        self.assertEqual([WaterSource.objects.get(id=i).code for i in fields["other_sources"]], ["MDP-W02"])

    def check(self, text, age, gender, symptoms, days_ago, source):
        fields, _ = ai.extract_case_fields(text, self.village)
        self.assertEqual(fields.get("age"), age)
        self.assertEqual(fields.get("gender"), gender)
        names = set(Symptom.objects.filter(id__in=fields["symptoms"]).values_list("name", flat=True))
        self.assertEqual(names, set(symptoms))
        self.assertEqual(fields.get("onset_date"), (timezone.localdate() - timedelta(days=days_ago)).isoformat())
        self.assertEqual(WaterSource.objects.get(id=fields["primary_source"]).code, source)

    def test_tamil_sentence(self):
        self.check("8 வயது பையன், நேற்று முதல் வயிற்றுப்போக்கு மற்றும் வாந்தி, மேல்நிலை தொட்டி தண்ணீர்",
                   8, "M", ["Diarrhoea", "Vomiting"], 1, "MDP-W01")
        self.check("45 வயது பெண், இரண்டு நாட்களாக காய்ச்சல் மற்றும் வயிற்று வலி, போர்வெல் தண்ணீர்",
                   45, "F", ["Fever", "Abdominal pain"], 2, "MDP-W02")

    def test_tanglish_sentence(self):
        self.check("8 vayasu paiyan, nethu irundhu loose motion, vaanthi, thotti thanni",
                   8, "M", ["Diarrhoea", "Vomiting"], 1, "MDP-W01")
        self.check("ponnu 12 vayasu, rendu naala kaichal, vayiru vali, adi pambu thanni",
                   12, "F", ["Fever", "Abdominal pain"], 2, "MDP-W03")

    def test_english_words_in_tamil_letters(self):
        self.check("35 வயசு லேடி, ரெண்டு நாளா லூஸ் மோஷன், வாமிட், டேங்க் தண்ணி",
                   35, "F", ["Diarrhoea", "Vomiting"], 2, "MDP-W01")

    def test_tamil_year_word_is_not_male(self):
        fields, _ = ai.extract_case_fields("8 ஆண்டு சிறுமி, காய்ச்சல்", self.village)
        self.assertEqual(fields.get("gender"), "F")
        self.assertEqual(fields.get("age"), 8)


@override_settings(AI_PROVIDER="none")
class WorkflowTests(TestCase):
    def setUp(self):
        demo.create_master_data()
        demo.create_baseline()

    def login(self, username):
        self.client.login(username=username, password=demo.DEMO_PASSWORD)

    def test_each_role_lands_on_its_dashboard(self):
        for username, page in [("worker1", "worker_dashboard"), ("officer1", "officer_dashboard"),
                               ("tester1", "tester_dashboard"), ("admin", "admin_dashboard")]:
            self.login(username)
            resp = self.client.get(reverse("home"), follow=True)
            self.assertEqual(resp.status_code, 200)
            self.assertEqual(resp.resolver_match.url_name, page)
            self.client.logout()

    def test_double_login_submit_is_not_forbidden(self):
        """Reproduces the 'Forbidden' bug: the login form sent twice with the same token."""
        from django.test import Client
        client = Client(enforce_csrf_checks=True)
        client.get(reverse("login"))
        token = client.cookies["csrftoken"].value
        data = {"username": "worker1", "password": demo.DEMO_PASSWORD, "csrfmiddlewaretoken": token}
        self.assertEqual(client.post(reverse("login"), data).status_code, 302)
        second = client.post(reverse("login"), data)   # old token after login → CSRF failure
        self.assertEqual(second.status_code, 302)        # redirected, not 403 Forbidden
        self.assertEqual(second.url, reverse("home"))

    def test_worker_cannot_open_officer_pages(self):
        self.login("worker1")
        resp = self.client.get(reverse("officer_dashboard"), follow=True)
        self.assertEqual(resp.resolver_match.url_name, "worker_dashboard")

    def test_worker_submits_case(self):
        self.login("worker1")
        village = Village.objects.get(name="Madampatti")
        resp = self.client.post(reverse("case_new"), {
            "patient_code": "MDP-H500-1", "age": 9, "gender": "M",
            "symptoms": [Symptom.objects.get(name="Diarrhoea").pk],
            "onset_date": timezone.localdate().isoformat(),
            "primary_source": village.water_sources.get(code="MDP-W01").pk,
            "case_type": "suspected",
        })
        self.assertEqual(resp.status_code, 302)
        case = CaseReport.objects.get(patient_code="MDP-H500-1")
        self.assertEqual(case.status, CaseReport.Status.VERIFIED)
        self.assertEqual(case.reported_by.username, "worker1")

    def test_voice_extract_endpoint(self):
        self.login("worker1")
        resp = self.client.post(reverse("case_extract"), {"transcript": "girl 6 years fever today hand pump"},
                                content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["fields"]["age"], 6)

    def test_full_alert_workflow(self):
        demo.create_outbreak()
        alert = Alert.objects.get(alert_type=Alert.AlertType.SOURCE_CLUSTER)
        url = reverse("alert_detail", args=[alert.pk])

        self.login("officer1")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"action": "approve"})
        alert.refresh_from_db()
        self.assertEqual(alert.status, Alert.Status.APPROVED)
        self.assertEqual(alert.investigation.assigned_tester.username, "tester1")
        self.client.logout()

        self.login("tester1")
        self.client.post(reverse("mark_sample_collected", args=[alert.investigation.pk]))
        self.client.post(reverse("watertest_new") + f"?alert={alert.pk}", {
            "water_source": alert.water_source.pk, "sample_date": timezone.localdate().isoformat(),
            "ph": "7.4", "turbidity": "6.2", "total_coliform": "40", "e_coli": "9"})
        test = alert.water_source.tests.latest("id")
        self.assertEqual(test.suggested_result, "unsafe")
        self.assertEqual(Investigation.objects.get(alert=alert).status, Investigation.Status.RESULT_RECEIVED)
        self.client.logout()

        self.login("officer1")
        self.client.post(url, {"action": "confirm_test", "test_id": test.pk, "result": "unsafe"})
        self.client.post(url, {"action": "association", "association_status": "supported"})
        self.client.post(url, {"action": "advisory", "advisory_en": "Do not drink from MDP-W01.", "advisory_ta": "..."})
        self.client.post(url, {"action": "close"})
        alert.refresh_from_db()
        self.assertEqual(alert.status, Alert.Status.CLOSED)
        self.assertTrue(alert.advisory_approved)
        self.assertEqual(alert.water_source.association_status, "supported")
