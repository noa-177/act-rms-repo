"""
Run this once per day (manually, or scheduled via Windows Task Scheduler
/ cron) to:
  - sync submission rows for new students
  - update On Time / Late / Missed statuses
  - send 7 / 3 / 1 day reminder notifications

Usage:
    python manage.py check_deadlines
"""

from django.core.management.base import BaseCommand
from deadlines.services import run_daily_deadline_check


class Command(BaseCommand):
    help = "Sync deadline submissions, update statuses, and send 7/3/1-day reminders."

    def handle(self, *args, **options):
        self.stdout.write("Checking all active deadlines...")
        processed = run_daily_deadline_check()
        if processed:
            for title in processed:
                self.stdout.write(f"  Processed: {title}")
            self.stdout.write(self.style.SUCCESS(
                f"\nDone. {len(processed)} active deadline(s) checked."
            ))
        else:
            self.stdout.write("No active deadlines found.")