from django.contrib import admin

from .models import ActivityLog, Alert, CaseReport, Investigation, Symptom, Village, WaterSource, WaterTest


class WaterSourceInline(admin.TabularInline):
    model = WaterSource
    extra = 1
    fields = ("code", "name", "source_type", "households_served", "latitude", "longitude", "is_active")


@admin.register(Village)
class VillageAdmin(admin.ModelAdmin):
    list_display = ("name", "district", "block", "population")
    search_fields = ("name", "district")
    inlines = [WaterSourceInline]


@admin.register(WaterSource)
class WaterSourceAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "village", "source_type", "households_served", "association_status")
    list_filter = ("village", "source_type", "association_status")
    search_fields = ("code", "name")


@admin.register(Symptom)
class SymptomAdmin(admin.ModelAdmin):
    list_display = ("name", "keywords")


@admin.register(CaseReport)
class CaseReportAdmin(admin.ModelAdmin):
    list_display = ("id", "patient_code", "village", "onset_date", "primary_source", "status", "is_demo")
    list_filter = ("village", "status", "case_type", "is_demo")
    search_fields = ("patient_code",)
    filter_horizontal = ("symptoms", "other_sources")


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    list_display = ("id", "alert_type", "village", "water_source", "case_count", "severity", "status", "created_at")
    list_filter = ("alert_type", "severity", "status")


admin.site.register(Investigation)
admin.site.register(WaterTest)


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "user", "action")
    readonly_fields = ("timestamp", "user", "action", "detail")
