"""
"Good News! Your Lost Item Has Been Found" (items/matching.py).

The tests follow the real workflow: users submit reports through the API and
an admin approves them with the Approve button (POST /api/items/<id>/approve/).
"""
import datetime
from io import StringIO
from unittest import mock

from django.contrib.admin.sites import AdminSite
from django.core import mail
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from claims.models import Notification
from testing_utils import make_user

from .admin import ItemAdmin
from .matching import EMAIL_SUBJECT, find_matches, notify_matches
from .models import Category, Item, Location

LOST_DAY = datetime.date(2026, 12, 18)
FOUND_DAY = datetime.date(2026, 12, 21)


class MatchEmailTests(TestCase):
    def setUp(self):
        self.admin = make_user("70000099", "Admin Office", is_staff=True)
        self.user_a = make_user("70000001", "Ali Raza")      # lost the wallet
        self.user_b = make_user("70000002", "Sara Khan")     # found it
        # The migrations add some starter categories and locations, so reuse them.
        self.accessories = Category.objects.get_or_create(name="Personal Accessories")[0]
        self.phones = Category.objects.get_or_create(name="Mobile Phones")[0]
        self.cafeteria = Location.objects.get_or_create(name="University Cafeteria")[0]
        self.library = Location.objects.get_or_create(name="Main Library")[0]

    # --- helpers --------------------------------------------------------------

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def report(self, user, item_type, title="Wallet", category=None, location=None,
               day=None, description="Black leather wallet."):
        """Submit a report through the website's API, like a user does."""
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client_for(user).post("/api/items/", {
                "item_type": item_type,
                "title": title,
                "category": (category or self.accessories).id,
                "location": (location or self.cafeteria).id,
                "date": str(day or (LOST_DAY if item_type == "lost" else FOUND_DAY)),
                "description": description,
            }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        return Item.objects.get(pk=response.data["id"])

    def admin_action(self, item, action):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client_for(self.admin).post(f"/api/items/{item.id}/{action}/")

    def approve(self, item):
        response = self.admin_action(item, "approve")
        self.assertEqual(response.status_code, 200, response.data)
        return response

    def match_notes(self, user):
        return Notification.objects.filter(user=user, notification_type=Notification.ITEM_MATCH)

    def approved_lost_wallet(self, user=None, **extra):
        lost = self.report(user or self.user_a, "lost", **extra)
        self.approve(lost)
        return lost

    # --- 1-8: the normal workflow -----------------------------------------------

    def test_full_workflow_owner_gets_the_email_after_the_found_report_is_approved(self):
        # 1. User A reports a lost wallet and the admin approves it.
        self.approved_lost_wallet()
        self.assertEqual(mail.outbox, [])
        # 2-4. User B reports finding it: nothing is sent while it is pending.
        found = self.report(self.user_b, "found")
        self.assertEqual(found.status, Item.PENDING)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(Notification.objects.filter(notification_type=Notification.ITEM_MATCH).exists())
        # 5-7. The admin approves it: User A gets the e-mail at once.
        self.approve(found)
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [self.user_a.email])
        self.assertEqual(email.subject, EMAIL_SUBJECT)
        for text in ("Dear Ali Raza,", "Item Name: Wallet", "Category: Personal Accessories",
                     "Date Reported Lost: 18 December 2026", "Date Found: 21 December 2026",
                     "Location Found: University Cafeteria", "University Administration Office",
                     "university identification card", "University of Lahore"):
            self.assertIn(text, email.body)
        # A formatted HTML version for desktop and phone.
        html, kind = email.alternatives[0]
        self.assertEqual(kind, "text/html")
        self.assertIn('name="viewport"', html)
        self.assertIn("max-width:560px", html)
        self.assertIn("University Cafeteria", html)
        note = self.match_notes(self.user_a).get()
        self.assertEqual(note.item, found)
        self.assertTrue(note.email_sent)
        # 8. User B (the finder) gets nothing about it.
        self.assertFalse(self.match_notes(self.user_b).exists())

    def test_the_email_shares_nothing_private_about_the_finder(self):
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        found.identifying_features = "Card of Bank XYZ inside"
        found.save()
        self.approve(found)
        email = mail.outbox[0]
        for secret in ("Bank XYZ", self.user_b.email, "Sara Khan"):
            self.assertNotIn(secret, email.body)
            self.assertNotIn(secret, email.alternatives[0][0])

    def test_a_phone_matches_a_phone_found_somewhere_else(self):
        self.approved_lost_wallet(title="Samsung phone", category=self.phones, description="Blue case")
        found = self.report(self.user_b, "found", title="Phone", category=self.phones,
                            location=self.library, description="Blue case, cracked screen")
        self.approve(found)
        self.assertEqual([m.to for m in mail.outbox], [[self.user_a.email]])

    def test_an_id_card_matches_an_id_card(self):
        self.approved_lost_wallet(title="University ID card", description="Card of Ali Raza")
        self.approve(self.report(self.user_b, "found", title="ID card", description="Student card"))
        self.assertEqual(len(mail.outbox), 1)

    # --- 9-12: no e-mail ----------------------------------------------------------

    def test_9_an_unrelated_found_item_sends_nothing(self):
        self.approved_lost_wallet()
        # Same category, but another item at another place.
        self.approve(self.report(self.user_b, "found", title="Sunglasses", location=self.library,
                                 description="Brown sunglasses in a case"))
        # Another category entirely.
        self.approve(self.report(self.user_b, "found", title="Wallet", category=self.phones))
        self.assertEqual(mail.outbox, [])
        self.assertFalse(Notification.objects.filter(notification_type=Notification.ITEM_MATCH).exists())

    def test_10_an_unapproved_found_report_sends_nothing(self):
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        # Opening and editing the report is not an approval.
        self.client_for(self.admin).get(f"/api/items/{found.id}/")
        self.client_for(self.user_b).patch(f"/api/items/{found.id}/", {"description": "Black wallet"},
                                           format="multipart")
        self.assertEqual(mail.outbox, [])

    def test_11_a_closed_found_report_sends_nothing(self):
        # Closing is how the admin rejects a report in this system.
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        self.assertEqual(self.admin_action(found, "close").status_code, 200)
        self.assertEqual(mail.outbox, [])
        # A closed report cannot be approved afterwards either.
        self.assertEqual(self.admin_action(found, "approve").status_code, 400)
        self.assertEqual(mail.outbox, [])

    def test_12_an_unapproved_lost_report_is_not_matched(self):
        self.report(self.user_a, "lost")  # still pending
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(mail.outbox, [])

    def test_approving_a_lost_report_never_sends_the_email(self):
        found = self.report(self.user_b, "found")
        self.approve(found)
        self.approved_lost_wallet()
        self.assertEqual(mail.outbox, [])

    def test_closed_lost_reports_and_disabled_accounts_are_skipped(self):
        lost = self.approved_lost_wallet()
        self.admin_action(lost, "close")
        user_c = make_user("70000003", "Disabled")
        self.approved_lost_wallet(user=user_c)
        user_c.is_active = False
        user_c.save()
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(mail.outbox, [])

    def test_found_before_the_loss_or_more_than_30_days_later_is_not_a_match(self):
        # Lost on 18 December, but this wallet was found on 15 December.
        self.approved_lost_wallet(day=LOST_DAY)
        # Lost on 1 November: more than 30 days before 15 December.
        user_c = make_user("70000003", "Old loss")
        self.approved_lost_wallet(user=user_c, day=datetime.date(2026, 11, 1))
        self.approve(self.report(self.user_b, "found", day=datetime.date(2026, 12, 15)))
        self.assertEqual(mail.outbox, [])

    def test_the_finder_is_never_told_even_about_their_own_lost_report(self):
        self.approved_lost_wallet(user=self.user_b)
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(mail.outbox, [])

    # --- several possible owners ---------------------------------------------------

    def test_only_the_clearly_best_match_is_told(self):
        self.approved_lost_wallet()  # same name, place and description
        user_c = make_user("70000003", "Usman Ali")
        self.approved_lost_wallet(user=user_c, title="Purse", description="Pink purse")  # same place only
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual([m.to for m in mail.outbox], [[self.user_a.email]])
        self.assertFalse(self.match_notes(user_c).exists())

    def test_equally_good_matches_go_to_the_admins_instead_of_anyone(self):
        self.approved_lost_wallet()
        user_c = make_user("70000003", "Usman Ali")
        self.approved_lost_wallet(user=user_c)
        found = self.report(self.user_b, "found")
        self.approve(found)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(self.match_notes(self.user_a).exists())
        self.assertFalse(self.match_notes(user_c).exists())
        note = self.match_notes(self.admin).get()
        self.assertEqual(note.item, found)
        self.assertIn("more than one lost report", note.title)

    def test_two_lost_reports_by_the_same_owner_give_one_email(self):
        self.approved_lost_wallet()
        self.approved_lost_wallet(title="Wallet again")
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(len(mail.outbox), 1)

    # --- 13 and 18: no duplicates ---------------------------------------------------

    def test_13_18_approving_again_or_twice_does_not_send_a_second_email(self):
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        self.approve(found)
        # The approve request is sent again.
        self.assertEqual(self.admin_action(found, "approve").status_code, 400)
        # Unlisted and approved again.
        self.assertEqual(self.admin_action(found, "unlist").status_code, 200)
        self.approve(found)
        # The matching runs again by mistake.
        notify_matches(found.id)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(self.match_notes(self.user_a).count(), 1)

    def test_saving_an_approved_report_in_the_admin_panel_does_not_resend(self):
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        self.approve(found)
        item_admin = ItemAdmin(Item, AdminSite())
        request = RequestFactory().post("/")
        request.user = self.admin
        form = mock.Mock(changed_data=["description"])
        with self.captureOnCommitCallbacks(execute=True):
            item_admin.save_model(request, found, form, change=True)
        self.assertEqual(len(mail.outbox), 1)

    def test_setting_the_status_to_listed_in_the_admin_panel_counts_as_approval(self):
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        found.status = Item.LISTED
        item_admin = ItemAdmin(Item, AdminSite())
        request = RequestFactory().post("/")
        request.user = self.admin
        with self.captureOnCommitCallbacks(execute=True):
            item_admin.save_model(request, found, mock.Mock(changed_data=["status"]), change=True)
        self.assertEqual([m.to for m in mail.outbox], [[self.user_a.email]])

    # --- 14 and 15: both kinds of account ----------------------------------------------

    def test_14_email_password_account(self):
        self.assertTrue(self.user_a.has_usable_password())
        self.approved_lost_wallet()
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(mail.outbox[0].to, [self.user_a.email])

    def test_15_google_account(self):
        # Accounts made by "Continue with Google" have no password; the e-mail
        # is the one Google confirmed, stored in the same column.
        google_user = make_user("70000004", "Google Student")
        google_user.set_unusable_password()
        google_user.save()
        self.approved_lost_wallet(user=google_user)
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(mail.outbox[0].to, ["70000004@student.uol.edu.pk"])

    def test_the_address_is_read_from_the_account_at_sending_time(self):
        lost = self.approved_lost_wallet()
        self.user_a.email = "ali.new@student.uol.edu.pk"
        self.user_a.save()
        self.approve(self.report(self.user_b, "found"))
        self.assertEqual(mail.outbox[0].to, ["ali.new@student.uol.edu.pk"])
        self.assertEqual(lost.reporter_id, self.user_a.id)

    # --- 16 and 17: bad address and mail server problems --------------------------------

    def test_16_an_invalid_address_is_handled_safely(self):
        self.approved_lost_wallet()
        self.user_a.email = "not-an-address"
        self.user_a.save()
        found = self.report(self.user_b, "found")
        self.approve(found)  # the approval still works
        self.assertEqual(mail.outbox, [])
        note = self.match_notes(self.user_a).get()
        self.assertFalse(note.email_sent)
        found.refresh_from_db()
        self.assertEqual(found.status, Item.LISTED)

    def test_17_a_mail_server_failure_is_recorded_and_can_be_retried_once(self):
        self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        with mock.patch("items.matching.EmailMultiAlternatives.send", side_effect=OSError("SMTP down")):
            self.approve(found)
        note = self.match_notes(self.user_a).get()
        self.assertFalse(note.email_sent)
        self.assertEqual(mail.outbox, [])
        found.refresh_from_db()
        self.assertEqual(found.status, Item.LISTED)

        out = StringIO()
        call_command("retry_match_emails", stdout=out)
        self.assertIn("1 match e-mail(s) sent", out.getvalue())
        self.assertEqual(len(mail.outbox), 1)
        note.refresh_from_db()
        self.assertTrue(note.email_sent)

        # Running it again sends nothing more.
        call_command("retry_match_emails", stdout=StringIO())
        self.assertEqual(len(mail.outbox), 1)

    def test_the_retry_skips_the_admins_check_notifications(self):
        self.approved_lost_wallet()
        self.approved_lost_wallet(user=make_user("70000003", "Usman Ali"))
        self.approve(self.report(self.user_b, "found"))
        out = StringIO()
        call_command("retry_match_emails", stdout=out)
        self.assertIn("0 match e-mail(s) sent", out.getvalue())
        self.assertEqual(mail.outbox, [])

    def test_the_approval_still_works_if_matching_crashes(self):
        found = self.report(self.user_b, "found")
        with mock.patch("items.matching.find_matches", side_effect=RuntimeError("boom")):
            self.approve(found)
        found.refresh_from_db()
        self.assertEqual(found.status, Item.LISTED)

    def test_find_matches_scores_name_place_and_description(self):
        lost = self.approved_lost_wallet()
        found = self.report(self.user_b, "found")
        found.status = Item.LISTED
        (score, match), = find_matches(found)
        self.assertEqual(match, lost)
        # name +3, place +2, description words "black", "leather", "wallet" +3
        self.assertEqual(score, 8)
