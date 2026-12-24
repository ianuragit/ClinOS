from django import forms
from django.utils import timezone

from .forms import ChartAction, Vitals
from .models import Allergy, Diagnosis, Medication, Prescription


def calendar():
    return forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class HistoryForm(ChartAction):
    history_revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput)

    def clean(self):
        data = super().clean() or {}
        for key in ("onset", "started", "stopped"):
            date = data.get(key)
            if date and not self.patient.birth_date <= date <= timezone.localdate():
                self.add_error(key, "Choose a date between birth and today.")
        return data


class ProblemForm(HistoryForm, forms.ModelForm):
    class Meta:
        model = Diagnosis
        fields = ["name", "verification", "onset", "system", "code", "narrative"]
        labels = {
            "name": "Diagnosis",
            "system": "Coding system and version",
            "code": "Clinical code",
        }
        widgets = {"onset": calendar(), "narrative": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        data = super().clean()
        if bool(data.get("system")) != bool(data.get("code")):
            raise forms.ValidationError(
                "Provide both a coding system and a code, or neither."
            )
        return data


class AllergyForm(HistoryForm, forms.ModelForm):
    class Meta:
        model = Allergy
        fields = ["name", "reaction", "severity", "verification"]
        labels = {"name": "Allergen", "reaction": "Reported reaction"}


class MedicationForm(HistoryForm, forms.ModelForm):
    class Meta:
        model = Medication
        fields = ["name", "instructions", "source", "started", "stopped"]
        labels = {
            "name": "Medication",
            "instructions": "Reported dose, route and frequency",
            "started": "Start date (optional)",
            "stopped": "Stop date (leave blank if current)",
        }
        widgets = {"started": calendar(), "stopped": calendar()}

    def clean(self):
        data = super().clean()
        if (
            data.get("started")
            and data.get("stopped")
            and data["stopped"] < data["started"]
        ):
            self.add_error("stopped", "Stop date cannot precede the start date.")
        return data


class PrescriptionForm(HistoryForm, forms.ModelForm):
    class Meta:
        model = Prescription
        fields = [
            "name",
            "strength",
            "dose",
            "route",
            "frequency",
            "duration",
            "quantity",
            "instructions",
        ]
        labels = {
            "name": "Medication",
            "strength": "Strength and formulation",
            "dose": "Dose with unit",
            "quantity": "Quantity with unit",
            "instructions": "Patient instructions",
        }


class Review(HistoryForm):
    reviewed = forms.BooleanField(
        label="I reviewed this patient's recorded allergies, medications and prescription details."
    )


class End(HistoryForm):
    reason = forms.CharField(label="Reason for change", max_length=300)


class Withdraw(ChartAction):
    reason = forms.CharField(label="Reason for correction", max_length=300)


class Replace(Vitals):
    reason = forms.CharField(label="Reason for correction", max_length=300)

    def __init__(self, *args, reading, **kwargs):
        super().__init__(*args, **kwargs)
        keys = (
            ["systolic", "diastolic"] if reading.kind == "pressure" else [reading.kind]
        )
        for key in list(self.fields):
            if key not in [*keys, "context", "revision", "confirm", "reason"]:
                del self.fields[key]
        self.order_fields([*keys, "context", "reason", "confirm"])
