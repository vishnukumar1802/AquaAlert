from django.core.management.base import BaseCommand

from surveillance import demo
from surveillance.models import CaseReport


class Command(BaseCommand):
    help = "Load demo villages, water sources, users and 8 weeks of normal (simulated) case history."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete all existing AquaAlert data first")
        parser.add_argument(
            "--with-outbreak", action="store_true", help="Also load the Madampatti outbreak scenario"
        )

    def handle(self, *args, **opts):
        if opts["reset"]:
            demo.reset_all()
            self.stdout.write("Existing data deleted.")
        elif CaseReport.objects.exists():
            self.stdout.write(self.style.WARNING("Data already exists. Use --reset to start again."))
            return

        demo.create_master_data()
        n = demo.create_baseline()
        self.stdout.write(self.style.SUCCESS(f"Created 3 villages, 7 water sources, 6 users and {n} past cases."))

        if opts["with_outbreak"]:
            alerts = demo.create_outbreak()
            self.stdout.write(self.style.SUCCESS(f"Outbreak scenario loaded; {len(alerts)} alert(s) raised."))

        self.stdout.write("\nDemo logins (password for all: %s)" % demo.DEMO_PASSWORD)
        for username, *_rest in demo.USERS:
            self.stdout.write(f"  {username}")
