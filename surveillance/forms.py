from django import forms
from django.contrib.auth.models import User
from django.utils import timezone

from accounts.models import Role

from .models import Alert, CaseReport, Investigation, WaterSource, WaterTest


class DateInput(forms.DateInput):
    input_type = "date"


class CaseReportForm(forms.ModelForm):
    class Meta:
        model = CaseReport
        fields = [
            "patient_code", "age", "gender", "symptoms", "onset_date", "primary_source", "other_sources",
            "other_exposures", "case_type", "notes", "voice_transcript",
        ]
        widgets = {
            "symptoms": forms.CheckboxSelectMultiple,
            "other_sources": forms.CheckboxSelectMultiple,
            "onset_date": DateInput,
            "notes": forms.Textarea(attrs={"rows": 2}),
            "voice_transcript": forms.HiddenInput,
        }

    def __init__(self, *args, village=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.village = village
        sources = WaterSource.objects.filter(village=village, is_active=True) if village else WaterSource.objects.none()
        self.fields["primary_source"].queryset = sources
        self.fields["other_sources"].queryset = sources
        self.fields["other_sources"].required = False
        self.fields["onset_date"].widget.attrs["max"] = timezone.localdate().isoformat()
        for name, field in self.fields.items():
            if not isinstance(field.widget, (forms.CheckboxSelectMultiple, forms.HiddenInput)):
                css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
                field.widget.attrs["class"] = css

    def clean_onset_date(self):
        d = self.cleaned_data["onset_date"]
        if d > timezone.localdate():
            raise forms.ValidationError("Onset date cannot be in the future.")
        return d

    def clean(self):
        data = super().clean()
        primary, others = data.get("primary_source"), data.get("other_sources")
        if primary and others is not None:
            data["other_sources"] = others.exclude(pk=primary.pk)
        return data


class WaterTestForm(forms.ModelForm):
    class Meta:
        model = WaterTest
        fields = [
            "water_source", "sample_date", "ph", "turbidity", "tds", "residual_chlorine", "nitrate",
            "total_coliform", "e_coli", "remarks",
        ]
        widgets = {"sample_date": DateInput, "remarks": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"


def testers():
    return User.objects.filter(profile__role=Role.WATER_TESTER, is_active=True)


class InvestigationForm(forms.ModelForm):
    class Meta:
        model = Investigation
        fields = ["assigned_tester", "status", "action_taken"]
        widgets = {"action_taken": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_tester"].queryset = testers()
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-select" if isinstance(field.widget, forms.Select) else "form-control"


class AdvisoryForm(forms.ModelForm):
    class Meta:
        model = Alert
        fields = ["advisory_en", "advisory_ta"]
        labels = {"advisory_en": "Advisory (English)", "advisory_ta": "Advisory (Tamil)"}
        widgets = {
            "advisory_en": forms.Textarea(attrs={"rows": 4, "class": "form-control"}),
            "advisory_ta": forms.Textarea(attrs={"rows": 4, "class": "form-control"}),
        }


class AssociationForm(forms.Form):
    association_status = forms.ChoiceField(
        choices=WaterSource.AssociationStatus.choices, widget=forms.Select(attrs={"class": "form-select"})
    )
