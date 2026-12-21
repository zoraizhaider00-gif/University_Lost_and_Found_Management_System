"""
python manage.py retry_match_emails

Sends again the "Your Lost Item Has Been Found" e-mails that could not be sent
(for example because the internet or the mail server was down). An e-mail that
was already sent is never sent twice.
"""
from django.core.management.base import BaseCommand

from items.matching import retry_failed_emails


class Command(BaseCommand):
    help = "Send again the lost-item match e-mails that could not be sent."

    def handle(self, *args, **options):
        sent = retry_failed_emails()
        self.stdout.write(self.style.SUCCESS(f"{sent} match e-mail(s) sent."))
