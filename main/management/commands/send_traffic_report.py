from django.core.management.base import BaseCommand

from main.traffic import build_report, email_report


class Command(BaseCommand):
    help = 'Email the last N days of traffic (two CSV files) to ADMIN_NOTIFY_EMAIL.'

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, default=7, help='How many days to include (default 7).')
        parser.add_argument(
            '--print', action='store_true', dest='print_only',
            help='Print the report to the console instead of emailing it.',
        )

    def handle(self, *args, **options):
        days = max(1, options['days'])
        if options['print_only']:
            summary_csv, pages_csv, text = build_report(days)
            self.stdout.write(text + '\n\n' + summary_csv + '\n' + pages_csv)
            return
        ok, message = email_report(days)
        self.stdout.write(self.style.SUCCESS(message) if ok else self.style.ERROR(message))