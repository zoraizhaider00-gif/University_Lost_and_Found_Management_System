import os
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from rest_framework.test import APIClient

from claims.models import Claim
from testing_utils import days_ago, make_big_image, make_image, make_item, make_user

from .models import Category, Item, ItemPhoto, Location

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="lostfound_test_media_")

# Set here, so the tests do not depend on the values in your .env file.
LIMITS = dict(MAX_PHOTO_SIZE_MB=5, MAX_PHOTOS_PER_ITEM=5, PAGE_SIZE=10, MEDIA_ROOT=TEST_MEDIA_ROOT)


def tearDownModule():
    shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)


@override_settings(**LIMITS)
class ReportItemTests(TestCase):
    URL = "/api/items/"

    def setUp(self):
        self.user = make_user("70000001")
        self.category = Category.objects.create(name="Wallet")
        self.location = Location.objects.create(name="Library")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def data(self, **changes):
        data = {
            "item_type": "lost",
            "category": self.category.id,
            "location": self.location.id,
            "date": str(days_ago(2)),
            "description": "Black leather wallet with a student card inside",
        }
        data.update(changes)
        return data

    def post(self, **changes):
        return self.client.post(self.URL, self.data(**changes), format="multipart")

    def test_report_a_lost_item_with_two_photos(self):
        response = self.client.post(
            self.URL,
            self.data(uploaded_photos=[make_image("a.jpg"), make_image("b.jpg")]),
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["item_type"], "lost")
        self.assertEqual(response.data["reporter"], self.user.id)
        self.assertEqual(response.data["category_name"], "Wallet")
        self.assertEqual(response.data["location_name"], "Library")
        self.assertNotIn("uploaded_photos", response.data)
        self.assertNotIn("remove_photos", response.data)

        self.assertEqual(len(response.data["photos"]), 2)
        for photo in response.data["photos"]:
            self.assertTrue(photo["image"].startswith("http://testserver/media/items/"))

        item = Item.objects.get(pk=response.data["id"])
        self.assertEqual(item.photos.count(), 2)
        for photo in item.photos.all():
            self.assertTrue(os.path.exists(photo.image.path))

    def test_report_without_photos_is_allowed(self):
        response = self.post()
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["photos"], [])

    def test_report_a_found_item(self):
        response = self.post(item_type="found")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["item_type"], "found")

    def test_report_also_works_with_json_when_there_are_no_photos(self):
        response = self.client.post(self.URL, self.data(), format="json")
        self.assertEqual(response.status_code, 201, response.data)

    def test_user_cannot_choose_status_or_reporter(self):
        other = make_user("70000002")
        response = self.post(status="listed", reporter=other.id)
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "pending")
        self.assertEqual(response.data["reporter"], self.user.id)

    def test_required_fields(self):
        response = self.client.post(self.URL, {}, format="multipart")
        self.assertEqual(response.status_code, 400)
        for field in ("item_type", "category", "location", "date", "description"):
            self.assertIn(field, response.data)

    def test_invalid_values_are_rejected(self):
        cases = {
            "item_type": "stolen",
            "category": 9999,
            "location": 9999,
            "date": "not-a-date",
            "description": "   ",
        }
        for field, value in cases.items():
            response = self.post(**{field: value})
            self.assertEqual(response.status_code, 400, field)
            self.assertIn(field, response.data, field)

    def test_date_cannot_be_in_the_future(self):
        response = self.post(date=str(days_ago(-1)))
        self.assertEqual(response.status_code, 400)
        self.assertIn("date", response.data)
        self.assertEqual(self.post(date=str(days_ago(0))).status_code, 201)  # today is fine

    def test_a_file_that_is_not_an_image_is_rejected(self):
        fake = SimpleUploadedFile("notes.txt", b"just text", content_type="text/plain")
        response = self.client.post(
            self.URL, self.data(uploaded_photos=[fake]), format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("uploaded_photos", response.data)
        self.assertEqual(Item.objects.count(), 0)  # nothing is saved when a photo is bad

    @override_settings(MAX_PHOTOS_PER_ITEM=2)
    def test_more_photos_than_the_limit_are_refused(self):
        photos = [make_image("a.jpg"), make_image("b.jpg"), make_image("c.jpg")]
        response = self.client.post(
            self.URL, self.data(uploaded_photos=photos), format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("at most 2 photos", str(response.data["uploaded_photos"]))
        self.assertEqual(Item.objects.count(), 0)

    @override_settings(MAX_PHOTOS_PER_ITEM=2)
    def test_exactly_the_limit_is_accepted(self):
        photos = [make_image("a.jpg"), make_image("b.jpg")]
        response = self.client.post(
            self.URL, self.data(uploaded_photos=photos), format="multipart"
        )
        self.assertEqual(response.status_code, 201, response.data)

    @override_settings(MAX_PHOTO_SIZE_MB=0.01)  # about 10 KB
    def test_a_photo_over_the_size_limit_is_refused(self):
        response = self.client.post(
            self.URL, self.data(uploaded_photos=[make_big_image()]), format="multipart"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("maximum size is 0.01 MB", str(response.data["uploaded_photos"]))
        self.assertEqual(Item.objects.count(), 0)
        self.assertEqual(ItemPhoto.objects.count(), 0)
        # A small picture is still fine with the same limit.
        ok = self.client.post(
            self.URL, self.data(uploaded_photos=[make_image()]), format="multipart"
        )
        self.assertEqual(ok.status_code, 201, ok.data)

    def test_login_is_required(self):
        response = APIClient().post(self.URL, self.data(), format="multipart")
        self.assertEqual(response.status_code, 401)


@override_settings(**LIMITS)
class SearchTests(TestCase):
    URL = "/api/items/"

    def setUp(self):
        self.user = make_user("70000001")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        # The Search Items page shows approved LOST reports. Created in this order, so the newest is item_c.
        lost = Item.LOST
        self.item_a = make_item(self.user, item_type=lost, category="Wallet", location="Library",
                                date=days_ago(5), description="Black leather wallet")
        self.item_b = make_item(self.user, item_type=lost, category="Phone", location="Library",
                                date=days_ago(4), description="iPhone with a blue cover")
        self.item_c = make_item(self.user, item_type=lost, category="Wallet", location="Cafeteria",
                                date=days_ago(4), description="Brown wallet with an ID card")
        self.pending = make_item(self.user, item_type=lost, status=Item.PENDING, category="Wallet")
        self.closed = make_item(self.user, item_type=lost, status=Item.CLOSED, category="Wallet")
        # Approved FOUND reports: never in the search, only on the Found Items page.
        self.found_old = make_item(self.user, category="Wallet", location="Library",
                                   date=days_ago(4), description="Black wallet found near the gate")
        self.found_new = make_item(self.user, category="Phone", location="Cafeteria",
                                   date=days_ago(2), description="Samsung phone with a cracked screen")
        self.wallet = Category.objects.get(name="Wallet")
        self.phone = Category.objects.get(name="Phone")
        self.library = Location.objects.get(name="Library")
        self.cafeteria = Location.objects.get(name="Cafeteria")

    def search(self, **params):
        response = self.client.get(self.URL, params)
        self.assertEqual(response.status_code, 200, response.data)
        return [item["id"] for item in response.data["results"]]

    def test_only_listed_items_are_returned_newest_first(self):
        self.assertEqual(self.search(), [self.item_c.id, self.item_b.id, self.item_a.id])

    def test_the_answer_is_one_page_with_a_count(self):
        response = self.client.get(self.URL)
        self.assertEqual(set(response.data), {"count", "next", "previous", "results"})
        self.assertEqual(response.data["count"], 3)

    def test_filter_by_category(self):
        self.assertEqual(self.search(category=self.phone.id), [self.item_b.id])
        self.assertEqual(self.search(category=self.wallet.id), [self.item_c.id, self.item_a.id])

    def test_filter_by_location(self):
        self.assertEqual(self.search(location=self.cafeteria.id), [self.item_c.id])
        self.assertEqual(self.search(location=self.library.id), [self.item_b.id, self.item_a.id])

    def test_filter_by_date(self):
        self.assertEqual(self.search(date=str(days_ago(4))), [self.item_c.id, self.item_b.id])
        self.assertEqual(self.search(date=str(days_ago(5))), [self.item_a.id])
        self.assertEqual(self.search(date=str(days_ago(9))), [])

    def test_found_reports_are_never_in_the_search(self):
        found = {self.found_old.id, self.found_new.id}
        for params in ({}, {"keyword": "wallet"}, {"keyword": "samsung"}, {"category": self.phone.id},
                       {"location": self.cafeteria.id}, {"date": str(days_ago(2))}):
            self.assertFalse(found & set(self.search(**params)), params)
        self.assertEqual(self.search(item_type="lost"), [self.item_c.id, self.item_b.id, self.item_a.id])

    def test_the_found_items_page_lists_only_approved_found_reports(self):
        self.assertEqual(self.search(item_type="found"), [self.found_new.id, self.found_old.id])
        self.assertEqual(self.search(item_type="found", category=self.phone.id), [self.found_new.id])
        self.assertEqual(self.search(item_type="found", location=self.library.id), [self.found_old.id])
        self.assertEqual(self.search(item_type="found", keyword="gate"), [self.found_old.id])
        self.assertEqual(self.search(item_type="found", date=str(days_ago(2))), [self.found_new.id])

    def test_all_lists_lost_and_found_reports_together(self):
        everything = {self.item_a.id, self.item_b.id, self.item_c.id, self.found_old.id, self.found_new.id}
        self.assertEqual(set(self.search(item_type="all")), everything)
        self.assertEqual(self.search(item_type="all", keyword="gate"), [self.found_old.id])
        self.assertEqual(set(self.search(item_type="all", category=self.phone.id)),
                         {self.item_b.id, self.found_new.id})
        response = self.client.get(self.URL, {"item_type": "everything"})
        self.assertEqual(response.status_code, 400)

    def test_found_reports_stay_in_the_database_and_can_be_opened(self):
        self.assertEqual(Item.objects.filter(item_type=Item.FOUND).count(), 2)
        self.assertEqual(self.client.get(f"{self.URL}{self.found_old.id}/").status_code, 200)
        mine = [i["id"] for i in self.client.get(f"{self.URL}mine/").data["results"]]
        self.assertIn(self.found_old.id, mine)

    def test_an_unknown_type_is_rejected(self):
        response = self.client.get(self.URL, {"item_type": "stolen"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("item_type", response.data)

    def test_keyword_looks_in_the_description_the_category_and_the_location(self):
        self.assertEqual(self.search(keyword="cover"), [self.item_b.id])  # description
        self.assertEqual(self.search(keyword="phone"), [self.item_b.id])  # category name
        self.assertEqual(self.search(keyword="cafeteria"), [self.item_c.id])  # location name
        self.assertEqual(self.search(keyword="library"), [self.item_b.id, self.item_a.id])

    def test_keyword_ignores_capital_letters(self):
        self.assertEqual(self.search(keyword="WALLET"), [self.item_c.id, self.item_a.id])

    def test_every_word_of_the_keyword_must_match(self):
        self.assertEqual(self.search(keyword="black wallet"), [self.item_a.id])
        self.assertEqual(self.search(keyword="wallet library"), [self.item_a.id])
        self.assertEqual(self.search(keyword="black brown"), [])

    def test_keyword_characters_are_not_wildcards(self):
        self.assertEqual(self.search(keyword="%"), [])
        self.assertEqual(self.search(keyword="_"), [])

    def test_keyword_can_be_combined_with_the_other_filters(self):
        self.assertEqual(self.search(keyword="wallet", location=self.cafeteria.id), [self.item_c.id])
        self.assertEqual(self.search(keyword="wallet", category=self.phone.id), [])

    def test_an_empty_or_blank_keyword_is_ignored(self):
        self.assertEqual(len(self.search(keyword="")), 3)
        self.assertEqual(len(self.search(keyword="   ")), 3)

    def test_a_keyword_can_have_at_most_100_characters(self):
        self.assertEqual(self.search(keyword="a" * 100), [])
        response = self.client.get(self.URL, {"keyword": "a" * 101})
        self.assertEqual(response.status_code, 400)
        self.assertIn("keyword", response.data)

    def test_filters_can_be_combined(self):
        self.assertEqual(
            self.search(category=self.wallet.id, location=self.cafeteria.id, date=str(days_ago(4))),
            [self.item_c.id],
        )
        self.assertEqual(self.search(category=self.phone.id, location=self.cafeteria.id), [])

    def test_empty_filters_are_ignored(self):
        self.assertEqual(len(self.search(category="", location="", date="", item_type="")), 3)

    def test_invalid_filters_return_400(self):
        for params in ({"category": "abc"}, {"location": "0"}, {"date": "20-11-2026"}):
            response = self.client.get(self.URL, params)
            self.assertEqual(response.status_code, 400, params)
            self.assertIn(list(params)[0], response.data)

    def test_unknown_parameters_are_ignored(self):
        self.assertEqual(len(self.search(color="red")), 3)

    def test_login_is_required(self):
        self.assertEqual(APIClient().get(self.URL).status_code, 401)


@override_settings(**LIMITS)
class PaginationTests(TestCase):
    def setUp(self):
        self.user = make_user("70000001")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        # Five listed items; the last one made is the newest.
        self.items = [
            make_item(self.user, item_type=Item.LOST, category="Wallet" if n % 2 == 0 else "Phone",
                      description=f"Item number {n}")
            for n in range(5)
        ]
        self.newest_first = [item.id for item in reversed(self.items)]

    @override_settings(PAGE_SIZE=2)
    def test_the_list_comes_in_pages(self):
        first = self.client.get("/api/items/").data
        self.assertEqual(first["count"], 5)
        self.assertEqual([i["id"] for i in first["results"]], self.newest_first[0:2])
        self.assertIsNone(first["previous"])
        self.assertIn("page=2", first["next"])

        last = self.client.get("/api/items/", {"page": 3}).data
        self.assertEqual([i["id"] for i in last["results"]], self.newest_first[4:5])
        self.assertIsNone(last["next"])
        self.assertIn("page=2", last["previous"])

    @override_settings(PAGE_SIZE=2)
    def test_all_pages_together_show_every_item_once(self):
        seen = []
        for page in (1, 2, 3):
            seen += [i["id"] for i in self.client.get("/api/items/", {"page": page}).data["results"]]
        self.assertEqual(seen, self.newest_first)

    @override_settings(PAGE_SIZE=2)
    def test_a_page_that_does_not_exist_is_a_404(self):
        response = self.client.get("/api/items/", {"page": 4})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["detail"], "Invalid page.")
        self.assertEqual(self.client.get("/api/items/", {"page": "abc"}).status_code, 404)

    @override_settings(PAGE_SIZE=1)
    def test_the_filters_are_kept_in_the_link_to_the_next_page(self):
        wallet = Category.objects.get(name="Wallet")
        data = self.client.get("/api/items/", {"category": wallet.id}).data
        self.assertEqual(data["count"], 3)
        self.assertIn(f"category={wallet.id}", data["next"])
        self.assertIn("page=2", data["next"])

    @override_settings(PAGE_SIZE=2)
    def test_my_reports_are_in_pages_too(self):
        data = self.client.get("/api/items/mine/").data
        self.assertEqual(data["count"], 5)
        self.assertEqual(len(data["results"]), 2)

    @override_settings(PAGE_SIZE=3)
    def test_the_page_size_comes_from_the_setting(self):
        self.assertEqual(len(self.client.get("/api/items/").data["results"]), 3)

    @override_settings(PAGE_SIZE=1)
    def test_the_category_and_location_lists_are_never_in_pages(self):
        # Start from the categories this test made (the database also has the standard ones).
        Category.objects.exclude(name__in=["Phone", "Wallet"]).delete()
        Location.objects.exclude(name="Library").delete()  # and the starter locations
        Category.objects.create(name="Keys")
        Location.objects.create(name="Cafeteria")
        categories = self.client.get("/api/categories/").data
        locations = self.client.get("/api/locations/").data
        self.assertIsInstance(categories, list)
        self.assertIsInstance(locations, list)
        self.assertEqual(len(categories), 3)  # Keys, Phone, Wallet
        self.assertEqual(len(locations), 2)  # Cafeteria, Library


@override_settings(**LIMITS)
class ItemDetailAndMineTests(TestCase):
    def setUp(self):
        self.owner = make_user("70000001")
        self.other = make_user("70000002")
        self.staff = make_user("70000003", is_staff=True)
        self.listed = make_item(self.owner, status=Item.LISTED)
        self.pending = make_item(self.owner, status=Item.PENDING)
        self.closed = make_item(self.owner, status=Item.CLOSED)
        self.others_pending = make_item(self.other, status=Item.PENDING)

    def get(self, user, url):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client.get(url)

    def test_everyone_logged_in_can_open_a_listed_item(self):
        response = self.get(self.other, f"/api/items/{self.listed.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.listed.id)

    def test_pending_and_closed_items_are_private_to_the_reporter_and_staff(self):
        for item in (self.pending, self.closed):
            url = f"/api/items/{item.id}/"
            self.assertEqual(self.get(self.owner, url).status_code, 200)
            self.assertEqual(self.get(self.staff, url).status_code, 200)
            self.assertEqual(self.get(self.other, url).status_code, 404)

    def test_login_is_required(self):
        self.assertEqual(self.get(None, f"/api/items/{self.listed.id}/").status_code, 401)
        self.assertEqual(self.get(None, "/api/items/mine/").status_code, 401)

    def test_my_reports_show_every_status_but_only_my_own(self):
        response = self.get(self.owner, "/api/items/mine/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)
        self.assertEqual(
            {item["id"]: item["status"] for item in response.data["results"]},
            {self.listed.id: "listed", self.pending.id: "pending", self.closed.id: "closed"},
        )


@override_settings(**LIMITS)
class EditItemTests(TestCase):
    """PUT and PATCH /api/items/<id>/ - the reporter changes their own report."""

    def setUp(self):
        self.owner = make_user("70000001")
        self.other = make_user("70000002")
        self.staff = make_user("70000003", is_staff=True)
        self.item = make_item(self.owner, status=Item.PENDING, item_type=Item.FOUND)
        self.url = f"/api/items/{self.item.id}/"
        self.phone = Category.objects.create(name="Phone")
        self.cafeteria = Location.objects.get_or_create(name="Cafeteria")[0]

    def api(self, user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    def add_photo(self, name="old.jpg"):
        return ItemPhoto.objects.create(item=self.item, image=make_image(name))

    def test_the_reporter_can_change_a_pending_report(self):
        response = self.api(self.owner).patch(
            self.url,
            {"description": "Brown wallet", "category": self.phone.id, "location": self.cafeteria.id,
             "date": str(days_ago(1))},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.item.refresh_from_db()
        self.assertEqual(
            (self.item.description, self.item.category, self.item.location, self.item.date, self.item.status),
            ("Brown wallet", self.phone, self.cafeteria, days_ago(1), Item.PENDING),
        )
        self.assertEqual(response.data["category_name"], "Phone")

    def test_changing_a_listed_report_sends_it_back_to_the_admin(self):
        Item.objects.filter(pk=self.item.pk).update(status=Item.LISTED)
        response = self.api(self.owner).patch(self.url, {"description": "Changed"}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "pending")
        # It cannot be found in the search until an admin approves it again.
        self.assertEqual(self.api(self.other).get("/api/items/").data["count"], 0)

    def test_put_replaces_all_the_fields(self):
        data = {
            "item_type": "found", "category": self.phone.id, "location": self.cafeteria.id,
            "date": str(days_ago(2)), "description": "Replaced",
        }
        response = self.api(self.owner).put(self.url, data, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["description"], "Replaced")

    def test_put_needs_every_required_field(self):
        response = self.api(self.owner).put(self.url, {"description": "Only this"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("category", response.data)

    def test_the_type_of_a_report_cannot_be_changed(self):
        response = self.api(self.owner).patch(self.url, {"item_type": "lost"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("item_type", response.data)
        same = self.api(self.owner).patch(self.url, {"item_type": "found"}, format="json")
        self.assertEqual(same.status_code, 200, same.data)

    def test_invalid_values_are_refused(self):
        for field, value in {"category": 9999, "date": str(days_ago(-1)), "description": " "}.items():
            response = self.api(self.owner).patch(self.url, {field: value}, format="json")
            self.assertEqual(response.status_code, 400, field)
            self.assertIn(field, response.data, field)

    def test_status_and_reporter_cannot_be_changed_by_hand(self):
        response = self.api(self.owner).patch(
            self.url, {"status": "listed", "reporter": self.other.id}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.item.refresh_from_db()
        self.assertEqual((self.item.status, self.item.reporter), (Item.PENDING, self.owner))

    def test_new_photos_can_be_added(self):
        self.add_photo()
        response = self.api(self.owner).patch(
            self.url, {"uploaded_photos": [make_image("a.jpg"), make_image("b.jpg")]}, format="multipart"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(len(response.data["photos"]), 3)
        self.assertEqual(self.item.photos.count(), 3)

    def test_photos_can_be_removed_and_their_files_are_deleted(self):
        keep = self.add_photo("keep.jpg")
        remove = self.add_photo("remove.jpg")
        removed_path = remove.image.path
        self.assertTrue(os.path.exists(removed_path))

        with self.captureOnCommitCallbacks(execute=True):
            response = self.api(self.owner).patch(
                self.url, {"remove_photos": [remove.id]}, format="json"
            )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual([p["id"] for p in response.data["photos"]], [keep.id])
        self.assertFalse(ItemPhoto.objects.filter(pk=remove.pk).exists())
        self.assertFalse(os.path.exists(removed_path))
        self.assertTrue(os.path.exists(keep.image.path))

    def test_a_photo_of_another_report_cannot_be_removed(self):
        foreign = ItemPhoto.objects.create(
            item=make_item(self.other, status=Item.LISTED), image=make_image("foreign.jpg")
        )
        response = self.api(self.owner).patch(self.url, {"remove_photos": [foreign.id]}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("remove_photos", response.data)
        self.assertTrue(ItemPhoto.objects.filter(pk=foreign.pk).exists())

    @override_settings(MAX_PHOTOS_PER_ITEM=3)
    def test_the_photo_limit_counts_the_photos_that_stay(self):
        first, second = self.add_photo("1.jpg"), self.add_photo("2.jpg")
        too_many = self.api(self.owner).patch(
            self.url, {"uploaded_photos": [make_image("a.jpg"), make_image("b.jpg")]}, format="multipart"
        )
        self.assertEqual(too_many.status_code, 400)
        self.assertIn("at most 3 photos", str(too_many.data["uploaded_photos"]))
        self.assertEqual(self.item.photos.count(), 2)

        # Taking one photo away makes room for two new ones: 2 - 1 + 2 = 3.
        fits = self.api(self.owner).patch(
            self.url,
            {"remove_photos": [first.id], "uploaded_photos": [make_image("a.jpg"), make_image("b.jpg")]},
            format="multipart",
        )
        self.assertEqual(fits.status_code, 200, fits.data)
        self.assertEqual(self.item.photos.count(), 3)
        self.assertTrue(self.item.photos.filter(pk=second.pk).exists())

    def test_only_the_reporter_can_change_the_report(self):
        Item.objects.filter(pk=self.item.pk).update(status=Item.LISTED)  # others can see it
        for user in (self.other, self.staff):
            self.assertEqual(self.api(user).patch(self.url, {"description": "X"}, format="json").status_code, 403)
            self.assertEqual(self.api(user).put(self.url, {}, format="json").status_code, 403)
        self.assertEqual(self.api().patch(self.url, {"description": "X"}, format="json").status_code, 401)
        self.item.refresh_from_db()
        self.assertEqual(self.item.description, "Black leather wallet")

    def test_other_peoples_pending_reports_do_not_exist_for_you(self):
        self.assertEqual(self.api(self.other).patch(self.url, {"description": "X"}, format="json").status_code, 404)

    def test_a_closed_report_cannot_be_changed(self):
        Item.objects.filter(pk=self.item.pk).update(status=Item.CLOSED)
        response = self.api(self.owner).patch(self.url, {"description": "X"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("can no longer be changed", response.data["detail"])

    def test_a_report_that_has_claims_cannot_be_changed(self):
        Item.objects.filter(pk=self.item.pk).update(status=Item.LISTED)
        Claim.objects.create(item=self.item, claimant=self.other, proof="Mine", proof_photo=make_image())
        for call in (
            lambda c: c.patch(self.url, {"description": "X"}, format="json"),
            lambda c: c.put(self.url, {}, format="json"),
        ):
            response = call(self.api(self.owner))
            self.assertEqual(response.status_code, 400)
            self.assertIn("can no longer be changed", response.data["detail"])
        self.item.refresh_from_db()
        self.assertEqual((self.item.description, self.item.status), ("Black leather wallet", Item.LISTED))


@override_settings(**LIMITS)
class DeleteItemTests(TestCase):
    """DELETE /api/items/<id>/ - the reporter deletes their own report."""

    def setUp(self):
        self.owner = make_user("70000001")
        self.other = make_user("70000002")
        self.staff = make_user("70000003", is_staff=True)

    def api(self, user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    def test_the_reporter_can_delete_a_pending_report_and_its_photo_files(self):
        item = make_item(self.owner, status=Item.PENDING)
        photos = [ItemPhoto.objects.create(item=item, image=make_image(f"{n}.jpg")) for n in range(2)]
        paths = [photo.image.path for photo in photos]
        self.assertTrue(all(os.path.exists(path) for path in paths))

        with self.captureOnCommitCallbacks(execute=True):
            response = self.api(self.owner).delete(f"/api/items/{item.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Item.objects.filter(pk=item.pk).exists())
        self.assertEqual(ItemPhoto.objects.count(), 0)
        self.assertFalse(any(os.path.exists(path) for path in paths))
        self.assertEqual(self.api(self.owner).get(f"/api/items/{item.id}/").status_code, 404)

    def test_the_reporter_can_delete_a_listed_report_that_nobody_claimed(self):
        item = make_item(self.owner, status=Item.LISTED, item_type=Item.LOST)
        self.assertEqual(self.api(self.owner).delete(f"/api/items/{item.id}/").status_code, 204)
        self.assertFalse(Item.objects.filter(pk=item.pk).exists())

    def test_a_report_with_claims_cannot_be_deleted(self):
        item = make_item(self.owner, status=Item.LISTED)
        Claim.objects.create(item=item, claimant=self.other, proof="Mine", proof_photo=make_image())
        response = self.api(self.owner).delete(f"/api/items/{item.id}/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("can no longer be changed or deleted", response.data["detail"])
        self.assertTrue(Item.objects.filter(pk=item.pk).exists())
        self.assertEqual(Claim.objects.count(), 1)

    def test_a_closed_report_cannot_be_deleted(self):
        item = make_item(self.owner, status=Item.CLOSED)
        self.assertEqual(self.api(self.owner).delete(f"/api/items/{item.id}/").status_code, 400)
        self.assertTrue(Item.objects.filter(pk=item.pk).exists())

    def test_only_the_reporter_can_delete(self):
        listed = make_item(self.owner, status=Item.LISTED)
        pending = make_item(self.owner, status=Item.PENDING)
        for user in (self.other, self.staff):
            self.assertEqual(self.api(user).delete(f"/api/items/{listed.id}/").status_code, 403)
        self.assertEqual(self.api(self.other).delete(f"/api/items/{pending.id}/").status_code, 404)
        self.assertEqual(self.api().delete(f"/api/items/{listed.id}/").status_code, 401)
        self.assertEqual(Item.objects.count(), 2)

    def test_deleting_an_unknown_report_is_a_404(self):
        self.assertEqual(self.api(self.owner).delete("/api/items/9999/").status_code, 404)


class LookupTests(TestCase):
    def test_categories_and_locations_are_listed_for_logged_in_users(self):
        Category.objects.all().delete()  # remove the standard categories the migration added
        Category.objects.create(name="Phone")
        Category.objects.create(name="Keys")
        Location.objects.all().delete()  # remove the starter locations the migration added
        Location.objects.create(name="Library")
        client = APIClient()
        self.assertEqual(client.get("/api/categories/").status_code, 401)
        self.assertEqual(client.get("/api/locations/").status_code, 401)

        client.force_authenticate(make_user("70000001"))
        categories = client.get("/api/categories/")
        self.assertEqual([c["name"] for c in categories.data], ["Keys", "Phone"])  # A to Z
        self.assertEqual(set(categories.data[0]), {"id", "name"})
        self.assertEqual([l["name"] for l in client.get("/api/locations/").data], ["Library"])

    def test_the_starter_locations_were_added_by_the_migration(self):
        names = set(Location.objects.values_list("name", flat=True))
        self.assertTrue({"Main Library", "Cafeteria", "Main Gate", "Other"} <= names)

    def test_a_location_added_by_an_admin_is_listed_at_once(self):
        client = APIClient()
        client.force_authenticate(make_user("70000001"))
        self.assertNotIn("Block C", [l["name"] for l in client.get("/api/locations/").data])
        admin = make_user("70000009", is_staff=True, is_superuser=True)
        admin_client = Client()
        admin_client.force_login(admin)
        response = admin_client.post("/admin/items/location/add/", {"name": "Block C"})
        self.assertEqual(response.status_code, 302)
        self.assertIn("Block C", [l["name"] for l in client.get("/api/locations/").data])


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT, MAX_PHOTOS_PER_ITEM=5, MAX_PHOTO_SIZE_MB=5, PAGE_SIZE=10)
class AuditFixItemTests(TestCase):
    """Checks added during the backend audit."""

    def setUp(self):
        self.user = make_user()
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.category = Category.objects.create(name="Phone")
        self.location = Location.objects.get_or_create(name="Cafeteria")[0]

    def data(self, **changes):
        data = {"item_type": "lost", "category": self.category.id, "location": self.location.id,
                "date": days_ago(1).isoformat(), "description": "Black phone"}
        data.update(changes)
        return data

    def test_description_longer_than_2000_characters_is_refused(self):
        response = self.client.post("/api/items/", self.data(description="x" * 2001), format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertIn("description", response.data)

    def test_photo_gets_a_random_file_name_and_is_served(self):
        response = self.client.post(
            "/api/items/", self.data(uploaded_photos=[make_image("my_phone.jpg")]), format="multipart"
        )
        self.assertEqual(response.status_code, 201)
        photo = ItemPhoto.objects.get()
        self.assertTrue(photo.image.name.startswith("items/"))
        self.assertNotIn("my_phone", photo.image.name)
        self.assertTrue(response.data["photos"][0]["image"].startswith("http://testserver/media/items/"))


class AdminModerationTests(TestCase):
    """The admin panel actions used to moderate reports."""

    def setUp(self):
        self.admin = make_user("70000099", "Admin", is_staff=True, is_superuser=True)
        self.reporter = make_user()
        self.client.force_login(self.admin)

    def run_action(self, action, items):
        return self.client.post(
            "/admin/items/item/",
            {"action": action, "_selected_action": [item.pk for item in items]},
            follow=True,
        )

    def test_approve_unlist_and_close(self):
        pending = make_item(self.reporter, status=Item.PENDING)
        listed = make_item(self.reporter, status=Item.LISTED)
        self.run_action("approve_reports", [pending])
        pending.refresh_from_db()
        self.assertEqual(pending.status, Item.LISTED)

        self.run_action("unlist_reports", [listed])
        listed.refresh_from_db()
        self.assertEqual(listed.status, Item.PENDING)

        self.run_action("close_reports", [pending, listed])
        pending.refresh_from_db()
        listed.refresh_from_db()
        self.assertEqual({pending.status, listed.status}, {Item.CLOSED})

    def test_admin_pages_open(self):
        item = make_item(self.reporter)
        for url in ("/admin/", "/admin/accounts/user/", "/admin/items/item/", f"/admin/items/item/{item.pk}/change/",
                    "/admin/claims/claim/", "/admin/claims/notification/", "/admin/items/category/",
                    "/admin/items/location/"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_normal_user_cannot_open_admin(self):
        self.client.force_login(self.reporter)
        response = self.client.get("/admin/items/item/")
        self.assertEqual(response.status_code, 302)


class StaffLookupApiTests(TestCase):
    """The website's Categories and Locations pages: add, rename, delete (staff only)."""

    def setUp(self):
        from audit.models import AdminActivityLog

        self.Log = AdminActivityLog
        self.admin = make_user("70000099", "Admin", is_staff=True)
        self.student = make_user("70000001")
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_staff_add_rename_and_delete_a_location_and_it_is_logged(self):
        response = self.client.post("/api/locations/", {"name": "  Block   C "}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["name"], "Block C")
        self.assertEqual(response.data["report_count"], 0)
        pk = response.data["id"]
        response = self.client.patch(f"/api/locations/{pk}/", {"name": "Block D"}, format="json")
        self.assertEqual(response.data["name"], "Block D")
        self.assertEqual(self.client.delete(f"/api/locations/{pk}/").status_code, 204)
        self.assertFalse(Location.objects.filter(pk=pk).exists())
        self.assertEqual(
            list(self.Log.objects.order_by("id").values_list("action", flat=True)),
            [self.Log.RECORD_CREATED, self.Log.RECORD_CHANGED, self.Log.RECORD_DELETED],
        )

    def test_names_must_be_unique_ignoring_capitals_and_not_empty(self):
        Category.objects.get_or_create(name="Keys")
        self.assertEqual(self.client.post("/api/categories/", {"name": "keys"}, format="json").status_code, 400)
        self.assertEqual(self.client.post("/api/categories/", {"name": "   "}, format="json").status_code, 400)
        other = Category.objects.create(name="Umbrellas")
        self.assertEqual(self.client.patch(f"/api/categories/{other.pk}/", {"name": "KEYS"}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(f"/api/categories/{other.pk}/", {"name": "umbrellas"}, format="json").status_code, 200)

    def test_a_location_used_by_a_report_cannot_be_deleted(self):
        item = make_item(self.student)
        response = self.client.delete(f"/api/locations/{item.location_id}/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("cannot be deleted", response.data["detail"])
        self.assertTrue(Location.objects.filter(pk=item.location_id).exists())

    def test_details_list_has_report_counts_for_staff_only(self):
        item = make_item(self.student)
        listed = self.client.get("/api/locations/", {"details": "true"}).data
        names = [row["name"] for row in listed]
        self.assertEqual(names, sorted(names, key=str.lower))  # still A to Z
        rows = {row["id"]: row for row in listed}
        self.assertEqual(rows[item.location_id]["report_count"], 1)
        self.client.force_authenticate(self.student)
        rows = self.client.get("/api/locations/", {"details": "true"}).data
        self.assertEqual(set(rows[0]), {"id", "name"})

    def test_normal_users_cannot_change_the_lists(self):
        self.client.force_authenticate(self.student)
        location = Location.objects.first()
        self.assertEqual(self.client.post("/api/locations/", {"name": "X"}, format="json").status_code, 403)
        self.assertEqual(self.client.patch(f"/api/locations/{location.pk}/", {"name": "X"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"/api/locations/{location.pk}/").status_code, 403)
        self.assertEqual(self.client.post("/api/categories/", {"name": "X"}, format="json").status_code, 403)


class StaffModerationApiTests(TestCase):
    """The website's Approve Reports page: GET /api/items/moderation/ and approve / unlist / close."""

    def setUp(self):
        from audit.models import AdminActivityLog
        from claims.models import Notification

        self.Log, self.Notification = AdminActivityLog, Notification
        self.admin = make_user("70000099", "Admin", is_staff=True)
        self.reporter = make_user("70000001", "Ali Raza")
        self.other = make_user("70000002", "Sara Khan")
        self.client = APIClient()
        self.client.force_authenticate(self.admin)

    def test_the_list_shows_pending_reports_oldest_first_with_the_reporter(self):
        first = make_item(self.reporter, item_type=Item.LOST, status=Item.PENDING)
        second = make_item(self.other, status=Item.PENDING)
        make_item(self.reporter, status=Item.LISTED)
        response = self.client.get("/api/items/moderation/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data["results"]], [first.id, second.id])
        self.assertEqual(response.data["results"][0]["reporter_details"]["full_name"], "Ali Raza")
        self.assertIn("identifying_features", response.data["results"][0])

    def test_the_list_filters_by_status_type_and_keyword(self):
        lost = make_item(self.reporter, item_type=Item.LOST, status=Item.PENDING)
        make_item(self.other, item_type=Item.FOUND, status=Item.PENDING)
        listed = make_item(self.other, status=Item.LISTED)
        ids = lambda query: [row["id"] for row in self.client.get("/api/items/moderation/", query).data["results"]]
        self.assertEqual(ids({"item_type": "lost"}), [lost.id])
        self.assertEqual(ids({"keyword": "ali"}), [lost.id])
        self.assertEqual(ids({"status": "listed"}), [listed.id])
        self.assertEqual(self.client.get("/api/items/moderation/", {"status": "lost"}).status_code, 400)

    def test_approve_lists_the_report_logs_it_and_tells_the_reporter(self):
        item = make_item(self.reporter, item_type=Item.LOST, status=Item.PENDING)
        response = self.client.post(f"/api/items/{item.id}/approve/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["status"], "listed")
        item.refresh_from_db()
        self.assertEqual(item.status, Item.LISTED)
        self.assertTrue(self.Log.objects.filter(action=self.Log.REPORT_APPROVED, admin=self.admin).exists())
        self.assertTrue(self.Notification.objects.filter(user=self.reporter, item=item).exists())
        # It is now in the search.
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get("/api/items/").data["count"], 1)

    def test_unlist_and_close(self):
        listed = make_item(self.reporter, status=Item.LISTED)
        self.assertEqual(self.client.post(f"/api/items/{listed.id}/unlist/").data["status"], "pending")
        self.assertEqual(self.client.post(f"/api/items/{listed.id}/close/").data["status"], "closed")

    def test_an_action_on_the_wrong_status_is_refused_and_changes_nothing(self):
        listed = make_item(self.reporter, status=Item.LISTED)
        closed = make_item(self.reporter, status=Item.CLOSED)
        self.assertEqual(self.client.post(f"/api/items/{listed.id}/approve/").status_code, 400)
        self.assertEqual(self.client.post(f"/api/items/{closed.id}/close/").status_code, 400)
        self.assertEqual(self.client.post(f"/api/items/{closed.id}/unlist/").status_code, 400)
        self.assertFalse(self.Log.objects.exists())

    def test_normal_users_cannot_moderate(self):
        item = make_item(self.reporter, status=Item.PENDING)
        self.client.force_authenticate(self.reporter)
        self.assertEqual(self.client.get("/api/items/moderation/").status_code, 403)
        for name in ("approve", "unlist", "close"):
            self.assertEqual(self.client.post(f"/api/items/{item.id}/{name}/").status_code, 403)
        item.refresh_from_db()
        self.assertEqual(item.status, Item.PENDING)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(f"/api/items/{item.id}/approve/").status_code, 401)

    def test_normal_users_never_see_reporter_details(self):
        item = make_item(self.reporter, status=Item.LISTED)
        self.client.force_authenticate(self.other)
        self.assertNotIn("reporter_details", self.client.get(f"/api/items/{item.id}/").data)
