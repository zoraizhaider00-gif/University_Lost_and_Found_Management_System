"""
Moderating reports: approve, unlist (hide from the search again) and close.

Used by both the Django admin panel actions (items/admin.py) and the staff API
(POST /api/items/<id>/approve|unlist|close/), so both do exactly the same thing:
change the status, write the admin activity log and notify the reporter.
Approving a found report also tells the owner of a matching lost report (see matching.py).
"""
from functools import partial

from django.db import transaction

from audit.models import AdminActivityLog, log_admin_action
from claims.models import Notification
from claims.notifications import notify

from .matching import notify_matches
from .models import Item

# action name -> (statuses the report may have, new status, log action, message to the reporter)
MODERATION = {
    "approve": (
        (Item.PENDING,), Item.LISTED, AdminActivityLog.REPORT_APPROVED,
        "Your report was approved",
        "Your report is now listed and other users can find it in the search.",
    ),
    "unlist": (
        (Item.LISTED,), Item.PENDING, AdminActivityLog.REPORT_UNLISTED,
        "Your report was hidden from the search",
        "An administrator hid your report from the search. It waits for a new review.",
    ),
    "close": (
        (Item.PENDING, Item.LISTED, Item.MARKED_FOUND), Item.CLOSED, AdminActivityLog.REPORT_CLOSED,
        "Your report was closed",
        "An administrator closed your report.",
    ),
}


def allowed_statuses(name):
    """The statuses a report must have for the action `name`."""
    return MODERATION[name][0]


def moderate(user, items, name):
    """
    Apply the action `name` to every report in the queryset `items` that has an
    allowed status. Reports with another status are skipped. Returns how many changed.
    """
    allowed, new_status, log_action, title, message = MODERATION[name]
    done = 0
    with transaction.atomic():
        for item in items.select_for_update().filter(status__in=allowed).select_related("reporter"):
            old_status = item.status
            item.status = new_status
            item.save(update_fields=["status", "updated_at"])
            log_admin_action(
                user, log_action,
                f"Report #{item.pk} ({item.get_item_type_display().lower()}): {old_status} -> {new_status}.",
                item,
            )
            notify(item.reporter, Notification.ITEM_STATUS, title, message, item=item)
            if new_status == Item.LISTED and item.item_type == Item.FOUND:
                # An approved found report: tell the owner of the matching lost
                # report, but only once the approval is saved.
                transaction.on_commit(partial(notify_matches, item.pk))
            done += 1
    return done
