"""
The claim verification and return rules.

They live in one place so the API and the Django admin panel behave exactly
the same way. Every step is saved in one database transaction, writes a row
in the admin activity log and notifies the people involved.

    start review   pending -> under_review          (claimant notified)
    approve        pending / under_review -> approved
                   the item becomes "closed", every other open claim for it is
                   rejected, a return record (awaiting hand-over) is created and
                   e-mails are sent
    reject         pending / under_review -> rejected   (claimant e-mailed)
    complete       approved -> completed
                   the return record is completed with the hand-over date
"""
from functools import partial

from django.db import transaction
from django.utils import timezone

from audit.models import AdminActivityLog, log_admin_action
from items.models import Item

from .models import Claim, ItemReturn, Notification
from .notifications import notify


class ClaimError(Exception):
    """The claim cannot be changed this way (the message explains why)."""


def item_text(item):
    name = item.title or item.category.name
    return f"{name} (item #{item.pk}, {item.location.name}, {item.date:%d %B %Y})"


def _locked_claim(claim):
    return Claim.objects.select_for_update().select_related(
        "claimant", "item__category", "item__location"
    ).get(pk=claim.pk)


def start_review(claim, admin_user, remarks=""):
    with transaction.atomic():
        claim = _locked_claim(claim)
        if claim.status != Claim.PENDING:
            raise ClaimError("Only a pending claim can be put under review.")
        claim.status = Claim.UNDER_REVIEW
        if remarks:
            claim.admin_remarks = remarks
        claim.save(update_fields=["status", "admin_remarks", "updated_at"])
        log_admin_action(
            admin_user, AdminActivityLog.CLAIM_UNDER_REVIEW,
            f"Started checking claim #{claim.pk} for {item_text(claim.item)}.", claim,
        )
        notify(
            claim.claimant, Notification.CLAIM_UNDER_REVIEW,
            "Your claim is being reviewed",
            f"An administrator is now checking your claim for {item_text(claim.item)}.",
            item=claim.item, claim=claim,
        )
    return claim


def approve_claim(claim, admin_user, remarks=""):
    with transaction.atomic():
        # Lock the item so two admins cannot approve two claims for it at once.
        item = Item.objects.select_for_update().select_related("category", "location").get(pk=claim.item_id)
        claim = _locked_claim(claim)

        if claim.status not in Claim.OPEN_STATUSES:
            raise ClaimError("This claim has already been decided.")
        if item.status != Item.LISTED:
            raise ClaimError("This item is not listed, so the claim cannot be approved.")

        now = timezone.now()
        claim.status = Claim.APPROVED
        claim.reviewed_by = admin_user
        claim.reviewed_at = now
        if remarks:
            claim.admin_remarks = remarks
        claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_remarks", "updated_at"])

        item.status = Item.CLOSED
        item.save(update_fields=["status", "updated_at"])

        ItemReturn.objects.create(
            claim=claim, item=item, claimant=claim.claimant, verified_by=admin_user,
            status=ItemReturn.PENDING,
        )

        # Only one claim can win. Reject the other open claims for this item.
        others = list(
            Claim.objects.select_for_update().filter(item=item, status__in=Claim.OPEN_STATUSES)
        )
        for other in others:
            other.status = Claim.REJECTED
            other.reviewed_by = admin_user
            other.reviewed_at = now
            other.admin_remarks = "Another claim for this item was approved."
            other.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_remarks", "updated_at"])

        log_admin_action(
            admin_user, AdminActivityLog.CLAIM_APPROVED,
            f"Approved claim #{claim.pk} by {claim.claimant.email} for {item_text(item)}; "
            f"item closed; {len(others)} other open claim(s) rejected.",
            claim,
        )
        notify(
            item.reporter, Notification.ITEM_STATUS,
            "The item you reported was matched with its owner",
            f"An administrator verified the owner of {item_text(item)}. The report is now closed.",
            item=item,
        )

        # E-mails go out only after the database changes are saved.
        transaction.on_commit(partial(send_decision_notification, claim.pk))
        for other in others:
            transaction.on_commit(partial(send_decision_notification, other.pk))
    return claim


def reject_claim(claim, admin_user, remarks=""):
    with transaction.atomic():
        claim = _locked_claim(claim)

        if claim.status not in Claim.OPEN_STATUSES:
            raise ClaimError("This claim has already been decided.")

        claim.status = Claim.REJECTED
        claim.reviewed_by = admin_user
        claim.reviewed_at = timezone.now()
        if remarks:
            claim.admin_remarks = remarks
        claim.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_remarks", "updated_at"])

        log_admin_action(
            admin_user, AdminActivityLog.CLAIM_REJECTED,
            f"Rejected claim #{claim.pk} by {claim.claimant.email} for {item_text(claim.item)}.",
            claim,
        )
        transaction.on_commit(partial(send_decision_notification, claim.pk))
    return claim


def complete_return(claim, admin_user, remarks=""):
    """The approved claimant has collected the item."""
    with transaction.atomic():
        claim = _locked_claim(claim)
        if claim.status != Claim.APPROVED:
            raise ClaimError("Only an approved claim can be marked as handed over.")
        record = ItemReturn.objects.select_for_update().get(claim=claim)

        record.status = ItemReturn.COMPLETED
        record.return_date = timezone.now()
        if remarks:
            record.remarks = remarks
        record.save(update_fields=["status", "return_date", "remarks", "updated_at"])

        claim.status = Claim.COMPLETED
        claim.save(update_fields=["status", "updated_at"])

        item = claim.item
        log_admin_action(
            admin_user, AdminActivityLog.RETURN_COMPLETED,
            f"Handed over {item_text(item)} to {claim.claimant.email} (claim #{claim.pk}).",
            record,
        )
        notify(
            item.reporter, Notification.ITEM_RETURNED,
            "The item you reported was returned",
            f"{item_text(item)} has been handed over to its owner. Thank you for your help.",
            item=item,
        )
        transaction.on_commit(partial(send_returned_notification, claim.pk))
    return claim


def notify_claim_submitted(claim):
    """Called right after a claim is saved."""
    item = claim.item
    notify(
        claim.claimant, Notification.CLAIM_SUBMITTED,
        "Your claim was received",
        f"Your claim for {item_text(item)} was sent. An administrator will check your proof.",
        item=item, claim=claim,
    )
    notify(
        item.reporter, Notification.CLAIM_SUBMITTED,
        "Someone claimed an item you reported",
        f"A claim was sent for {item_text(item)}. An administrator will check it.",
        item=item,
    )


def send_decision_notification(claim_id):
    """Notify and e-mail the claimant about the decision."""
    claim = Claim.objects.select_related("claimant", "item__category", "item__location").get(pk=claim_id)
    text = item_text(claim.item)
    remarks = f"\nNote from the administrator: {claim.admin_remarks}\n" if claim.admin_remarks else ""

    if claim.status == Claim.APPROVED:
        kind = Notification.CLAIM_APPROVED
        title = "Your claim has been approved"
        body = (
            f"Your claim for this item has been approved: {text}.\n"
            f"{remarks}"
            "An administrator will arrange the hand-over with you. The claim is completed "
            "when the item has been handed over."
        )
    else:
        kind = Notification.CLAIM_REJECTED
        title = "Your claim was not approved"
        body = f"Your claim for this item was not approved: {text}.\n{remarks}"

    message = f"Hello {claim.claimant.full_name},\n\n{body.strip()}\n\nUniversity Lost and Found"
    notify(claim.claimant, kind, title, message, item=claim.item, claim=claim, email=True)


def send_returned_notification(claim_id):
    claim = Claim.objects.select_related("claimant", "item__category", "item__location").get(pk=claim_id)
    message = (
        f"Hello {claim.claimant.full_name},\n\n"
        f"Our records show that {item_text(claim.item)} has been handed over to you. "
        "Your claim is now completed.\n\nUniversity Lost and Found"
    )
    notify(
        claim.claimant, Notification.ITEM_RETURNED, "Your item has been returned", message,
        item=claim.item, claim=claim, email=True,
    )
