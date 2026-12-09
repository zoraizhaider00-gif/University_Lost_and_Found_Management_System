"""
Tests for the database design: tables, constraints, relationships, the claim /
return workflow, notifications, the admin activity log and the data migration.

They run on whatever database settings.py points to, so running them with
DB_ENGINE=mysql checks the real MySQL constraints.
"""
import shutil
import tempfile

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.models import ProtectedError
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from audit.models import AdminActivityLog
from items.models import Category, Item, Location
from testing_utils import PASSWORD, make_image, make_item, make_user

from .models import Claim, ItemReturn, Notification

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="lostfound_db_test_media_")
SETTINGS = dict(MEDIA_ROOT=TEST_MEDIA_ROOT, MAX_PHOTO_SIZE_MB=5, MAX_PHOTOS_PER_ITEM=5, PAGE_SIZE=10)


def tearDownModule():
    shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)


def api(user=None):
    client = APIClient()
    if user:
        client.force_authenticate(user)
    return client


@override_settings(**SETTINGS)
class DatabaseTestCase(TestCase):
    def setUp(self):
        self.finder = make_user("71000001", "Finder One")
        self.alice = make_user("71000002", "Alice Owner")
        self.bob = make_user("71000003", "Bob Other")
        self.staff = make_user("71000009", "Admin Staff", is_staff=True)
        self.item = make_item(self.finder)  # found + listed

    def claim(self, claimant, item=None, status=Claim.PENDING, **extra):
        return Claim.objects.create(
            item=item or self.item, claimant=claimant, proof="My name is inside",
            proof_photo=make_image(), status=status, **extra,
        )

    def post(self, user, url, data=None):
        with self.captureOnCommitCallbacks(execute=True):
            return api(user).post(url, data or {}, format="json")


# --- Tables and constraints ------------------------------------------------------------


class TableTests(TestCase):
    def test_all_tables_and_views_exist_with_the_planned_names(self):
        names = set(connection.introspection.table_names(include_views=True))
        expected = {
            "users", "categories", "locations", "items", "item_photos", "claims",
            "item_returns", "notifications", "admin_activity_logs", "lost_items", "found_items",
        }
        self.assertTrue(expected <= names, expected - names)

    def test_the_standard_categories_were_added(self):
        names = set(Category.objects.values_list("name", flat=True))
        self.assertTrue(
            {"Electronics", "Bags", "Documents", "Books", "Accessories", "Clothing", "Keys", "Other"} <= names
        )


class UserTableTests(TestCase):
    def test_role_follows_the_staff_switch(self):
        user = make_user("71000100")
        self.assertEqual(user.role, User.ROLE_USER)
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        user.refresh_from_db()
        self.assertEqual(user.role, User.ROLE_ADMIN)
        admin = User.objects.create_superuser("root@example.com", "Root", PASSWORD)
        self.assertEqual(admin.role, User.ROLE_ADMIN)

    def test_the_database_refuses_a_role_that_does_not_match(self):
        user = make_user("71000101")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=user.pk).update(role="admin")  # bypasses save()

    def test_email_and_student_id_are_unique_but_many_users_can_leave_the_id_empty(self):
        make_user("71000102", student_id="FA22-001")
        make_user("71000103")
        make_user("71000104", student_id="")
        self.assertEqual(User.objects.filter(student_id__isnull=True).count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_user("71000105", student_id="FA22-001")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("71000102@student.uol.edu.pk", "Copy", PASSWORD)

    def test_passwords_are_stored_as_hashes(self):
        user = make_user("71000106")
        stored = User.objects.values_list("password", flat=True).get(pk=user.pk)
        self.assertNotIn(PASSWORD, stored)
        self.assertTrue(user.check_password(PASSWORD))

    def test_register_with_student_id_and_phone(self):
        response = api().post("/api/auth/register/", {
            "email": "71000107@student.uol.edu.pk", "full_name": "New Student", "password": PASSWORD,
            "student_id": "fa22-bscs-007", "phone_number": "+92 300 1234567",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        user = User.objects.get(email="71000107@student.uol.edu.pk")
        self.assertEqual((user.student_id, user.phone_number), ("FA22-BSCS-007", "+92 300 1234567"))

    def test_register_refuses_a_bad_phone_and_a_used_student_id(self):
        make_user("71000108", student_id="FA22-009")
        response = api().post("/api/auth/register/", {
            "email": "71000109@student.uol.edu.pk", "full_name": "X Y", "password": PASSWORD,
            "student_id": "fa22-009", "phone_number": "call me",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("student_id", response.data)
        self.assertIn("phone_number", response.data)


class ItemTableTests(DatabaseTestCase):
    def test_the_database_refuses_an_unknown_status_or_type(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Item.objects.filter(pk=self.item.pk).update(status="archived")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Item.objects.filter(pk=self.item.pk).update(item_type="stole")

    def test_category_names_are_unique_in_any_letter_case(self):
        Category.objects.create(name="Umbrella")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Category.objects.create(name="umbrella")

    def test_a_used_category_or_location_cannot_be_deleted(self):
        with self.assertRaises(ProtectedError):
            self.item.category.delete()
        with self.assertRaises(ProtectedError):
            self.item.location.delete()

    def test_an_item_with_claims_cannot_be_deleted(self):
        self.claim(self.alice)
        with self.assertRaises(ProtectedError):
            self.item.delete()

    def test_report_with_item_name_and_private_details(self):
        response = api(self.finder).post("/api/items/", {
            "item_type": "found", "title": "  Blue water bottle ", "category": self.item.category_id,
            "location": self.item.location_id, "date": timezone.localdate().isoformat(),
            "description": "Steel bottle", "identifying_features": "Sticker with the name 'Sara'",
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["title"], "Blue water bottle")
        self.assertEqual(response.data["identifying_features"], "Sticker with the name 'Sara'")
        self.assertIn("updated_at", response.data)

    def test_identifying_details_are_hidden_from_other_users(self):
        Item.objects.filter(pk=self.item.pk).update(identifying_features="Serial 12345")
        url = f"/api/items/{self.item.pk}/"
        self.assertNotIn("identifying_features", api(self.alice).get(url).data)
        self.assertNotIn("identifying_features", api(self.alice).get("/api/items/", {"item_type": "found"}).data["results"][0])
        self.assertEqual(api(self.finder).get(url).data["identifying_features"], "Serial 12345")
        self.assertEqual(api(self.staff).get(url).data["identifying_features"], "Serial 12345")

    def test_the_keyword_search_also_looks_at_the_item_name(self):
        Item.objects.filter(pk=self.item.pk).update(title="Casio calculator", description="Grey")
        results = api(self.alice).get("/api/items/", {"keyword": "casio", "item_type": "found"}).data
        self.assertEqual([r["id"] for r in results["results"]], [self.item.pk])

    def test_the_lost_and_found_views_split_the_items(self):
        lost = make_item(self.finder, item_type=Item.LOST)
        with connection.cursor() as cursor:
            cursor.execute("SELECT item_id, category_name, found_date FROM found_items")
            found_rows = cursor.fetchall()
            cursor.execute("SELECT item_id, lost_date FROM lost_items")
            lost_rows = cursor.fetchall()
        self.assertEqual([row[0] for row in found_rows], [self.item.pk])
        self.assertEqual(found_rows[0][1], "Wallet")
        self.assertEqual([row[0] for row in lost_rows], [lost.pk])

    def test_mysql_views_use_the_readers_rights(self):
        # So that a restored backup keeps working when the original MySQL user is missing.
        if connection.vendor != "mysql":
            self.skipTest("SQL SECURITY exists only in MySQL")
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT TABLE_NAME, SECURITY_TYPE FROM information_schema.VIEWS "
                "WHERE TABLE_SCHEMA = DATABASE() ORDER BY TABLE_NAME"
            )
            self.assertEqual(cursor.fetchall(), (("found_items", "INVOKER"), ("lost_items", "INVOKER")))


# --- Claims and returns ------------------------------------------------------------------


class ClaimWorkflowTests(DatabaseTestCase):
    def test_full_workflow_review_approve_hand_over(self):
        claim = self.claim(self.alice)
        other = self.claim(self.bob)

        response = self.post(self.staff, f"/api/claims/{claim.pk}/review/", {"remarks": "Checking the photo"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "under_review")
        self.assertEqual(response.data["admin_remarks"], "Checking the photo")

        response = self.post(self.staff, f"/api/claims/{claim.pk}/approve/", {"remarks": "Name matches"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["return_record"]["status"], "pending")

        record = ItemReturn.objects.get()
        self.assertEqual(
            (record.claim, record.item, record.claimant, record.verified_by, record.return_date),
            (claim, self.item, self.alice, self.staff, None),
        )
        other.refresh_from_db()
        self.assertEqual(other.status, Claim.REJECTED)

        response = self.post(self.staff, f"/api/claims/{claim.pk}/complete/", {"remarks": "Collected at the desk"})
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "completed")
        record.refresh_from_db()
        self.assertEqual(record.status, ItemReturn.COMPLETED)
        self.assertIsNotNone(record.return_date)
        self.assertEqual(record.remarks, "Collected at the desk")

        # The claimant sees the result in "My claims".
        mine = api(self.alice).get("/api/claims/mine/").data["results"][0]
        self.assertEqual((mine["status"], mine["return_record"]["status"]), ("completed", "completed"))

        actions = list(AdminActivityLog.objects.order_by("id").values_list("action", flat=True))
        self.assertEqual(actions, ["claim_under_review", "claim_approved", "return_completed"])
        self.assertTrue(all(log.admin == self.staff for log in AdminActivityLog.objects.all()))

        alice_types = set(Notification.objects.filter(user=self.alice).values_list("notification_type", flat=True))
        self.assertEqual(alice_types, {"claim_under_review", "claim_approved", "item_returned"})
        finder_types = set(Notification.objects.filter(user=self.finder).values_list("notification_type", flat=True))
        self.assertEqual(finder_types, {"item_status", "item_returned"})

    def test_wrong_order_of_steps_is_refused(self):
        claim = self.claim(self.alice)
        self.assertEqual(self.post(self.staff, f"/api/claims/{claim.pk}/complete/").status_code, 400)
        self.post(self.staff, f"/api/claims/{claim.pk}/reject/")
        for action in ("review", "approve", "reject", "complete"):
            self.assertEqual(self.post(self.staff, f"/api/claims/{claim.pk}/{action}/").status_code, 400, action)
        self.assertFalse(ItemReturn.objects.exists())

    def test_only_staff_can_change_claims_or_read_returns_and_logs(self):
        claim = self.claim(self.alice)
        for action in ("review", "complete"):
            self.assertEqual(self.post(self.alice, f"/api/claims/{claim.pk}/{action}/").status_code, 403)
        for url in ("/api/returns/", "/api/activity-logs/"):
            self.assertEqual(api(self.alice).get(url).status_code, 403, url)
            self.assertEqual(api().get(url).status_code, 401, url)
            self.assertEqual(api(self.staff).get(url).status_code, 200, url)

    def test_staff_can_filter_claims_by_status(self):
        self.claim(self.alice)
        self.claim(self.bob, status=Claim.UNDER_REVIEW)
        data = api(self.staff).get("/api/claims/", {"status": "under_review"}).data
        self.assertEqual([c["claimant"]["id"] for c in data["results"]], [self.bob.pk])
        self.assertEqual(api(self.staff).get("/api/claims/", {"status": "nonsense"}).status_code, 400)

    def test_remarks_are_limited(self):
        claim = self.claim(self.alice)
        response = self.post(self.staff, f"/api/claims/{claim.pk}/reject/", {"remarks": "x" * 1001})
        self.assertEqual(response.status_code, 400)
        self.assertIn("remarks", response.data)

    def test_returns_list(self):
        claim = self.claim(self.alice)
        self.post(self.staff, f"/api/claims/{claim.pk}/approve/")
        data = api(self.staff).get("/api/returns/").data
        self.assertEqual(data["count"], 1)
        row = data["results"][0]
        self.assertEqual((row["claim"], row["item"], row["claimant"]["id"]), (claim.pk, self.item.pk, self.alice.pk))
        self.assertEqual(row["verified_by_email"], self.staff.email)
        self.assertEqual(api(self.staff).get("/api/returns/", {"status": "completed"}).data["count"], 0)


class ConstraintTests(DatabaseTestCase):
    def test_the_database_refuses_an_unknown_claim_status(self):
        claim = self.claim(self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Claim.objects.filter(pk=claim.pk).update(status="maybe")

    def test_a_decided_claim_must_have_a_decision_time(self):
        claim = self.claim(self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Claim.objects.filter(pk=claim.pk).update(status=Claim.APPROVED)

    def test_a_return_needs_an_approved_claim_with_the_same_item_and_claimant(self):
        pending = self.claim(self.alice)
        with self.assertRaises(ValidationError):
            ItemReturn.objects.create(claim=pending, item=self.item, claimant=self.alice)

        approved = self.claim(self.bob, status=Claim.APPROVED, reviewed_at=timezone.now())
        other_item = make_item(self.finder)
        with self.assertRaises(ValidationError):
            ItemReturn.objects.create(claim=approved, item=other_item, claimant=self.bob)
        with self.assertRaises(ValidationError):
            ItemReturn.objects.create(claim=approved, item=self.item, claimant=self.alice)
        ItemReturn.objects.create(claim=approved, item=self.item, claimant=self.bob)  # correct one is fine

    def test_an_item_can_be_returned_only_once(self):
        first = self.claim(self.alice, status=Claim.APPROVED, reviewed_at=timezone.now())
        second = self.claim(self.bob, status=Claim.APPROVED, reviewed_at=timezone.now())
        ItemReturn.objects.create(claim=first, item=self.item, claimant=self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ItemReturn.objects.create(claim=second, item=self.item, claimant=self.bob)

    def test_a_completed_return_must_have_a_date(self):
        claim = self.claim(self.alice, status=Claim.APPROVED, reviewed_at=timezone.now())
        record = ItemReturn.objects.create(claim=claim, item=self.item, claimant=self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ItemReturn.objects.filter(pk=record.pk).update(status=ItemReturn.COMPLETED)

    def test_a_claim_with_a_return_record_cannot_be_deleted(self):
        claim = self.claim(self.alice, status=Claim.APPROVED, reviewed_at=timezone.now())
        ItemReturn.objects.create(claim=claim, item=self.item, claimant=self.alice)
        with self.assertRaises(ProtectedError):
            claim.delete()

    def test_deleting_an_admin_keeps_the_activity_log(self):
        temporary_admin = make_user("71000200", is_staff=True)
        claim = self.claim(self.alice)
        self.post(temporary_admin, f"/api/claims/{claim.pk}/review/")
        temporary_admin.delete()
        log = AdminActivityLog.objects.get()
        self.assertIsNone(log.admin)
        self.assertEqual(log.admin_email, "71000200@student.uol.edu.pk")


# --- Notifications -----------------------------------------------------------------------


class NotificationTests(DatabaseTestCase):
    def test_submitting_a_claim_notifies_the_claimant_and_the_finder(self):
        response = api(self.alice).post("/api/claims/", {
            "item": self.item.pk, "proof": "Mine", "proof_photo": make_image(),
        }, format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(Notification.objects.filter(user=self.alice, notification_type="claim_submitted").exists())
        finder_note = Notification.objects.get(user=self.finder)
        self.assertEqual(finder_note.notification_type, "claim_submitted")
        self.assertNotIn(self.alice.email, finder_note.message)  # the claimant stays private

    def test_users_see_only_their_own_notifications_and_can_mark_them_read(self):
        mine = Notification.objects.create(user=self.alice, title="One", message="m")
        Notification.objects.create(user=self.alice, title="Two", message="m")
        theirs = Notification.objects.create(user=self.bob, title="Bob's", message="m")

        data = api(self.alice).get("/api/notifications/").data
        self.assertEqual({n["title"] for n in data["results"]}, {"One", "Two"})
        self.assertEqual(api(self.alice).get("/api/notifications/unread-count/").data, {"unread": 2})

        response = api(self.alice).post(f"/api/notifications/{mine.pk}/read/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["is_read"])
        self.assertIsNotNone(response.data["read_at"])
        self.assertEqual(api(self.alice).get("/api/notifications/", {"unread": "true"}).data["count"], 1)

        self.assertEqual(api(self.alice).post(f"/api/notifications/{theirs.pk}/read/").status_code, 404)
        theirs.refresh_from_db()
        self.assertFalse(theirs.is_read)

        self.assertEqual(api(self.alice).post("/api/notifications/read-all/").data, {"marked_read": 1})
        self.assertEqual(api(self.alice).get("/api/notifications/unread-count/").data, {"unread": 0})
        self.assertEqual(api().get("/api/notifications/").status_code, 401)


# --- Admin panel ---------------------------------------------------------------------------


@override_settings(**SETTINGS)
class AdminPanelLogTests(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.superuser = make_user("71000010", "Super Admin", is_staff=True, is_superuser=True)
        self.web = Client()
        self.web.force_login(self.superuser)

    def test_new_admin_pages_open_and_are_read_only(self):
        for model in ("claims/itemreturn", "audit/adminactivitylog", "claims/notification"):
            self.assertEqual(self.web.get(f"/admin/{model}/").status_code, 200, model)
        self.assertEqual(self.web.get("/admin/claims/itemreturn/add/").status_code, 403)
        self.assertEqual(self.web.get("/admin/audit/adminactivitylog/add/").status_code, 403)

    def test_report_moderation_is_logged_and_the_reporter_notified(self):
        pending = make_item(self.finder, status=Item.PENDING)
        self.web.post("/admin/items/item/", {"action": "approve_reports", "_selected_action": [pending.pk]})
        pending.refresh_from_db()
        self.assertEqual(pending.status, Item.LISTED)
        log = AdminActivityLog.objects.get()
        self.assertEqual((log.action, log.target_type, log.target_id, log.admin), (
            "report_approved", "item", pending.pk, self.superuser))
        self.assertTrue(Notification.objects.filter(user=self.finder, item=pending, notification_type="item_status").exists())

    def test_adding_a_category_in_the_admin_panel_is_logged(self):
        response = self.web.post("/admin/items/category/add/", {"name": "Umbrellas"})
        self.assertEqual(response.status_code, 302)
        log = AdminActivityLog.objects.get()
        self.assertEqual((log.action, log.target_type), ("record_created", "category"))

    def test_making_a_user_an_admin_in_the_panel_updates_the_role_and_is_logged(self):
        url = f"/admin/accounts/user/{self.alice.pk}/change/"
        response = self.web.post(url, {
            "email": self.alice.email, "full_name": self.alice.full_name, "student_id": "",
            "phone_number": "", "is_staff": "on", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["adminform"].form.errors)
        self.alice.refresh_from_db()
        self.assertEqual(self.alice.role, User.ROLE_ADMIN)
        self.assertEqual(AdminActivityLog.objects.get().action, "record_changed")


# --- Data migration ------------------------------------------------------------------------


class UpgradeKeepsExistingDataTests(TransactionTestCase):
    """
    Builds a database in the state before this upgrade, fills it with data,
    runs the new migrations and checks that every row is kept and converted.
    """

    before = [
        ("accounts", "0003_user_date_joined"),
        ("items", "0002_alter_itemphoto_image"),
        ("claims", "0002_alter_claim_proof_photo"),
        ("audit", None),
    ]
    after = [
        ("accounts", "0004_user_profile_role_users_table"),
        ("items", "0006_views_sql_security_invoker"),
        ("claims", "0003_claims_returns_notifications"),
        ("audit", "0001_initial"),
    ]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def test_existing_rows_survive_the_upgrade(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state([node for node in self.before if node[1]]).apps

        # Start like a database made before the upgrade: no standard categories yet.
        old.get_model("items", "Category").objects.all().delete()

        OldUser = old.get_model("accounts", "User")
        staff = OldUser.objects.create(email="staff@example.com", full_name="Old Staff", is_staff=True,
                                       email_verified=True, password="x")
        finder = OldUser.objects.create(email="f@student.uol.edu.pk", full_name="Finder", password="x")
        owner = OldUser.objects.create(email="o@student.uol.edu.pk", full_name="Owner", password="x")
        OldCategory = old.get_model("items", "Category")
        category = OldCategory.objects.create(name="keys")  # lower case on purpose
        # The same category spelled differently. (MySQL already refused such a
        # duplicate before the upgrade, so it can only exist in other databases.)
        if connection.vendor == "mysql":
            duplicate = category
        else:
            duplicate = OldCategory.objects.create(name="Keys ")
        location = old.get_model("items", "Location").objects.create(name="Library")
        old.get_model("items", "Item").objects.create(
            reporter=finder, item_type="lost", category=duplicate, location=location,
            date=timezone.localdate(), description="Report on the duplicate category",
        )
        item = old.get_model("items", "Item").objects.create(
            reporter=finder, item_type="found", category=category, location=location,
            date=timezone.localdate(), description="Old report", status="closed",
        )
        old_claim = old.get_model("claims", "Claim").objects.create(
            item=item, claimant=owner, proof="old proof", proof_photo="claims/old.jpg",
            status="approved", reviewed_by=staff, reviewed_at=timezone.now(),
        )
        old.get_model("claims", "Notification").objects.create(
            user=owner, subject="Your claim has been approved", message="Old e-mail text",
        )

        executor = MigrationExecutor(connection)
        executor.migrate(self.after)
        new = executor.loader.project_state(self.after).apps

        NewUser = new.get_model("accounts", "User")
        self.assertEqual(NewUser.objects.count(), 3)
        self.assertEqual(NewUser.objects.get(pk=staff.pk).role, "admin")
        self.assertEqual(NewUser.objects.get(pk=owner.pk).role, "user")

        new_item = new.get_model("items", "Item").objects.get(pk=item.pk)
        self.assertEqual((new_item.description, new_item.status, new_item.title), ("Old report", "closed", ""))

        Category = new.get_model("items", "Category")
        self.assertEqual(list(Category.objects.filter(name__istartswith="keys").values_list("pk", flat=True)),
                         [category.pk])  # duplicates merged into the oldest, standard "Keys" not added again
        moved = new.get_model("items", "Item").objects.get(description="Report on the duplicate category")
        self.assertEqual(moved.category_id, category.pk)  # its report was kept and moved
        self.assertTrue(Category.objects.filter(name="Electronics").exists())

        claim = new.get_model("claims", "Claim").objects.get(pk=old_claim.pk)
        self.assertEqual(claim.status, "completed")
        record = new.get_model("claims", "ItemReturn").objects.get(claim_id=claim.pk)
        self.assertEqual((record.item_id, record.claimant_id, record.verified_by_id, record.status),
                         (item.pk, owner.pk, staff.pk, "completed"))
        self.assertEqual(record.return_date, claim.reviewed_at)

        note = new.get_model("claims", "Notification").objects.get()
        self.assertEqual((note.title, note.message, note.notification_type, note.email_sent),
                         ("Your claim has been approved", "Old e-mail text", "claim_approved", True))


class RemovingEmailVerificationTests(TransactionTestCase):
    """Migration accounts/0005 drops "email_verified" and keeps every user and their data."""

    before = [("accounts", "0004_user_profile_role_users_table")]
    after = [("accounts", "0005_remove_user_email_verified")]

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())

    def column_names(self):
        with connection.cursor() as cursor:
            return {c.name for c in connection.introspection.get_table_description(cursor, "users")}

    def test_users_are_kept_and_unverified_accounts_can_log_in(self):
        from django.contrib.auth.hashers import make_password
        from rest_framework.test import APIClient

        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state(self.before).apps
        OldUser = old.get_model("accounts", "User")
        waiting = OldUser.objects.create(
            email="70144204@student.uol.edu.pk", full_name="Waiting Student", student_id="70144204",
            phone_number="+92 300 1234567", password=make_password(PASSWORD), email_verified=False,
        )
        OldUser.objects.create(email="70144205@student.uol.edu.pk", full_name="Verified Student",
                               password=make_password(PASSWORD), email_verified=True)
        self.assertIn("email_verified", self.column_names())

        executor = MigrationExecutor(connection)
        executor.migrate(self.after)
        self.assertNotIn("email_verified", self.column_names())

        user = User.objects.get(pk=waiting.pk)
        self.assertEqual((user.email, user.full_name, user.student_id, user.phone_number, user.role),
                         ("70144204@student.uol.edu.pk", "Waiting Student", "70144204", "+92 300 1234567", "user"))
        self.assertTrue(user.check_password(PASSWORD))  # the password hash is unchanged
        self.assertEqual(User.objects.count(), 2)

        login = APIClient().post("/api/auth/login/", {"email": user.email, "password": PASSWORD}, format="json")
        self.assertEqual(login.status_code, 200, login.data)
        self.assertIn("token", login.data)

    def test_undoing_the_migration_locks_nobody_out(self):
        executor = MigrationExecutor(connection)
        executor.migrate(self.after)
        User.objects.create_user(email="70144204@student.uol.edu.pk", full_name="Student", password=PASSWORD)

        executor = MigrationExecutor(connection)
        executor.migrate(self.before)
        old = executor.loader.project_state(self.before).apps
        self.assertTrue(old.get_model("accounts", "User").objects.get().email_verified)
