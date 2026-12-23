import uuid

from django.contrib.auth.models import User
from django.db import models

from .vitals import VITALS


class Organization(models.Model):
    name = models.CharField(max_length=120, unique=True)


class Facility(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT)
    name = models.CharField(max_length=120)


class Assignment(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT)
    role = models.CharField(
        max_length=16,
        choices=[
            ("clinician", "Clinician"),
            ("reception", "Reception"),
            ("auditor", "Auditor"),
        ],
    )


class Entry(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(User, on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["-created", "id"]


def record_number():
    return uuid.uuid4().hex[:12].upper()


class Patient(Entry):
    history_revision = models.PositiveIntegerField(default=0)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT)
    name = models.CharField("Full name", max_length=150)
    birth_date = models.DateField("Date of birth")
    mrn = models.CharField(
        max_length=12, default=record_number, unique=True, editable=False
    )


class Appointment(Entry):
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    clinician = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="bookings"
    )
    starts = models.DateTimeField(db_index=True)
    state = models.CharField(
        max_length=16,
        choices=[
            ("booked", "Booked"),
            ("waiting", "Checked in"),
            ("seen", "In visit"),
            ("completed", "Completed"),
            ("cancelled", "Cancelled"),
        ],
        default="booked",
    )
    checked_in = models.DateTimeField(null=True)
    checked_by = models.ForeignKey(
        User, on_delete=models.PROTECT, related_name="+", null=True
    )

    class Meta:
        ordering = ["starts", "pk"]
        constraints = [
            models.UniqueConstraint(
                fields=[field, "starts"],
                condition=~models.Q(state="cancelled"),
                name=f"unique_{field}_slot",
            )
            for field in ["patient", "clinician"]
        ]


class Encounter(Entry):
    appointment = models.OneToOneField(Appointment, null=True, on_delete=models.PROTECT)
    revision = models.PositiveIntegerField(default=0)
    completed = models.DateTimeField(null=True)
    completed_by = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )

    patient = models.ForeignKey(Patient, on_delete=models.PROTECT)
    reason = models.CharField("Reason for visit", max_length=200)


class Audit(models.Model):
    actor = models.ForeignKey(User, on_delete=models.PROTECT)
    facility = models.ForeignKey(Facility, null=True, on_delete=models.PROTECT)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=64)
    target = models.UUIDField(null=True)


SOAP_FIELDS = ("subjective", "objective", "assessment", "plan")


class Note(Entry):
    @property
    def sections(self):
        return [(label, self.soap[label]) for label in SOAP_FIELDS] if self.soap else []

    soap = models.JSONField(default=dict, blank=True)
    encounter = models.ForeignKey(Encounter, on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    state = models.CharField(
        max_length=12,
        choices=[("draft", "Draft"), ("signed", "Signed"), ("amended", "Amended")],
    )
    body = models.TextField(max_length=12000)
    rationale = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["encounter", "version"], name="unique_note_version"
            )
        ]


class Observation(Entry):
    original_time = models.DateTimeField(null=True)

    @property
    def status(self):
        if hasattr(self, "correction"):
            return "entered-in-error"
        return "corrected" if self.original_time else "final"

    encounter = models.ForeignKey(Encounter, on_delete=models.PROTECT)
    kind = models.CharField(
        max_length=16,
        choices=[(key, m.label) for key, m in VITALS.items()]
        + [("pressure", "Blood pressure")],
    )
    value = models.DecimalField(max_digits=7, decimal_places=3)
    diastolic = models.PositiveSmallIntegerField(null=True)
    context = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["-created", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        kind="pressure",
                        diastolic__isnull=False,
                        value__gt=models.F("diastolic"),
                    )
                    | (~models.Q(kind="pressure") & models.Q(diastolic__isnull=True))
                ),
                name="paired_pressure",
            )
        ]

    @property
    def reading(self):
        if self.kind == "pressure":
            return f"{self.value:.0f}/{self.diastolic} mmHg"
        spec = VITALS[self.kind]
        return f"{self.value:.{spec.places}f} {spec.unit}"


class Correction(Entry):
    original = models.OneToOneField(
        Observation, on_delete=models.PROTECT, related_name="correction"
    )
    replacement = models.OneToOneField(
        Observation, on_delete=models.PROTECT, related_name="origin", null=True
    )
    reason = models.CharField(max_length=300)


class ClinicalEntry(Entry):
    encounter = models.ForeignKey(Encounter, on_delete=models.PROTECT)
    name = models.CharField(max_length=160)
    ended = models.DateTimeField(null=True)
    ended_by = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )
    end_reason = models.CharField(max_length=300, blank=True)
    end_visit = models.ForeignKey(
        Encounter, null=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta(Entry.Meta):
        abstract = True


class Diagnosis(ClinicalEntry):
    verification = models.CharField(
        max_length=20,
        choices=[("provisional", "Provisional"), ("confirmed", "Confirmed")],
    )
    onset = models.DateField(null=True, blank=True)
    system = models.CharField(max_length=80, blank=True)
    code = models.CharField(max_length=50, blank=True)
    narrative = models.TextField(max_length=1000, blank=True)


class Allergy(ClinicalEntry):
    reaction = models.CharField(max_length=300)
    severity = models.CharField(
        max_length=16,
        choices=[(s, s.title()) for s in ("unknown", "mild", "moderate", "severe")],
    )
    verification = models.CharField(
        max_length=16, choices=[("reported", "Reported"), ("confirmed", "Confirmed")]
    )


class Medication(ClinicalEntry):
    instructions = models.CharField(max_length=400)
    source = models.CharField(
        max_length=20,
        choices=[
            ("patient", "Patient reported"),
            ("caregiver", "Caregiver reported"),
            ("record", "Prior record"),
        ],
    )
    started = models.DateField(null=True, blank=True)
    stopped = models.DateField(null=True, blank=True)


class Prescription(ClinicalEntry):
    strength = models.CharField(max_length=80)
    dose = models.CharField(max_length=80)
    route = models.CharField(max_length=80)
    frequency = models.CharField(max_length=100)
    duration = models.CharField(max_length=100)
    quantity = models.CharField(max_length=80)
    instructions = models.CharField(max_length=400)
    signed = models.DateTimeField(null=True)
    signed_by = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )
    reviewed_revision = models.PositiveIntegerField(null=True)


class Request(Entry):
    """Local service requests and reminders. Nothing is transmitted."""

    encounter = models.ForeignKey(Encounter, on_delete=models.PROTECT)
    kind = models.CharField(
        max_length=12,
        choices=[
            ("lab", "Laboratory"),
            ("imaging", "Radiology"),
            ("referral", "Referral"),
            ("followup", "Follow-up"),
        ],
    )
    title = models.CharField(max_length=160)
    indication = models.CharField(max_length=600)
    priority = models.CharField(
        max_length=12,
        choices=[("routine", "Routine"), ("urgent", "Urgent"), ("stat", "Immediate")],
    )
    destination = models.CharField(max_length=160, blank=True)
    due = models.DateField()
    owner = models.ForeignKey(User, on_delete=models.PROTECT, related_name="+")
    state = models.CharField(
        max_length=12,
        default="active",
        choices=[
            ("active", "Open"),
            ("completed", "Completed"),
            ("revoked", "Cancelled"),
        ],
    )
    closed = models.DateTimeField(null=True)
    closed_by = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )
    outcome = models.CharField(max_length=600, blank=True)

    @property
    def diagnostic(self):
        return self.kind in ("lab", "imaging")


class Report(Entry):
    order = models.ForeignKey(Request, on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    source = models.CharField(max_length=160)
    findings = models.TextField(max_length=10000)
    flag = models.CharField(
        max_length=16,
        choices=[
            ("unknown", "Unspecified"),
            ("normal", "Normal"),
            ("abnormal", "Abnormal"),
            ("critical", "Critical"),
        ],
    )
    status = models.CharField(
        max_length=12,
        choices=[
            ("preliminary", "Preliminary"),
            ("final", "Final"),
            ("corrected", "Corrected"),
        ],
    )
    reason = models.CharField(max_length=300, blank=True)
    superseded = models.DateTimeField(null=True)
    acknowledged = models.DateTimeField(null=True)
    reviewer = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )
    review = models.CharField(max_length=600, blank=True)

    class Meta:
        ordering = ["-version"]
        constraints = [
            models.UniqueConstraint(
                fields=["order", "version"], name="unique_report_version"
            ),
            models.UniqueConstraint(
                fields=["order"],
                condition=models.Q(superseded=None),
                name="current_report",
            ),
        ]


class Document(Entry):
    encounter = models.ForeignKey(Encounter, on_delete=models.PROTECT)
    category = models.CharField(
        max_length=20,
        choices=[
            ("letter", "Referral letter"),
            ("report", "External report"),
            ("certificate", "Certificate"),
            ("other", "Clinical document"),
        ],
    )
    title = models.CharField(max_length=160)
    source = models.CharField(max_length=160)
    date = models.DateField()
    body = models.TextField(max_length=50000)
    imported = models.BooleanField(default=False)
    withdrawn = models.DateTimeField(null=True)
    withdrawn_by = models.ForeignKey(
        User, null=True, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=300, blank=True)
