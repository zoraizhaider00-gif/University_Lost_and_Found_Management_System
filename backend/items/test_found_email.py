"""
"Mark as Found" and "Retry Email" (items/found_email.py), tested through the
same API the staff Approve Reports page uses.
"""
import datetime
from unittest import mock

from django.contrib.admin.sites import AdminSite
from django.core import mail
from django.test import RequestFactory, TestCase
from rest_framework.test import APIClient

from audit.models import AdminActivityLog
from claims.models import Notification
from testing_utils import make_user

from .admin import ItemAdmin
from .found_email import EMAIL_SUBJECT, retry_found_email, send_found_email
from .models import Category, FoundEmail, Item, Location

SMTP_DOWN = mock.patch("items.found_email.EmailMultiAlternatives.send", side_effect=OSError("SMTP down"))


class MarkAsFoundTests(TestCase):
    def setUp(self):
        self.admin = make_user("70000099", "Admin Office", is_staff=True)
        self.user_a = make_user("70000001", "Ali Raza")
        self.category = Category.objects.get_or_create(name="Personal Accessories")[0]
        self.location = Location.objects.get_or_create(name="University Cafeteria")[0]

    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def lost_report(self, user=None, status=Item.LISTED, item_type=Item.LOST):
        return Item.objects.create(
            reporter=user or self.user_a, item_type=item_type, title="Wallet", category=self.category,
            location=self.location, date=datetime.date(2026, 12, 18), description="Black leather wallet.",
            identifying_features="Bank card of HBL inside", status=status,
        )

    def post(self, item, action, user=None):
        with self.captureOnCommitCallbacks(execute=True):
            return self.client_for(user or self.admin).post(f"/api/items/{item.id}/{action}/")

    # --- 1-8: the normal workflow -----------------------------------------------------

    def test_1_8_approve_then_mark_as_found_emails_the_reporter(self):
        report = self.lost_report(status=Item.PENDING)
        # 1. The admin approves the lost report with the existing button.
        self.assertEqual(self.post(report, "approve").status_code, 200)
        # 2. The staff list now offers it as an approved lost report.
        listed = self.client_for(self.admin).get("/api/items/moderation/", {"status": "listed"}).data["results"]
        self.assertEqual([(r["id"], r["item_type"], r["found_email"]) for r in listed], [(report.id, "lost", None)])
        mail.outbox.clear()
        # 3-5. One click on Mark as Found.
        response = self.post(report, "mark_found")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(
            response.data["message"],
            "Item successfully marked as Found. Email notification has been sent to the original reporter.",
        )
        self.assertEqual(response.data["item"]["status"], "found")
        self.assertEqual(response.data["item"]["found_email"]["status"], "sent")
        self.assertEqual(response.data["item"]["found_email"]["attempts"], 1)
        report.refresh_from_db()
        self.assertEqual(report.status, Item.MARKED_FOUND)
        # 6-8. One e-mail, to the reporter only, with the right details.
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [self.user_a.email])
        self.assertNotIn(self.admin.email, email.to + email.cc + email.bcc)
        self.assertEqual(email.subject, EMAIL_SUBJECT)
        for text in ("Dear Ali Raza,", "the item you reported as lost has now been found",
                     "Item Name: Wallet", "Category: Personal Accessories",
                     "Description: Black leather wallet.", "Date Reported Lost: 18 December 2026",
                     "University Administration Office", "university identification card",
                     "University of Lahore"):
            self.assertIn(text, email.body)
        # No found date or found place is made up, and private details stay private.
        for text in ("Date Found", "Location Found", "University Cafeteria", "HBL"):
            self.assertNotIn(text, email.body)
        html, kind = email.alternatives[0]
        self.assertEqual(kind, "text/html")
        self.assertIn('name="viewport"', html)
        self.assertIn("Black leather wallet.", html)
        # Logged, and the reporter also sees it on the website.
        self.assertTrue(AdminActivityLog.objects.filter(action=AdminActivityLog.REPORT_FOUND, target_id=report.id).exists())
        self.assertTrue(Notification.objects.filter(user=self.user_a, item=report, title="Your lost item has been found").exists())

    def test_found_reports_are_in_their_own_staff_tab_and_out_of_the_search(self):
        report = self.lost_report()
        self.post(report, "mark_found")
        found = self.client_for(self.admin).get("/api/items/moderation/", {"status": "found"}).data["results"]
        self.assertEqual([r["id"] for r in found], [report.id])
        self.assertEqual(self.client_for(self.user_a).get("/api/items/").data["count"], 0)
        # The reporter sees the new status but not the e-mail details.
        mine = self.client_for(self.user_a).get("/api/items/mine/").data["results"][0]
        self.assertEqual(mine["status"], "found")
        self.assertNotIn("found_email", mine)

    # --- 9-10: both kinds of account -------------------------------------------------------

    def test_9_email_password_account(self):
        self.assertTrue(self.user_a.has_usable_password())
        self.post(self.lost_report(), "mark_found")
        self.assertEqual(mail.outbox[0].to, ["70000001@student.uol.edu.pk"])

    def test_10_google_account(self):
        google_user = make_user("70000004", "Google Student")
        google_user.set_unusable_password()  # how "Continue with Google" accounts are made
        google_user.save()
        self.post(self.lost_report(user=google_user), "mark_found")
        self.assertEqual(mail.outbox[0].to, ["70000004@student.uol.edu.pk"])

    def test_the_address_comes_from_the_account_not_the_request(self):
        report = self.lost_report()
        self.user_a.email = "ali.new@student.uol.edu.pk"
        self.user_a.save()
        with self.captureOnCommitCallbacks(execute=True):
            self.client_for(self.admin).post(
                f"/api/items/{report.id}/mark_found/", {"email": "attacker@example.com"}, format="json"
            )
        self.assertEqual(mail.outbox[0].to, ["ali.new@student.uol.edu.pk"])

    # --- 11-15: refused operations -------------------------------------------------------------

    def test_11_pending_report_cannot_be_marked(self):
        report = self.lost_report(status=Item.PENDING)
        response = self.post(report, "mark_found")
        self.assertEqual(response.status_code, 400)
        report.refresh_from_db()
        self.assertEqual(report.status, Item.PENDING)
        self.assertEqual(mail.outbox, [])
        self.assertFalse(FoundEmail.objects.exists())

    def test_12_rejected_closed_report_cannot_be_marked(self):
        # Rejecting a report closes it in this system.
        report = self.lost_report(status=Item.PENDING)
        self.post(report, "close")
        self.assertEqual(self.post(report, "mark_found").status_code, 400)
        report.refresh_from_db()
        self.assertEqual(report.status, Item.CLOSED)
        self.assertFalse(FoundEmail.objects.exists())

    def test_a_found_item_report_cannot_be_marked(self):
        report = self.lost_report(item_type=Item.FOUND)
        self.assertEqual(self.post(report, "mark_found").status_code, 400)

    def test_13_15_marking_twice_sends_one_email_and_keeps_one_record(self):
        report = self.lost_report()
        self.assertEqual(self.post(report, "mark_found").status_code, 200)
        second = self.post(report, "mark_found")
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.data["detail"], "This report is already marked as found.")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(FoundEmail.objects.filter(item=report).count(), 1)
        self.assertEqual(Notification.objects.filter(user=self.user_a, title="Your lost item has been found").count(), 1)

    def test_14_normal_users_cannot_use_the_admin_endpoints(self):
        report = self.lost_report()
        for action in ("mark_found", "retry_email"):
            self.assertEqual(self.post(report, action, user=self.user_a).status_code, 403)
        self.assertEqual(APIClient().post(f"/api/items/{report.id}/mark_found/").status_code, 401)
        report.refresh_from_db()
        self.assertEqual(report.status, Item.LISTED)
        self.assertEqual(mail.outbox, [])

    def test_an_unknown_report_id_gives_404(self):
        response = self.client_for(self.admin).post("/api/items/999999/mark_found/")
        self.assertEqual(response.status_code, 404)

    # --- 16-24: e-mail failure and retry ---------------------------------------------------

    def test_16_24_failure_then_retry(self):
        report = self.lost_report()
        # 16. The mail server is down.
        with SMTP_DOWN:
            response = self.post(report, "mark_found")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["message"],
            "Item marked as Found, but the email notification could not be sent. You can retry sending the email.",
        )
        # 17-18. The report stays found; the e-mail is failed.
        report.refresh_from_db()
        self.assertEqual(report.status, Item.MARKED_FOUND)
        record = FoundEmail.objects.get(item=report)
        self.assertEqual(record.status, FoundEmail.FAILED)
        self.assertEqual(record.last_error, "OSError: SMTP down")
        self.assertIsNone(record.sent_at)
        # 19. The staff list shows the failure (the page offers Retry Email for it).
        self.assertEqual(response.data["item"]["found_email"]["status"], "failed")
        self.assertEqual(mail.outbox, [])

        # A retry that fails again keeps it failed.
        with SMTP_DOWN:
            response = self.post(report, "retry_email")
        self.assertEqual(response.data["message"], "Email notification could not be sent. Please try again later.")
        record.refresh_from_db()
        self.assertEqual((record.status, record.attempts), (FoundEmail.FAILED, 2))

        # 20-22. The server is back: the retry sends it and the report is unchanged.
        response = self.post(report, "retry_email")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["message"], "Email notification successfully sent to the original reporter.")
        record.refresh_from_db()
        self.assertEqual((record.status, record.attempts, record.last_error), (FoundEmail.SENT, 3, ""))
        self.assertIsNotNone(record.sent_at)
        report.refresh_from_db()
        self.assertEqual(report.status, Item.MARKED_FOUND)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user_a.email])
        self.assertEqual(Item.objects.count(), 1)
        self.assertEqual(FoundEmail.objects.count(), 1)

        # 23-24. More retries are refused and send nothing.
        for _ in range(2):
            again = self.post(report, "retry_email")
            self.assertEqual(again.status_code, 400)
            self.assertEqual(again.data["detail"], "The e-mail was already sent, so it is not sent again.")
        self.assertEqual(len(mail.outbox), 1)
        record.refresh_from_db()
        self.assertEqual(record.attempts, 3)

    def test_retry_is_refused_for_reports_that_are_not_found(self):
        report = self.lost_report()
        self.assertEqual(self.post(report, "retry_email").status_code, 400)
        self.assertFalse(FoundEmail.objects.exists())

    def test_a_second_click_that_arrives_late_does_not_resend(self):
        # Two retry clicks at once: the second waits for the row lock and then
        # finds the e-mail already sent.
        report = self.lost_report()
        with SMTP_DOWN:
            self.post(report, "mark_found")
        record = FoundEmail.objects.get(item=report)
        self.assertEqual(send_found_email(record.pk)[1], True)
        self.assertEqual(send_found_email(record.pk)[1], False)
        self.assertEqual(len(mail.outbox), 1)
        with self.assertRaisesMessage(Exception, "already sent"):
            retry_found_email(self.admin, report.id)

    def test_an_invalid_address_is_recorded_as_failed(self):
        report = self.lost_report()
        self.user_a.email = "not-an-address"
        self.user_a.save()
        response = self.post(report, "mark_found")
        self.assertEqual(response.status_code, 200)
        record = FoundEmail.objects.get(item=report)
        self.assertEqual(record.status, FoundEmail.FAILED)
        self.assertEqual(record.last_error, "The reporter's account has no valid e-mail address.")
        report.refresh_from_db()
        self.assertEqual(report.status, Item.MARKED_FOUND)
        self.assertEqual(mail.outbox, [])

    def test_a_closed_report_is_not_emailed_by_a_late_retry(self):
        report = self.lost_report()
        with SMTP_DOWN:
            self.post(report, "mark_found")
        self.assertEqual(self.post(report, "close").status_code, 200)  # collected and closed
        self.assertEqual(self.post(report, "retry_email").status_code, 400)
        self.assertEqual(mail.outbox, [])

    # --- reporter side and admin panel ------------------------------------------------------

    def test_the_reporter_cannot_change_or_delete_a_found_report(self):
        report = self.lost_report()
        self.post(report, "mark_found")
        client = self.client_for(self.user_a)
        self.assertEqual(client.patch(f"/api/items/{report.id}/", {"description": "x"}, format="multipart").status_code, 400)
        self.assertEqual(client.delete(f"/api/items/{report.id}/").status_code, 400)

    def test_admin_panel_action_and_status_field(self):
        item_admin = ItemAdmin(Item, AdminSite())
        request = RequestFactory().post("/")
        request.user = self.admin
        item_admin.message_user = mock.Mock()
        first, pending = self.lost_report(), self.lost_report(status=Item.PENDING)
        item_admin.mark_reports_found(request, Item.objects.filter(pk__in=[first.pk, pending.pk]))
        self.assertEqual(Item.objects.get(pk=first.pk).status, Item.MARKED_FOUND)
        self.assertEqual(Item.objects.get(pk=pending.pk).status, Item.PENDING)
        self.assertEqual(len(mail.outbox), 1)

        # Choosing "Found" in the edit form sends the e-mail once the change is saved.
        second = self.lost_report()
        second.status = Item.MARKED_FOUND
        with self.captureOnCommitCallbacks(execute=True):
            item_admin.save_model(request, second, mock.Mock(changed_data=["status"]), change=True)
        self.assertEqual(FoundEmail.objects.get(item=second).status, FoundEmail.SENT)
        self.assertEqual(len(mail.outbox), 2)
