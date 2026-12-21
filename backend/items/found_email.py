"""
"Mark as Found": one click by an admin when a lost item is handed in at the
University Administration Office.

Two separate operations:

1. mark_found(admin, item_id)
   Only an approved (listed) LOST report can be marked. Its status becomes
   "found", a FoundEmail row is made (at most one per report) and the action is
   written to the admin activity log. That part is saved first; only then is
   the e-mail sent to the person who made the report.

2. retry_found_email(admin, item_id)
   Sends the e-mail again when it could not be sent. It never changes the
   report's status and never sends an e-mail that was already sent.

The report's status and the e-mail's status are kept apart: if the mail server
is down the report stays "found" and the e-mail is marked "failed".

The recipient is always the account that made the report, read from the
database when the e-mail is sent, so it works the same for e-mail/password
accounts and for "Continue with Google" accounts. Nothing sent by the browser
is used as an address.
"""
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone
from django.utils.html import escape

from audit.models import AdminActivityLog, log_admin_action
from claims.models import Notification
from claims.notifications import notify

from .matching import _valid_address
from .models import FoundEmail, Item

logger = logging.getLogger(__name__)

EMAIL_SUBJECT = "Good News! Your Lost Item Has Been Found – University Lost and Found"


class FoundActionRefused(Exception):
    """The report is not in a state that allows the action. The message says why."""


# --- the e-mail ---------------------------------------------------------------------


def build_found_email(owner, item):
    """The subject, plain-text body and HTML body, all from the saved report."""
    name = owner.full_name or "Student"
    details = [
        ("Item Name", item.title or item.category.name),
        ("Category", item.category.name),
        ("Description", item.description),
        ("Date Reported Lost", f"{item.date:%d %B %Y}"),
    ]

    text = "\n".join([
        f"Dear {name},",
        "",
        "We are pleased to inform you that the item you reported as lost has now been found.",
        "",
        "Here are the details of your item:",
        "",
        *[f"  * {label}: {value}" for label, value in details],
        "",
        "Your item is currently available at the University Administration Office.",
        "",
        "Please visit the Admin Office to verify your ownership and collect your missing item.",
        "",
        "Kindly bring your university identification card or another appropriate form of "
        "identification for verification.",
        "",
        "Thank you for using the University Lost and Found Management System.",
        "",
        "Best Regards,",
        "University Lost and Found Management System",
        "University of Lahore",
    ])

    rows = "".join(
        f'<tr><td style="padding:8px 12px;border-bottom:1px solid #e5e9f2;color:#5b6478;'
        f'white-space:nowrap;vertical-align:top;">{escape(label)}</td>'
        f'<td style="padding:8px 12px;border-bottom:1px solid #e5e9f2;color:#0f1f3d;'
        f'font-weight:600;">{escape(value)}</td></tr>'
        for label, value in details
    )
    paragraph = 'style="margin:0 0 14px;font-size:15px;line-height:1.55;color:#1f2a44;"'
    html = f"""<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f2f5fb;font-family:Arial,Helvetica,sans-serif;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f2f5fb;">
<tr><td align="center" style="padding:24px 12px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="max-width:560px;background:#ffffff;border-radius:12px;overflow:hidden;">
<tr><td style="background:#0f2a5c;padding:20px 24px;color:#ffffff;font-size:18px;font-weight:bold;">
University Lost &amp; Found</td></tr>
<tr><td style="padding:24px;">
<p {paragraph}>Dear {escape(name)},</p>
<p {paragraph}>We are pleased to inform you that the item you reported as lost has now been found.</p>
<p {paragraph}><strong>Here are the details of your item:</strong></p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="border:1px solid #e5e9f2;border-radius:8px;border-collapse:separate;font-size:14px;margin:0 0 18px;">
{rows}
</table>
<p {paragraph}>Your item is currently available at the <strong>University Administration Office</strong>.</p>
<p {paragraph}>Please visit the Admin Office to verify your ownership and collect your missing item.</p>
<p {paragraph}>Kindly bring your university identification card or another appropriate form of
identification for verification.</p>
<p {paragraph}>Thank you for using the University Lost and Found Management System.</p>
<p style="margin:0;font-size:15px;line-height:1.55;color:#1f2a44;">Best Regards,<br>
<strong>University Lost and Found Management System</strong><br>University of Lahore</p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""
    return EMAIL_SUBJECT, text, html


def send_found_email(record_id):
    """
    Try to send the e-mail of one FoundEmail row. Returns (record, tried):
    tried is False when nothing was done because the e-mail was already sent
    or the report is no longer marked as found.

    The row stays locked while sending, so two clicks at the same moment
    cannot both send it: the second one waits and then sees "sent".
    """
    with transaction.atomic():
        record = (
            FoundEmail.objects.select_for_update()
            .select_related("item__reporter", "item__category")
            .get(pk=record_id)
        )
        item = record.item
        if record.status == FoundEmail.SENT or item.status != Item.MARKED_FOUND:
            return record, False

        owner = item.reporter  # read from the database just now
        record.attempts += 1
        record.last_attempt_at = timezone.now()
        if not owner.is_active or not _valid_address(owner.email or ""):
            logger.warning("Found e-mail for item #%s not sent: user #%s has no usable address", item.pk, owner.pk)
            record.status = FoundEmail.FAILED
            record.last_error = "The reporter's account has no valid e-mail address."
        else:
            subject, text, html = build_found_email(owner, item)
            message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [owner.email])
            message.attach_alternative(html, "text/html")
            try:
                message.send()
            except Exception as error:  # the mail server is down, wrong password, ...
                logger.exception("Could not send the found e-mail for item #%s", item.pk)
                record.status = FoundEmail.FAILED
                record.last_error = f"{type(error).__name__}: {error}"[:255]
            else:
                record.status = FoundEmail.SENT
                record.sent_at = timezone.now()
                record.last_error = ""
        record.save(update_fields=["status", "attempts", "last_attempt_at", "sent_at", "last_error"])
    return record, True


# --- operation 1: Mark as Found ----------------------------------------------------


def _record_found(admin, item):
    """Save the "found" status, the e-mail row, the log entry and a website notification."""
    item.status = Item.MARKED_FOUND
    item.save(update_fields=["status", "updated_at"])
    record, _ = FoundEmail.objects.get_or_create(item=item)
    log_admin_action(
        admin, AdminActivityLog.REPORT_FOUND,
        f"Report #{item.pk} (lost): listed -> found. The item is at the Administration Office.",
        item,
    )
    notify(
        item.reporter, Notification.ITEM_STATUS, "Your lost item has been found",
        "Your item is at the University Administration Office. Bring your university ID card to collect it.",
        item=item,
    )
    return record


def mark_found(admin, item_id):
    """
    Mark one approved lost report as found and e-mail its reporter.
    Returns the FoundEmail row. Raises FoundActionRefused when not allowed.
    """
    with transaction.atomic():
        # Locking the report means a second click waits here and is then refused.
        item = Item.objects.select_for_update().select_related("reporter").filter(pk=item_id).first()
        if item is None:
            raise FoundActionRefused("This report does not exist.")
        if item.item_type != Item.LOST:
            raise FoundActionRefused("Only a lost report can be marked as found.")
        if item.status == Item.MARKED_FOUND:
            raise FoundActionRefused("This report is already marked as found.")
        if item.status != Item.LISTED:
            raise FoundActionRefused("Only an approved (listed) lost report can be marked as found.")
        record = _record_found(admin, item)
    # The status is saved now. Sending the e-mail can no longer undo it.
    record, _ = send_found_email(record.pk)
    return record


# --- operation 2: Retry Email ------------------------------------------------------


def retry_found_email(admin, item_id):
    """
    Send the e-mail of a report that is marked as found but whose e-mail was
    not sent. Returns the FoundEmail row. Raises FoundActionRefused when the
    e-mail was already sent or the report is not marked as found.
    """
    item = Item.objects.filter(pk=item_id).first()
    if item is None:
        raise FoundActionRefused("This report does not exist.")
    if item.status != Item.MARKED_FOUND:
        raise FoundActionRefused("Only a report that is marked as found has an e-mail to send.")
    record, _ = FoundEmail.objects.get_or_create(item=item)
    if record.status == FoundEmail.SENT:
        raise FoundActionRefused("The e-mail was already sent, so it is not sent again.")
    record, tried = send_found_email(record.pk)
    if not tried:  # another click sent it a moment ago
        raise FoundActionRefused("The e-mail was already sent, so it is not sent again.")
    return record
