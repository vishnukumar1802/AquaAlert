from django.core.management.base import BaseCommand

from surveillance.engine import run_detection


class Command(BaseCommand):
    help = "Run outbreak detection for all villages. Schedule it daily with Task Scheduler / cron if you like."

    def handle(self, *args, **opts):
        alerts = run_detection()
        if not alerts:
            self.stdout.write("No new alerts.")
        for a in alerts:
            self.stdout.write(self.style.WARNING(f"NEW {a} – {a.case_count} cases, severity {a.get_severity_display()}"))
