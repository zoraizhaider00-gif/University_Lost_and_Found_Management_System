import os
import shutil
import tempfile
from unittest import mock

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from rest_framework.test import APIClient

from items.models import Item
from testing_utils import PASSWORD, make_big_image, make_image, make_item, make_user

from .models import Claim, Notification

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="lostfound_test_media_")

# Set here, so the tests do not depend on the values in your .env file.
LIMITS = dict(MAX_PHOTO_SIZE_MB=5, MAX_PHOTOS_PER_ITEM=5, PAGE_SIZE=10, MEDIA_ROOT=TEST_MEDIA_ROOT)


def tearDownModule():
    shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)


@override_settings(**LIMITS)
class ClaimTestCase(TestCase):
    """Shared set-up: a finder, two claimants, one staff user and one listed found item."""

    def setUp(self):
        self.finder = make_user("70000001", "Finder One")
        self.alice = make_user("70000002", "Alice Owner")
        self.bob = make_user("70000003", "Bob Other")
        self.staff = make_user("70000009", "Admin Staff", is_staff=True)
        self.item = make_item(self.finder)  # found + listed

    def api(self, user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    def make_claim(self, claimant, item=None, status=Claim.PENDING):
        return Claim.objects.create(
            item=item or self.item,
            claimant=claimant,
            proof="It has my name written inside",
            proof_photo=make_image(),
            status=status,
        )


class SubmitClaimTests(ClaimTestCase):
    URL = "/api/claims/"

    def data(self, **changes):
        data = {"item": self.item.id, "proof": "My name is inside the wallet", "proof_photo": make_image()}
        data.update(changes)
        return data

    def post(self, user=None, **changes):
        return self.api(user or self.alice).post(self.URL, self.data(**changes), format="multipart")

    def test_submit_a_claim(self):
        response = self.post()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["claimant"]["email"], self.alice.email)
        self.assertEqual(response.data["item_details"]["id"], self.item.id)
        self.assertTrue(response.data["proof_photo"].startswith("http://testserver/media/claims/"))
        claim = Claim.objects.get(pk=response.data["id"])
        self.assertEqual((claim.claimant, claim.status, claim.reviewed_by), (self.alice, "pending", None))
        self.assertEqual(len(mail.outbox), 0)  # no e-mail when a claim is only submitted

    def test_two_different_users_can_claim_the_same_item(self):
        self.assertEqual(self.post(self.alice).status_code, 201)
        self.assertEqual(self.post(self.bob).status_code, 201)
        self.assertEqual(self.item.claims.count(), 2)

    def test_only_listed_found_items_can_be_claimed(self):
        cases = {
            "pending": make_item(self.finder, status=Item.PENDING),
            "closed": make_item(self.finder, status=Item.CLOSED),
            "lost": make_item(self.finder, item_type=Item.LOST),
        }
        for name, item in cases.items():
            response = self.post(item=item.id)
            self.assertEqual(response.status_code, 400, name)
            self.assertIn("item", response.data, name)
        self.assertEqual(Claim.objects.count(), 0)

    def test_unknown_item_is_rejected(self):
        response = self.post(item=9999)
        self.assertEqual(response.status_code, 400)
        self.assertIn("item", response.data)

    def test_a_user_can_claim_an_item_only_once(self):
        self.assertEqual(self.post().status_code, 201)
        response = self.post()
        self.assertEqual(response.status_code, 400)
        self.assertIn("item", response.data)
        self.assertEqual(Claim.objects.count(), 1)

    def test_the_database_also_blocks_a_second_claim(self):
        self.make_claim(self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_claim(self.alice)

    def test_proof_text_and_proof_photo_are_both_required(self):
        data = self.data()
        del data["proof"]
        response = self.api(self.alice).post(self.URL, data, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertIn("proof", response.data)

        data = self.data()
        del data["proof_photo"]
        response = self.api(self.alice).post(self.URL, data, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertIn("proof_photo", response.data)

    def test_proof_photo_must_be_an_image(self):
        fake = SimpleUploadedFile("proof.txt", b"just text", content_type="text/plain")
        response = self.post(proof_photo=fake)
        self.assertEqual(response.status_code, 400)
        self.assertIn("proof_photo", response.data)

    @override_settings(MAX_PHOTO_SIZE_MB=0.01)  # about 10 KB
    def test_proof_photo_over_the_size_limit_is_refused(self):
        response = self.post(proof_photo=make_big_image())
        self.assertEqual(response.status_code, 400)
        self.assertIn("maximum size is 0.01 MB", str(response.data["proof_photo"]))
        self.assertEqual(Claim.objects.count(), 0)
        self.assertEqual(self.post().status_code, 201)  # a small picture is fine

    def test_user_cannot_choose_the_status_or_the_claimant(self):
        response = self.post(status="approved", claimant=self.bob.id)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["claimant"]["id"], self.alice.id)

    def test_login_is_required(self):
        response = APIClient().post(self.URL, self.data(), format="multipart")
        self.assertEqual(response.status_code, 401)


class ViewClaimsTests(ClaimTestCase):
    def setUp(self):
        super().setUp()
        self.alices_claim = self.make_claim(self.alice)
        self.bobs_claim = self.make_claim(self.bob)

    def test_my_claims_shows_only_my_own(self):
        response = self.api(self.alice).get("/api/claims/mine/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual([c["id"] for c in response.data["results"]], [self.alices_claim.id])

    def test_all_claims_are_for_staff_only(self):
        self.assertEqual(self.api().get("/api/claims/").status_code, 401)
        self.assertEqual(self.api(self.alice).get("/api/claims/").status_code, 403)
        response = self.api(self.staff).get("/api/claims/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(
            {c["id"] for c in response.data["results"]}, {self.alices_claim.id, self.bobs_claim.id}
        )

    @override_settings(PAGE_SIZE=1)
    def test_the_claim_lists_come_in_pages(self):
        everything = self.api(self.staff).get("/api/claims/").data
        self.assertEqual(everything["count"], 2)
        self.assertEqual(len(everything["results"]), 1)
        self.assertIn("page=2", everything["next"])
        second = self.api(self.staff).get("/api/claims/", {"page": 2}).data
        self.assertEqual(len(second["results"]), 1)
        self.assertNotEqual(second["results"][0]["id"], everything["results"][0]["id"])
        self.assertEqual(set(self.api(self.alice).get("/api/claims/mine/").data),
                         {"count", "next", "previous", "results"})

    def test_one_claim_can_be_opened_by_its_owner_or_staff_only(self):
        url = f"/api/claims/{self.alices_claim.id}/"
        self.assertEqual(self.api(self.alice).get(url).status_code, 200)
        self.assertEqual(self.api(self.staff).get(url).status_code, 200)
        self.assertEqual(self.api(self.bob).get(url).status_code, 404)
        self.assertEqual(self.api().get(url).status_code, 401)


class ApproveAndRejectTests(ClaimTestCase):
    def setUp(self):
        super().setUp()
        self.alices_claim = self.make_claim(self.alice)
        self.bobs_claim = self.make_claim(self.bob)

    def decide(self, claim, action, user=None):
        """Call approve/reject and run the e-mail step that follows the database commit."""
        with self.captureOnCommitCallbacks(execute=True):
            return self.api(user or self.staff).post(f"/api/claims/{claim.id}/{action}/")

    def test_only_staff_can_approve_or_reject(self):
        for action in ("approve", "reject"):
            url = f"/api/claims/{self.alices_claim.id}/{action}/"
            self.assertEqual(self.api().post(url).status_code, 401)
            self.assertEqual(self.api(self.alice).post(url).status_code, 403)
        self.alices_claim.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.PENDING)

    def test_approve_returns_the_item_and_rejects_the_other_claims(self):
        response = self.decide(self.alices_claim, "approve")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "approved")
        self.assertIsNotNone(response.data["reviewed_at"])

        self.alices_claim.refresh_from_db()
        self.bobs_claim.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.APPROVED)
        self.assertEqual(self.alices_claim.reviewed_by, self.staff)
        self.assertEqual(self.item.status, Item.CLOSED)
        self.assertEqual(self.bobs_claim.status, Claim.REJECTED)
        self.assertEqual(self.bobs_claim.reviewed_by, self.staff)
        self.assertIsNotNone(self.bobs_claim.reviewed_at)

    def test_approve_sends_one_e_mail_to_each_claimant_and_logs_them(self):
        self.decide(self.alices_claim, "approve")
        sent = {message.to[0]: message for message in mail.outbox}
        self.assertEqual(set(sent), {self.alice.email, self.bob.email})
        self.assertEqual(sent[self.alice.email].subject, "Your claim has been approved")
        self.assertIn("Alice Owner", sent[self.alice.email].body)
        self.assertIn("Wallet", sent[self.alice.email].body)
        self.assertEqual(sent[self.bob.email].subject, "Your claim was not approved")

        # Two e-mailed notifications (the claimants) and one in-app note for the finder.
        self.assertEqual(Notification.objects.filter(email_sent=True).count(), 2)
        logged = Notification.objects.get(user=self.alice)
        self.assertEqual(logged.title, "Your claim has been approved")
        self.assertEqual(logged.notification_type, Notification.CLAIM_APPROVED)
        self.assertEqual(logged.message, sent[self.alice.email].body)
        self.assertEqual(Notification.objects.get(user=self.finder).notification_type, Notification.ITEM_STATUS)

    def test_a_closed_item_is_no_longer_searchable(self):
        self.assertEqual(self.api(self.bob).get("/api/items/", {"item_type": "found"}).data["count"], 1)
        self.decide(self.alices_claim, "approve")
        self.assertEqual(self.api(self.bob).get("/api/items/", {"item_type": "found"}).data["count"], 0)

    def test_a_claim_can_be_decided_only_once(self):
        self.assertEqual(self.decide(self.alices_claim, "approve").status_code, 200)
        mail.outbox.clear()
        for action in ("approve", "reject"):
            response = self.decide(self.alices_claim, action)
            self.assertEqual(response.status_code, 400, action)
            self.assertIn("detail", response.data)
        self.assertEqual(len(mail.outbox), 0)

    def test_a_claim_on_an_item_that_is_not_listed_cannot_be_approved(self):
        Item.objects.filter(pk=self.item.pk).update(status=Item.CLOSED)
        response = self.decide(self.alices_claim, "approve")
        self.assertEqual(response.status_code, 400)
        self.alices_claim.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.PENDING)

    def test_reject_keeps_the_item_listed_and_e_mails_only_that_claimant(self):
        response = self.decide(self.alices_claim, "reject")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "rejected")

        self.alices_claim.refresh_from_db()
        self.bobs_claim.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.REJECTED)
        self.assertEqual(self.alices_claim.reviewed_by, self.staff)
        self.assertEqual(self.item.status, Item.LISTED)
        self.assertEqual(self.bobs_claim.status, Claim.PENDING)  # untouched
        self.assertEqual([m.to[0] for m in mail.outbox], [self.alice.email])
        self.assertEqual(mail.outbox[0].subject, "Your claim was not approved")
        self.assertEqual(Notification.objects.count(), 1)

    def test_after_a_rejection_the_other_claim_can_still_be_approved(self):
        self.decide(self.alices_claim, "reject")
        self.assertEqual(self.decide(self.bobs_claim, "approve").status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual(self.item.status, Item.CLOSED)

    def test_an_e_mail_problem_does_not_undo_the_decision(self):
        with mock.patch("claims.notifications.send_mail", side_effect=Exception("SMTP is down")):
            with self.assertLogs("claims.notifications", level="ERROR"):
                response = self.decide(self.alices_claim, "approve")
        self.assertEqual(response.status_code, 200, response.data)
        self.alices_claim.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.APPROVED)
        self.assertEqual(self.item.status, Item.CLOSED)
        # The notifications are still shown in the website, marked as not e-mailed.
        self.assertEqual(Notification.objects.filter(email_sent=True).count(), 0)
        self.assertTrue(Notification.objects.filter(user=self.alice, email_sent=False).exists())

    def test_unknown_claim_returns_404(self):
        self.assertEqual(self.api(self.staff).post("/api/claims/9999/approve/").status_code, 404)


class FileCleanupTests(ClaimTestCase):
    def test_deleting_a_claim_removes_its_proof_photo_file(self):
        claim = self.make_claim(self.alice)
        path = claim.proof_photo.path
        self.assertTrue(os.path.exists(path))
        with self.captureOnCommitCallbacks(execute=True):
            claim.delete()
        self.assertFalse(os.path.exists(path))

    def test_a_user_with_reports_or_claims_cannot_be_deleted_and_nothing_is_lost(self):
        # The history is protected: disable the account (is_active = False) instead.
        from django.db.models import ProtectedError

        from items.models import ItemPhoto

        report = make_item(self.alice, status=Item.PENDING)
        photo = ItemPhoto.objects.create(item=report, image=make_image("report.jpg"))
        claim = self.make_claim(self.alice)
        paths = [photo.image.path, claim.proof_photo.path]
        with self.assertRaises(ProtectedError), transaction.atomic():
            self.alice.delete()
        self.assertTrue(all(os.path.exists(path) for path in paths))
        self.assertTrue(Claim.objects.filter(pk=claim.pk).exists())
        self.assertTrue(Item.objects.filter(pk=report.pk).exists())

    def test_a_user_without_reports_or_claims_can_be_deleted(self):
        newcomer = make_user("70000099")
        newcomer.delete()
        self.assertFalse(type(newcomer).objects.filter(pk=newcomer.pk).exists())


class AdminPanelTests(ClaimTestCase):
    def setUp(self):
        super().setUp()
        self.superuser = make_user("70000010", "Super Admin", is_staff=True, is_superuser=True)
        self.alices_claim = self.make_claim(self.alice)
        self.bobs_claim = self.make_claim(self.bob)
        self.web = Client()
        self.web.force_login(self.superuser)

    def run_action(self, url, action, *objects):
        with self.captureOnCommitCallbacks(execute=True):
            return self.web.post(
                url, {"action": action, "_selected_action": [o.pk for o in objects]}, follow=True
            )

    def test_every_admin_page_opens(self):
        for model in ("accounts/user", "items/category", "items/location", "items/item",
                      "claims/claim", "claims/notification"):
            self.assertEqual(self.web.get(f"/admin/{model}/").status_code, 200, model)
        for model in ("accounts/user", "items/category", "items/location", "items/item"):
            self.assertEqual(self.web.get(f"/admin/{model}/add/").status_code, 200, model)
        self.assertEqual(self.web.get(f"/admin/claims/claim/{self.alices_claim.pk}/change/").status_code, 200)
        self.assertEqual(self.web.get(f"/admin/items/item/{self.item.pk}/change/").status_code, 200)
        self.assertEqual(self.web.get(f"/admin/accounts/user/{self.alice.pk}/change/").status_code, 200)

    def test_admin_can_create_a_user_who_can_log_in_at_once(self):
        response = self.web.post(
            "/admin/accounts/user/add/",
            {"email": "staff@example.com", "full_name": "New Staff",
             "password1": PASSWORD, "password2": PASSWORD},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(len(mail.outbox), 0)  # no e-mail is sent
        login = APIClient().post(
            "/api/auth/login/", {"email": "staff@example.com", "password": PASSWORD}, format="json"
        )
        self.assertEqual(login.status_code, 200, login.data)

    def test_the_user_page_has_no_email_verification_box(self):
        user = make_user("70000020")
        response = self.web.get(f"/admin/accounts/user/{user.pk}/change/")
        self.assertNotIn("email_verified", response.context["adminform"].form.fields)
        self.assertEqual(self.web.get("/admin/accounts/user/?is_active__exact=1").status_code, 200)

    def test_approve_reports_action(self):
        pending_one = make_item(self.finder, status=Item.PENDING)
        pending_two = make_item(self.finder, status=Item.PENDING, item_type=Item.LOST)
        self.run_action("/admin/items/item/", "approve_reports", pending_one, pending_two)
        pending_one.refresh_from_db()
        pending_two.refresh_from_db()
        self.assertEqual((pending_one.status, pending_two.status), (Item.LISTED, Item.LISTED))

    def test_admin_can_close_a_lost_report_by_hand(self):
        lost = make_item(self.finder, item_type=Item.LOST)
        response = self.web.post(
            f"/admin/items/item/{lost.pk}/change/",
            {
                "item_type": lost.item_type, "category": lost.category_id, "location": lost.location_id,
                "date": lost.date.isoformat(), "description": lost.description, "status": Item.CLOSED,
                "reporter": lost.reporter_id, "photos-TOTAL_FORMS": 0, "photos-INITIAL_FORMS": 0,
                "photos-MIN_NUM_FORMS": 0, "photos-MAX_NUM_FORMS": 1000,
            },
        )
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["adminform"].form.errors)
        lost.refresh_from_db()
        self.assertEqual(lost.status, Item.CLOSED)

    def test_approve_claims_action(self):
        self.run_action("/admin/claims/claim/", "approve_claims", self.alices_claim)
        self.alices_claim.refresh_from_db()
        self.bobs_claim.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.APPROVED)
        self.assertEqual(self.alices_claim.reviewed_by, self.superuser)
        self.assertEqual(self.bobs_claim.status, Claim.REJECTED)
        self.assertEqual(self.item.status, Item.CLOSED)
        self.assertEqual(len(mail.outbox), 2)

    def test_approving_two_claims_of_the_same_item_at_once_approves_only_one(self):
        response = self.run_action("/admin/claims/claim/", "approve_claims", self.alices_claim, self.bobs_claim)
        self.assertContains(response, "already been decided")
        statuses = sorted(Claim.objects.values_list("status", flat=True))
        self.assertEqual(statuses, [Claim.APPROVED, Claim.REJECTED])

    def test_reject_claims_action(self):
        self.run_action("/admin/claims/claim/", "reject_claims", self.alices_claim)
        self.alices_claim.refresh_from_db()
        self.item.refresh_from_db()
        self.assertEqual(self.alices_claim.status, Claim.REJECTED)
        self.assertEqual(self.item.status, Item.LISTED)
        self.assertEqual([m.to[0] for m in mail.outbox], [self.alice.email])

    def test_claim_status_cannot_be_edited_by_hand(self):
        response = self.web.get(f"/admin/claims/claim/{self.alices_claim.pk}/change/")
        form_fields = response.context["adminform"].form.fields
        for read_only in ("status", "reviewed_by", "reviewed_at", "created_at"):
            self.assertNotIn(read_only, form_fields)

    def test_notification_log_is_read_only(self):
        self.assertEqual(self.web.get("/admin/claims/notification/add/").status_code, 403)


class AuditFixClaimTests(ClaimTestCase):
    """Checks added during the backend audit."""

    URL = "/api/claims/"

    def test_reporter_cannot_claim_own_found_item(self):
        response = self.api(self.finder).post(
            self.URL, {"item": self.item.id, "proof": "Mine", "proof_photo": make_image()}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("item", response.data)
        self.assertFalse(Claim.objects.exists())

    def test_proof_longer_than_2000_characters_is_refused(self):
        response = self.api(self.alice).post(
            self.URL, {"item": self.item.id, "proof": "x" * 2001, "proof_photo": make_image()}, format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("proof", response.data)

    def test_proof_photo_gets_a_random_file_name(self):
        response = self.api(self.alice).post(
            self.URL, {"item": self.item.id, "proof": "Mine", "proof_photo": make_image("alice_id_card.jpg")},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201)
        name = Claim.objects.get().proof_photo.name
        self.assertTrue(name.startswith("claims/"))
        self.assertNotIn("alice", name)
        self.assertTrue(name.endswith(".jpg"))
