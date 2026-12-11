"""
AquaAlert data model.

Village ──< WaterSource
Village ──< CaseReport >── Symptom (many-to-many)
CaseReport ── primary_source → WaterSource, other_sources ↔ WaterSource
Alert ── village, water_source (optional) ──1 Investigation
WaterSource ──< WaterTest
ActivityLog records who did what (audit trail).
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class Village(models.Model):
    name = models.CharField(max_length=100, unique=True)
    district = models.CharField(max_length=100)
    block = models.CharField(max_length=100, blank=True)
    population = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class WaterSource(models.Model):
    class SourceType(models.TextChoices):
        TANK = "tank", "Overhead / common tank"
        BOREWELL = "borewell", "Borewell"
        HANDPUMP = "handpump", "Hand pump"
        OPEN_WELL = "openwell", "Open well"
        RIVER = "river", "River / canal"
        POND = "pond", "Pond / lake"
        PIPED = "piped", "Piped supply"
        OTHER = "other", "Other"

    class AssociationStatus(models.TextChoices):
        NOT_INVESTIGATED = "not_investigated", "Not investigated"
        POSSIBLE = "possible", "Possible association"
        UNDER_INVESTIGATION = "under_investigation", "Under investigation"
        SUPPORTED = "supported", "Association supported by investigation"
        NO_ASSOCIATION = "no_association", "No association found"

    code = models.CharField(max_length=20, unique=True, help_text="Short ID, e.g. MDP-W01")
    name = models.CharField(max_length=100)
    village = models.ForeignKey(Village, on_delete=models.CASCADE, related_name="water_sources")
    source_type = models.CharField(max_length=20, choices=SourceType.choices)
    households_served = models.PositiveIntegerField(default=0)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    association_status = models.CharField(
        max_length=30, choices=AssociationStatus.choices, default=AssociationStatus.NOT_INVESTIGATED
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["village__name", "code"]

    def __str__(self):
        return f"{self.code} – {self.name}"

    @property
    def latest_test(self):
        return self.tests.order_by("-sample_date", "-id").first()


class Symptom(models.Model):
    name = models.CharField(max_length=50, unique=True)
    keywords = models.CharField(
        max_length=300,
        blank=True,
        help_text="Comma-separated words the rule-based extractor looks for, e.g. 'loose motion, motions'",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class CaseReport(models.Model):
    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    class CaseType(models.TextChoices):
        SUSPECTED = "suspected", "Suspected (symptoms reported)"
        CONFIRMED = "confirmed", "Confirmed by doctor / lab"

    class Status(models.TextChoices):
        SUBMITTED = "submitted", "Submitted"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    patient_code = models.CharField(
        max_length=30, help_text="Household number + member, e.g. MDP-H112-2. Never store names or Aadhaar."
    )
    age = models.PositiveIntegerField()
    gender = models.CharField(max_length=1, choices=Gender.choices)
    village = models.ForeignKey(Village, on_delete=models.PROTECT, related_name="cases")
    symptoms = models.ManyToManyField(Symptom, related_name="cases")
    onset_date = models.DateField(help_text="Date the symptoms started")
    report_date = models.DateField(default=timezone.localdate)
    primary_source = models.ForeignKey(
        WaterSource, on_delete=models.PROTECT, related_name="primary_cases", help_text="Main drinking-water source"
    )
    other_sources = models.ManyToManyField(WaterSource, blank=True, related_name="other_cases")
    other_exposures = models.CharField(
        max_length=200, blank=True, help_text="Other possible causes, e.g. outside food, function meal"
    )
    case_type = models.CharField(max_length=20, choices=CaseType.choices, default=CaseType.SUSPECTED)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SUBMITTED)
    possible_duplicate = models.BooleanField(default=False)
    auto_verified = models.BooleanField(default=False, help_text="Passed all automatic checks, no human review needed")
    review_reason = models.CharField(max_length=300, blank=True, help_text="Why the system sent it for review")
    notes = models.TextField(blank=True)
    voice_transcript = models.TextField(blank=True, help_text="What the health worker said, if voice entry was used")
    reported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    is_demo = models.BooleanField(default=False, help_text="Simulated record created for demonstration")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-onset_date", "-id"]

    def __str__(self):
        return f"Case {self.pk} – {self.patient_code} ({self.village})"

    def symptom_list(self):
        return ", ".join(s.name for s in self.symptoms.all())


class Alert(models.Model):
    class AlertType(models.TextChoices):
        VILLAGE_SPIKE = "village_spike", "Unusual increase in village"
        SOURCE_CLUSTER = "source_cluster", "Cluster linked to a water source"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    class Status(models.TextChoices):
        PENDING_REVIEW = "pending_review", "Pending officer review"
        APPROVED = "approved", "Approved – investigation open"
        DISMISSED = "dismissed", "Dismissed"
        CLOSED = "closed", "Closed"

    OPEN_STATUSES = [Status.PENDING_REVIEW, Status.APPROVED]

    alert_type = models.CharField(max_length=20, choices=AlertType.choices)
    village = models.ForeignKey(Village, on_delete=models.CASCADE, related_name="alerts")
    water_source = models.ForeignKey(
        WaterSource, on_delete=models.CASCADE, null=True, blank=True, related_name="alerts"
    )
    window_start = models.DateField()
    window_end = models.DateField()
    case_count = models.PositiveIntegerField()
    baseline_mean = models.FloatField(default=0)
    z_score = models.FloatField(default=0)
    source_share = models.FloatField(default=0, help_text="Fraction of the village's cases linked to this source")
    attack_rate = models.FloatField(default=0, help_text="Cases per household served by the source")
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.LOW)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_REVIEW)
    ai_summary = models.TextField(blank=True)
    ai_generated = models.BooleanField(default=False, help_text="True if the summary came from the AI model")
    advisory_en = models.TextField(blank=True)
    advisory_ta = models.TextField(blank=True)
    advisory_approved = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        target = self.water_source.code if self.water_source else self.village.name
        return f"Alert #{self.pk}: {self.get_alert_type_display()} – {target}"

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    @property
    def severity_colour(self):
        return {"high": "danger", "medium": "warning", "low": "info"}[self.severity]


class Investigation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        STARTED = "started", "Investigation started"
        SAMPLE_COLLECTED = "sample_collected", "Water sample collected"
        RESULT_RECEIVED = "result_received", "Result received"
        ACTION_COMPLETED = "action_completed", "Action completed"

    alert = models.OneToOneField(Alert, on_delete=models.CASCADE, related_name="investigation")
    assigned_tester = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="investigations"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    action_taken = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Investigation for {self.alert}"

    @property
    def step_number(self):
        return [c[0] for c in self.Status.choices].index(self.status) + 1


class WaterTest(models.Model):
    class Result(models.TextChoices):
        SAFE = "safe", "Safe"
        NEEDS_ATTENTION = "attention", "Needs attention"
        UNSAFE = "unsafe", "Unsafe"

    water_source = models.ForeignKey(WaterSource, on_delete=models.CASCADE, related_name="tests")
    alert = models.ForeignKey(Alert, on_delete=models.SET_NULL, null=True, blank=True, related_name="tests")
    sample_date = models.DateField(default=timezone.localdate)
    ph = models.DecimalField("pH", max_digits=4, decimal_places=2, null=True, blank=True)
    turbidity = models.DecimalField("Turbidity (NTU)", max_digits=6, decimal_places=2, null=True, blank=True)
    tds = models.DecimalField("TDS (mg/L)", max_digits=7, decimal_places=1, null=True, blank=True)
    residual_chlorine = models.DecimalField(
        "Free residual chlorine (mg/L)", max_digits=4, decimal_places=2, null=True, blank=True
    )
    nitrate = models.DecimalField("Nitrate (mg/L)", max_digits=6, decimal_places=2, null=True, blank=True)
    total_coliform = models.PositiveIntegerField("Total coliform (per 100 mL)", null=True, blank=True)
    e_coli = models.PositiveIntegerField("E. coli (per 100 mL)", null=True, blank=True)
    suggested_result = models.CharField(max_length=10, choices=Result.choices, blank=True)
    findings = models.TextField(blank=True, help_text="Parameters outside the limits (filled automatically)")
    result = models.CharField(max_length=10, choices=Result.choices, blank=True, help_text="Final result")
    confirmed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    remarks = models.TextField(blank=True)
    tested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="water_tests"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-sample_date", "-id"]

    def __str__(self):
        return f"Test of {self.water_source.code} on {self.sample_date}"

    @property
    def display_result(self):
        return self.result or self.suggested_result


class ActivityLog(models.Model):
    """Audit trail: every important action, by a person or by the system/AI."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    action = models.CharField(max_length=200)
    detail = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        who = self.user.username if self.user else "System"
        return f"{self.timestamp:%d %b %H:%M} {who}: {self.action}"


def log(user, action, detail=""):
    ActivityLog.objects.create(user=user if user and user.is_authenticated else None, action=action, detail=detail)
