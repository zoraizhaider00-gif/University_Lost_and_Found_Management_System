"""
Telling the owner when the item in their lost report has been found.

When does it run?
    Only when an admin approves a FOUND report, that is when the report changes
    from "pending" to "listed" (the Approve button on the website, the Approve
    action in the admin panel, or setting the status to Listed in the admin
    panel). It never runs when a report is submitted, opened, edited, unlisted
    or closed, and never for a lost report.

Which lost reports are compared?
    Only lost reports that are approved ("listed"), in the same category, lost
    on the day the item was found or up to MATCH_WINDOW_DAYS before, and
    reported by someone other than the finder whose account is active.

How is a match decided?
    Each of those lost reports gets a score:
        item names share a word ("Black wallet" / "Wallet")   +3
        same location                                         +2
        each description word they share (at most 3)          +1
    A lost report is a match when it scores at least MIN_SCORE *and* either the
    names share a word or the location is the same. So a wallet is matched with
    a wallet, a phone with a phone, an ID card with an ID card, while two
    unrelated items that only happen to be in the same category are not.

What if several people match?
    The owner with the clearly best score is told. If two or more owners share
    the best score, nobody is e-mailed: the admins get a notification on the
    website listing the possible matches, so they can check them first.

What does the owner get?
    A notification on the website and the e-mail "Good News! Your Lost Item Has
    Been Found", sent to the address stored in their account (the same for
    e-mail/password and Google accounts). The finder is never told, and the
    e-mail shows nothing private about the finder.

Duplicates and failures
    Each owner is told about a found item once (one notification row per
    owner and found item). If the e-mail could not be sent, the notification
    keeps email_sent = False and the e-mail can be sent again later with
    "python manage.py retry_match_emails"; an e-mail that was sent is never
    sent twice.
"""
import datetime
import logging
import re

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.core.validators import validate_email
from django.db import transaction
from django.utils.html import escape

from claims.models import Notification
from claims.notifications import notify

from .models import Item

logger = logging.getLogger(__name__)

# A found item counts for losses up to this many days before it was found.
MATCH_WINDOW_DAYS = 30

NAME_SCORE = 3
LOCATION_SCORE = 2
DESCRIPTION_WORD_SCORE = 1
MAX_DESCRIPTION_WORDS = 3
MIN_SCORE = 3

EMAIL_SUBJECT = "Good News! Your Lost Item Has Been Found – University Lost and Found"

# Words that say nothing about which item it is.
IGNORED_WORDS = {
    "the", "and", "with", "for", "from", "not", "has", "have", "was", "are", "its", "this", "that",
    "item", "items", "lost", "found", "some", "one", "two", "small", "big", "new", "old",
    "near", "inside", "outside", "university", "campus", "left", "there", "very",
}


# --- Comparing two reports -------------------------------------------------------

def _words(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {word for word in words if len(word) >= 3 and word not in IGNORED_WORDS}


def _name_words(item):
    # A report without a name is described by its category instead.
    return _words(item.title or item.category.name)


def match_score(lost, found):
    """
    How well the lost report fits the found report (0 = not a match).

    The category, dates and statuses are checked by the database query in
    find_matches(); this only looks at the name, place and description.
    """
    same_name = bool(_name_words(lost) & _name_words(found))
    same_place = lost.location_id == found.location_id
    if not (same_name or same_place):
        return 0
    shared_description = _words(lost.description) & _words(found.description)
    score = (
        (NAME_SCORE if same_name else 0)
        + (LOCATION_SCORE if same_place else 0)
        + DESCRIPTION_WORD_SCORE * min(len(shared_description), MAX_DESCRIPTION_WORDS)
    )
    return score if score >= MIN_SCORE else 0


def find_matches(found):
    """
    The approved lost reports that may be the found item, best first, as a list
    of (score, lost report). Only one report per owner (their best one).
    """
    candidates = Item.objects.select_related("reporter", "category", "location").filter(
        item_type=Item.LOST,
        status=Item.LISTED,
        category_id=found.category_id,
        date__lte=found.date,
        date__gte=found.date - datetime.timedelta(days=MATCH_WINDOW_DAYS),
        reporter__is_active=True,
    ).exclude(reporter_id=found.reporter_id)

    best_per_owner = {}
    for lost in candidates:
        score = match_score(lost, found)
        if score and score > best_per_owner.get(lost.reporter_id, (0, None))[0]:
            best_per_owner[lost.reporter_id] = (score, lost)
    return sorted(best_per_owner.values(), key=lambda pair: (-pair[0], pair[1].pk))


# --- The e-mail --------------------------------------------------------------------

def _details(lost, found):
    return [
        ("Item Name", found.title or lost.title or found.category.name),
        ("Category", found.category.name),
        ("Date Reported Lost", f"{lost.date:%d %B %Y}"),
        ("Date Found", f"{found.date:%d %B %Y}"),
        ("Location Found", found.location.name),
    ]


def build_email(owner, lost, found):
    """The subject, plain-text body and HTML body of the e-mail to the owner."""
    name = owner.full_name or "Student"
    details = _details(lost, found)

    text = "\n".join([
        f"Dear {name},",
        "",
        "We are pleased to inform you that an item matching your lost-item report has been found.",
        "",
        "Here are the details:",
        "",
        *[f"  * {label}: {value}" for label, value in details],
        "",
        "Your item has been received and is currently available at the University Administration Office.",
        "",
        "You can visit the Admin Office to verify your ownership and collect your missing item.",
        "Please bring your university identification card or another appropriate form of "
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
<p {paragraph}>We are pleased to inform you that an item matching your lost-item report has been found.</p>
<p {paragraph}><strong>Here are the details:</strong></p>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0"
       style="border:1px solid #e5e9f2;border-radius:8px;border-collapse:separate;font-size:14px;margin:0 0 18px;">
{rows}
</table>
<p {paragraph}>Your item has been received and is currently available at the
<strong>University Administration Office</strong>.</p>
<p {paragraph}>You can visit the Admin Office to verify your ownership and collect your missing item.
Please bring your university identification card or another appropriate form of identification for verification.</p>
<p {paragraph}>Thank you for using the University Lost and Found Management System.</p>
<p style="margin:0;font-size:15px;line-height:1.55;color:#1f2a44;">Best Regards,<br>
University Lost and Found Management System<br>University of Lahore</p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""
    return EMAIL_SUBJECT, text, html


def _valid_address(address):
    try:
        validate_email(address)
    except ValidationError:
        return False
    return True


def send_match_email(notification, lost, found):
    """
    E-mail the owner about the match and set email_sent = True when it worked.

    The address always comes from the owner's account in the database. The
    notification row is locked, so the same e-mail cannot be sent twice even if
    this runs twice at the same time. Returns True when the e-mail was sent now.
    """
    with transaction.atomic():
        notification = Notification.objects.select_for_update().select_related("user").get(pk=notification.pk)
        if notification.email_sent:
            return False
        owner = notification.user
        if not owner.is_active or not _valid_address(owner.email or ""):
            logger.warning("Match e-mail not sent: user #%s has no valid e-mail address", owner.pk)
            return False
        subject, text, html = build_email(owner, lost, found)
        message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, [owner.email])
        message.attach_alternative(html, "text/html")
        try:
            message.send()
        except Exception:
            logger.exception("Could not send the match e-mail to user #%s (notification #%s)",
                             owner.pk, notification.pk)
            return False
        notification.email_sent = True
        notification.save(update_fields=["email_sent"])
        return True


# --- Telling people ------------------------------------------------------------

def _tell_owner(lost, found):
    """Create the owner's notification once, then send the e-mail if it was not sent yet."""
    owner = lost.reporter
    with transaction.atomic():
        # Lock the found report so two approvals cannot create two notifications.
        Item.objects.select_for_update().filter(pk=found.pk).first()
        notification = Notification.objects.filter(
            user=owner, item=found, notification_type=Notification.ITEM_MATCH,
        ).first()
        if notification is None:
            lost_name = lost.title or lost.category.name
            notification = notify(
                owner, Notification.ITEM_MATCH,
                "Your lost item may have been found",
                f"An item matching your lost report \"{lost_name}\" has been found: "
                f"{found.title or found.category.name}, found at {found.location.name} on "
                f"{found.date:%d %B %Y}. It is at the University Administration Office. "
                "Bring your university ID card to verify ownership and collect it.",
                item=found,
            )
    # Sends the e-mail only if it was not sent before (also retries a failed one).
    send_match_email(notification, lost, found)
    return notification


def _ask_admins(found, matches):
    """Several owners fit equally well: ask the admins to check instead of e-mailing anyone."""
    from django.contrib.auth import get_user_model

    reports = ", ".join(f"#{lost.pk} ({lost.title or lost.category.name})" for _, lost in matches)
    for admin in get_user_model().objects.filter(is_staff=True, is_active=True):
        if Notification.objects.filter(user=admin, item=found, notification_type=Notification.ITEM_MATCH).exists():
            continue
        notify(
            admin, Notification.ITEM_MATCH,
            "Found item matches more than one lost report",
            f"The found report #{found.pk} ({found.title or found.category.name}) fits several lost "
            f"reports equally well: {reports}. No e-mail was sent. Please check them and contact the owner.",
            item=found,
        )


def notify_matches(found_id):
    """
    Run after a found report has been approved. Returns the lost reports whose
    owners were told (an empty list when nobody was).

    It never raises: a problem here must not undo or block the approval.
    """
    try:
        found = Item.objects.select_related("reporter", "category", "location").get(pk=found_id)
        if found.item_type != Item.FOUND or found.status != Item.LISTED:
            return []
        matches = find_matches(found)
        if not matches:
            return []
        if len(matches) > 1 and matches[0][0] == matches[1][0]:
            best = [pair for pair in matches if pair[0] == matches[0][0]]
            _ask_admins(found, best)
            return []
        lost = matches[0][1]
        _tell_owner(lost, found)
        return [lost]
    except Exception:
        logger.exception("Could not check found report #%s for matching lost reports", found_id)
        return []


def retry_failed_emails():
    """
    Send again the match e-mails that could not be sent. Returns how many were sent.
    Used by "python manage.py retry_match_emails".
    """
    sent = 0
    unsent = Notification.objects.filter(
        notification_type=Notification.ITEM_MATCH, email_sent=False, item__isnull=False,
    ).select_related("user", "item__category", "item__location")
    for notification in unsent:
        found = notification.item
        if found.item_type != Item.FOUND or found.status != Item.LISTED:
            continue
        # Only owners' notifications have a matching lost report; the admins'
        # "please check" notifications are never e-mailed and are skipped here.
        owner_matches = [lost for _, lost in find_matches(found) if lost.reporter_id == notification.user_id]
        if owner_matches and send_match_email(notification, owner_matches[0], found):
            sent += 1
    return sent
