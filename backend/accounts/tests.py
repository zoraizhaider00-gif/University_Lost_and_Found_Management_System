import re
from unittest import mock

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from claims.models import Notification
from testing_utils import PASSWORD, make_user

from .models import User

REGISTER_URL = "/api/auth/register/"
LOGIN_URL = "/api/auth/login/"
LOGOUT_URL = "/api/auth/logout/"
RESET_URL = "/api/auth/password-reset/"
RESET_CONFIRM_URL = "/api/auth/password-reset/confirm/"

NEW_PASSWORD = "An0ther!Pass#2027"


def link_parts(message):
    """The uid and the token inside the link of an e-mail."""
    match = re.search(r"uid=([^&\s]+)&token=(\S+)", message.body)
    return match.group(1), match.group(2)


def uid_of(user):
    return urlsafe_base64_encode(force_bytes(user.pk))


@override_settings(
    UNIVERSITY_EMAIL_DOMAIN="student.uol.edu.pk", FRONTEND_URL="https://app.example.com"
)
class RegistrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def data(self, **changes):
        data = {
            "email": "70144204@student.uol.edu.pk",
            "full_name": "Test Student",
            "password": PASSWORD,
        }
        data.update(changes)
        return data

    def test_register_with_a_university_email(self):
        response = self.client.post(REGISTER_URL, self.data(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["email"], "70144204@student.uol.edu.pk")
        self.assertNotIn("password", response.data)
        user = User.objects.get(email="70144204@student.uol.edu.pk")
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotEqual(user.password, PASSWORD)  # stored as a hash
        self.assertFalse(user.is_staff)
        self.assertTrue(user.is_active)

    def test_after_registering_the_user_can_log_in_at_once_without_any_code(self):
        self.client.post(REGISTER_URL, self.data(), format="json")
        self.assertEqual(len(mail.outbox), 0)  # no verification e-mail
        self.assertFalse(Notification.objects.exists())
        response = self.client.post(
            LOGIN_URL, {"email": "70144204@student.uol.edu.pk", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(set(response.data), {"token", "user"})  # nothing else to do

    def test_the_old_verification_endpoints_are_gone(self):
        for url in ("/api/auth/verify-email/", "/api/auth/resend-verification/"):
            response = self.client.post(url, {"email": "x@student.uol.edu.pk"}, format="json")
            self.assertEqual(response.status_code, 404, url)

    def test_email_is_saved_in_lowercase(self):
        response = self.client.post(
            REGISTER_URL, self.data(email="70144204@STUDENT.UOL.EDU.PK"), format="json"
        )
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(User.objects.filter(email="70144204@student.uol.edu.pk").exists())

    def test_other_email_domains_are_rejected_and_nothing_is_sent(self):
        for email in (
            "someone@gmail.com",
            "70144204@mail.student.uol.edu.pk",  # sub-domain
            "70144204@student.uol.edu.pk.evil.com",
            "70144204@evil-student.uol.edu.pk",
        ):
            response = self.client.post(REGISTER_URL, self.data(email=email), format="json")
            self.assertEqual(response.status_code, 400, email)
            self.assertIn("email", response.data, email)
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_duplicate_email_is_rejected_in_any_letter_case(self):
        self.client.post(REGISTER_URL, self.data(), format="json")
        response = self.client.post(
            REGISTER_URL, self.data(email="70144204@Student.UOL.edu.pk"), format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)
        self.assertEqual(User.objects.count(), 1)

    def test_weak_password_is_rejected(self):
        response = self.client.post(REGISTER_URL, self.data(password="12345678"), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data)
        self.assertEqual(User.objects.count(), 0)

    def test_full_name_and_password_are_required(self):
        for missing in ("full_name", "password", "email"):
            data = self.data()
            del data[missing]
            response = self.client.post(REGISTER_URL, data, format="json")
            self.assertEqual(response.status_code, 400, missing)
            self.assertIn(missing, response.data, missing)

    def test_a_wrong_token_header_does_not_block_registration(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        response = self.client.post(REGISTER_URL, self.data(), format="json")
        self.assertEqual(response.status_code, 201, response.data)

    def test_registration_does_not_need_a_working_e_mail_server(self):
        with mock.patch("claims.notifications.send_mail", side_effect=Exception("SMTP is down")):
            response = self.client.post(REGISTER_URL, self.data(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(User.objects.filter(email="70144204@student.uol.edu.pk").exists())

    def test_superuser_can_use_any_email_and_log_in(self):
        admin = User.objects.create_superuser(
            email="admin@example.com", full_name="Admin", password=PASSWORD
        )
        self.assertTrue(admin.is_staff and admin.is_superuser)
        response = self.client.post(
            LOGIN_URL, {"email": "admin@example.com", "password": PASSWORD}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["user"]["role"], "admin")


class LoginTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = make_user("70144204", "Test Student")

    def login(self, email="70144204@student.uol.edu.pk", password=PASSWORD):
        return self.client.post(LOGIN_URL, {"email": email, "password": password}, format="json")

    def test_login_returns_token_and_user(self):
        response = self.login()
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data["token"], Token.objects.get(user=self.user).key)
        user = dict(response.data["user"])
        self.assertTrue(user.pop("date_joined"))
        self.assertEqual(
            user,
            {"id": self.user.id, "email": self.user.email, "full_name": "Test Student", "is_staff": False,
             "role": "user", "student_id": None, "phone_number": ""},
        )
        self.assertNotIn("password", response.data["user"])

    def test_login_twice_gives_the_same_token(self):
        self.assertEqual(self.login().data["token"], self.login().data["token"])

    def test_email_is_not_case_sensitive(self):
        self.assertEqual(self.login(email="70144204@STUDENT.uol.edu.pk").status_code, 200)

    def test_wrong_password_and_unknown_email_are_rejected(self):
        for response in (self.login(password="wrong"), self.login(email="nobody@student.uol.edu.pk")):
            self.assertEqual(response.status_code, 400)
            self.assertIn("non_field_errors", response.data)
        self.assertFalse(Token.objects.exists())

    def test_inactive_user_cannot_log_in(self):
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.login().status_code, 400)

    def test_wrong_password_message_does_not_say_whether_the_account_exists(self):
        wrong_password = self.login(password="wrong").data
        unknown_email = self.login(email="nobody@student.uol.edu.pk").data
        self.assertEqual(wrong_password, unknown_email)
        self.assertEqual(wrong_password["non_field_errors"], ["Incorrect email or password."])

    def test_staff_flag_is_returned(self):
        make_user("70144205", is_staff=True)
        response = self.login(email="70144205@student.uol.edu.pk")
        self.assertTrue(response.data["user"]["is_staff"])

    def test_a_wrong_token_header_does_not_block_login(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        self.assertEqual(self.login().status_code, 200)


class TokenAuthenticationTests(TestCase):
    """The token from login must open the protected endpoints."""

    def test_protected_endpoint_needs_a_valid_token(self):
        client = APIClient()
        self.assertEqual(client.get("/api/categories/").status_code, 401)

        client.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        self.assertEqual(client.get("/api/categories/").status_code, 401)

        make_user("70144204")
        token = client.post(
            LOGIN_URL, {"email": "70144204@student.uol.edu.pk", "password": PASSWORD}, format="json"
        ).data["token"]
        client.credentials(HTTP_AUTHORIZATION=f"Token {token}")
        self.assertEqual(client.get("/api/categories/").status_code, 200)


class LogoutTests(TestCase):
    def setUp(self):
        self.user = make_user("70144204")
        self.client = APIClient()
        login = self.client.post(
            LOGIN_URL, {"email": self.user.email, "password": PASSWORD}, format="json"
        )
        self.token = login.data["token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token}")

    def test_logout_deletes_the_token(self):
        self.assertEqual(self.client.get("/api/categories/").status_code, 200)
        response = self.client.post(LOGOUT_URL)
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Token.objects.filter(user=self.user).exists())
        # The old token is dead.
        self.assertEqual(self.client.get("/api/categories/").status_code, 401)

    def test_logging_in_again_makes_a_new_token(self):
        self.client.post(LOGOUT_URL)
        fresh = APIClient().post(
            LOGIN_URL, {"email": self.user.email, "password": PASSWORD}, format="json"
        )
        self.assertEqual(fresh.status_code, 200)
        self.assertNotEqual(fresh.data["token"], self.token)

    def test_logout_needs_a_login(self):
        self.assertEqual(APIClient().post(LOGOUT_URL).status_code, 401)
        wrong = APIClient()
        wrong.credentials(HTTP_AUTHORIZATION="Token not-a-real-token")
        self.assertEqual(wrong.post(LOGOUT_URL).status_code, 401)

    def test_logout_does_not_touch_other_users(self):
        other = make_user("70144299")
        Token.objects.create(user=other)
        self.client.post(LOGOUT_URL)
        self.assertTrue(Token.objects.filter(user=other).exists())


@override_settings(FRONTEND_URL="https://app.example.com")
class PasswordResetTests(TestCase):
    MESSAGE = "If an account with this e-mail address exists"

    def setUp(self):
        self.client = APIClient()
        self.user = make_user("70144204", "Test Student")

    def request_reset(self, email="70144204@student.uol.edu.pk"):
        return self.client.post(RESET_URL, {"email": email}, format="json")

    def confirm(self, uid, token, password=NEW_PASSWORD):
        return self.client.post(
            RESET_CONFIRM_URL, {"uid": uid, "token": token, "password": password}, format="json"
        )

    def login(self, password):
        return self.client.post(
            LOGIN_URL, {"email": self.user.email, "password": password}, format="json"
        )

    def test_request_sends_a_link_and_logs_it_without_the_link(self):
        response = self.request_reset()
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.MESSAGE, response.data["detail"])
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.user.email])
        self.assertEqual(message.subject, "Reset your password")
        self.assertIn("https://app.example.com/reset-password?uid=", message.body)

        logged = Notification.objects.get()
        self.assertEqual(logged.title, "Reset your password")
        self.assertNotIn("http", logged.message)

    def test_the_answer_is_the_same_for_unknown_and_deactivated_accounts(self):
        deactivated = make_user("70144205")
        deactivated.is_active = False
        deactivated.save()
        known = self.request_reset().data
        mail.outbox.clear()
        for email in ("nobody@student.uol.edu.pk", "70144205@student.uol.edu.pk"):
            response = self.request_reset(email)
            self.assertEqual(response.status_code, 200, email)
            self.assertEqual(response.data, known, email)
        self.assertEqual(len(mail.outbox), 0)

    def test_letter_case_does_not_matter(self):
        self.request_reset("70144204@STUDENT.uol.edu.pk")
        self.assertEqual(len(mail.outbox), 1)

    def test_an_email_address_is_required(self):
        response = self.client.post(RESET_URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.data)

    def test_the_link_sets_a_new_password_and_logs_everyone_out(self):
        old_token = self.login(PASSWORD).data["token"]
        self.request_reset()
        uid, token = link_parts(mail.outbox[0])

        response = self.confirm(uid, token)
        self.assertEqual(response.status_code, 200, response.data)
        self.assertIn("password has been changed", response.data["detail"])

        self.assertEqual(self.login(PASSWORD).status_code, 400)  # the old password is dead
        fresh = self.login(NEW_PASSWORD)
        self.assertEqual(fresh.status_code, 200)
        self.assertNotEqual(fresh.data["token"], old_token)  # the old login was removed
        api = APIClient()
        api.credentials(HTTP_AUTHORIZATION=f"Token {old_token}")
        self.assertEqual(api.get("/api/categories/").status_code, 401)

    def test_a_link_can_be_used_only_once(self):
        self.request_reset()
        uid, token = link_parts(mail.outbox[0])
        self.assertEqual(self.confirm(uid, token).status_code, 200)
        again = self.confirm(uid, token, password="Yet4nother!Pass#2028")
        self.assertEqual(again.status_code, 400)
        self.assertEqual(self.login(NEW_PASSWORD).status_code, 200)  # unchanged

    def test_a_weak_password_is_refused_and_the_link_still_works_afterwards(self):
        self.request_reset()
        uid, token = link_parts(mail.outbox[0])
        weak = self.confirm(uid, token, password="12345678")
        self.assertEqual(weak.status_code, 400)
        self.assertIn("password", weak.data)
        self.assertEqual(self.login(PASSWORD).status_code, 200)  # not changed
        self.assertEqual(self.confirm(uid, token).status_code, 200)

    def test_broken_links_are_rejected(self):
        self.request_reset()
        uid, token = link_parts(mail.outbox[0])
        cases = {
            "wrong token": (uid, "abc-123"),
            "bad uid": ("!!!", token),
            "uid of nobody": (urlsafe_base64_encode(force_bytes(99999)), token),
        }
        for name, (case_uid, case_token) in cases.items():
            response = self.confirm(case_uid, case_token)
            self.assertEqual(response.status_code, 400, name)
            self.assertIn("non_field_errors", response.data, name)
        self.assertEqual(self.login(PASSWORD).status_code, 200)

    def test_a_token_made_for_another_user_cannot_reset_this_password(self):
        other = make_user("70144299")
        token = default_token_generator.make_token(other)
        self.assertEqual(self.confirm(uid_of(self.user), token).status_code, 400)

    def test_a_deactivated_account_cannot_use_an_old_link(self):
        self.request_reset()
        uid, token = link_parts(mail.outbox[0])
        self.user.is_active = False
        self.user.save()
        self.assertEqual(self.confirm(uid, token).status_code, 400)

    @override_settings(PASSWORD_RESET_TIMEOUT=-1)  # every link counts as expired
    def test_an_old_link_is_rejected(self):
        self.request_reset()
        uid, token = link_parts(mail.outbox[0])
        self.assertEqual(self.confirm(uid, token).status_code, 400)

    def test_all_fields_are_required(self):
        response = self.client.post(RESET_CONFIRM_URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.data), {"uid", "token", "password"})


class AuditFixAccountTests(TestCase):
    """Checks added during the backend audit."""

    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    @override_settings(AUTH_THROTTLE_RATE="3/minute")
    def test_login_attempts_are_rate_limited(self):
        make_user()
        client = APIClient()
        codes = [
            client.post("/api/auth/login/", {"email": "70000001@student.uol.edu.pk", "password": "wrong"},
                        format="json").status_code
            for _ in range(4)
        ]
        self.assertEqual(codes, [400, 400, 400, 429])

    def test_new_users_get_a_join_date(self):
        user = make_user()
        self.assertIsNotNone(user.date_joined)

    def test_cors_allows_the_react_app(self):
        response = APIClient().options(
            "/api/auth/login/",
            HTTP_ORIGIN="http://127.0.0.1:3000",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        )
        self.assertEqual(response["Access-Control-Allow-Origin"], "http://127.0.0.1:3000")

    def test_cors_refuses_other_sites(self):
        response = APIClient().options(
            "/api/auth/login/",
            HTTP_ORIGIN="http://evil.example.com",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        )
        self.assertNotIn("Access-Control-Allow-Origin", response)


class StaffUserApiTests(TestCase):
    """The website's Users page: GET /api/users/ and enabling, disabling and roles."""

    def setUp(self):
        from audit.models import AdminActivityLog

        self.Log = AdminActivityLog
        self.boss = make_user("70000090", "Super Admin", is_staff=True, is_superuser=True)
        self.admin = make_user("70000091", "Normal Admin", is_staff=True)
        self.student = make_user("70000001", "Ali Raza", student_id="70000001")
        self.client = APIClient()

    def as_user(self, user):
        self.client.force_authenticate(user)

    def test_staff_see_every_user_with_filters_and_never_a_password(self):
        self.as_user(self.admin)
        response = self.client.get("/api/users/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 3)
        self.assertNotIn("password", response.data["results"][0])
        self.assertEqual([u["email"] for u in self.client.get("/api/users/", {"search": "ali"}).data["results"]],
                         [self.student.email])
        self.assertEqual(self.client.get("/api/users/", {"role": "admin"}).data["count"], 2)
        self.assertEqual(self.client.get("/api/users/", {"status": "disabled"}).data["count"], 0)

    def test_disabling_a_user_logs_them_out_and_blocks_login(self):
        Token.objects.create(user=self.student)
        self.as_user(self.admin)
        response = self.client.post(f"/api/users/{self.student.pk}/deactivate/")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["is_active"])
        self.assertFalse(Token.objects.filter(user=self.student).exists())
        login = APIClient().post(LOGIN_URL, {"email": self.student.email, "password": PASSWORD}, format="json")
        self.assertNotEqual(login.status_code, 200)
        self.assertTrue(self.client.post(f"/api/users/{self.student.pk}/activate/").data["is_active"])
        self.assertEqual(self.Log.objects.filter(action=self.Log.RECORD_CHANGED, target_id=self.student.pk).count(), 2)

    def test_only_a_superuser_changes_roles(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.post(f"/api/users/{self.student.pk}/make-admin/").status_code, 403)
        self.as_user(self.boss)
        response = self.client.post(f"/api/users/{self.student.pk}/make-admin/")
        self.assertEqual(response.data["role"], "admin")
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_staff)
        self.assertEqual(self.client.post(f"/api/users/{self.student.pk}/remove-admin/").data["role"], "user")

    def test_protected_accounts(self):
        self.as_user(self.admin)
        self.assertEqual(self.client.post(f"/api/users/{self.admin.pk}/deactivate/").status_code, 403)  # yourself
        self.assertEqual(self.client.post(f"/api/users/{self.boss.pk}/deactivate/").status_code, 403)  # superuser
        self.as_user(self.boss)
        other_admin = make_user("70000092", "Other Admin", is_staff=True)
        self.assertEqual(self.client.post(f"/api/users/{other_admin.pk}/deactivate/").status_code, 200)
        self.as_user(self.admin)
        self.assertEqual(self.client.post(f"/api/users/{other_admin.pk}/activate/").status_code, 403)  # admin by admin
        self.assertFalse(self.Log.objects.filter(admin=self.admin).exists())

    def test_normal_users_cannot_use_it(self):
        self.as_user(self.student)
        self.assertEqual(self.client.get("/api/users/").status_code, 403)
        self.assertEqual(self.client.post(f"/api/users/{self.admin.pk}/deactivate/").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/users/").status_code, 401)

CHECK_EMAIL_URL = "/api/auth/register/check-email/"
RESET_VALIDATE_URL = "/api/auth/password-reset/validate/"
GOOGLE_URL = "/api/auth/google/"


@override_settings(UNIVERSITY_EMAIL_DOMAIN="student.uol.edu.pk")
class RegisterCheckEmailTests(TestCase):
    """Step 1 of the registration page."""

    def setUp(self):
        self.client = APIClient()
        make_user("70144204")

    def check(self, email):
        return self.client.post(CHECK_EMAIL_URL, {"email": email}, format="json")

    def test_a_free_university_address_is_accepted(self):
        response = self.check(" 70999999@Student.UOL.edu.pk ")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"email": "70999999@student.uol.edu.pk"})
        self.assertEqual(User.objects.count(), 1)  # nothing is created in step 1

    def test_other_domains_and_bad_addresses_are_refused(self):
        for email in ("someone@gmail.com", "not-an-email", ""):
            response = self.check(email)
            self.assertEqual(response.status_code, 400, email)
            self.assertIn("email", response.data)

    def test_an_existing_account_is_refused(self):
        response = self.check("70144204@STUDENT.uol.edu.pk")
        self.assertEqual(response.status_code, 400)
        self.assertIn("already exists", str(response.data["email"][0]))


class PasswordResetLinkTests(TestCase):
    """The reset page checks the link as soon as it opens, and the link works only once."""

    def setUp(self):
        self.client = APIClient()
        self.user = make_user("70144204")
        self.uid = uid_of(self.user)
        self.token = default_token_generator.make_token(self.user)

    def validate(self, uid, token):
        return self.client.post(RESET_VALIDATE_URL, {"uid": uid, "token": token}, format="json")

    def test_a_fresh_link_is_valid_and_a_broken_one_is_not(self):
        self.assertEqual(self.validate(self.uid, self.token).status_code, 200)
        self.assertEqual(self.validate(self.uid, "1-wrongtoken").status_code, 400)
        self.assertEqual(self.validate("bm9wZQ", self.token).status_code, 400)
        other = make_user("70144205")
        self.assertEqual(self.validate(uid_of(other), self.token).status_code, 400)

    def test_the_link_cannot_be_used_twice(self):
        first = self.client.post(
            RESET_CONFIRM_URL, {"uid": self.uid, "token": self.token, "password": NEW_PASSWORD}, format="json"
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(self.validate(self.uid, self.token).status_code, 400)
        again = self.client.post(
            RESET_CONFIRM_URL, {"uid": self.uid, "token": self.token, "password": "Yet-An0ther!2028"},
            format="json",
        )
        self.assertEqual(again.status_code, 400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(NEW_PASSWORD))

    @override_settings(PASSWORD_RESET_TIMEOUT=-1)
    def test_an_expired_link_is_refused(self):
        self.assertEqual(self.validate(self.uid, self.token).status_code, 400)

    @override_settings(PASSWORD_RESET_TIMEOUT=3600, FRONTEND_URL="https://app.example.com")
    def test_the_email_says_how_long_the_link_works(self):
        self.client.post(RESET_URL, {"email": self.user.email}, format="json")
        self.assertIn("works for 1 hour and can be used only once", mail.outbox[0].body)


@override_settings(GOOGLE_CLIENT_ID="test-client.apps.googleusercontent.com",
                   UNIVERSITY_EMAIL_DOMAIN="student.uol.edu.pk")
class GoogleLoginTests(TestCase):
    """
    "Continue with Google". Google's signature check is replaced by a stub here
    (no network in tests); accounts/google.py is the part that calls Google.
    """

    def setUp(self):
        self.client = APIClient()

    def google(self, claims=None, error=None):
        from .google import GoogleTokenError

        target = "accounts.views.verify_google_id_token"
        if error:
            patcher = mock.patch(target, side_effect=GoogleTokenError("bad"))
        else:
            patcher = mock.patch(target, return_value=claims)
        with patcher as verify:
            response = self.client.post(GOOGLE_URL, {"credential": "header.payload.signature"}, format="json")
        return response, verify

    def test_a_new_university_user_gets_an_account_and_a_token(self):
        response, verify = self.google(
            {"email": "70999999@student.uol.edu.pk", "email_verified": True, "name": "Ali Raza"}
        )
        self.assertEqual(response.status_code, 201, response.data)
        verify.assert_called_once_with("header.payload.signature")
        user = User.objects.get(email="70999999@student.uol.edu.pk")
        self.assertEqual(user.full_name, "Ali Raza")
        self.assertFalse(user.has_usable_password())
        self.assertTrue(response.data["created"])
        self.assertEqual(response.data["token"], Token.objects.get(user=user).key)
        self.assertEqual(response.data["user"]["email"], user.email)
        # The token works for the rest of the API.
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {response.data['token']}")
        self.assertEqual(self.client.get("/api/items/mine/").status_code, 200)

    def test_an_existing_user_is_logged_in_and_nothing_is_created(self):
        user = make_user("70144204", "Test Student")
        response, _ = self.google({"email": "70144204@STUDENT.uol.edu.pk", "email_verified": True, "name": "X"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["created"])
        self.assertEqual(response.data["user"]["id"], user.id)
        self.assertEqual(User.objects.count(), 1)
        user.refresh_from_db()
        self.assertEqual(user.full_name, "Test Student")
        self.assertTrue(user.check_password(PASSWORD))  # the password is not touched

    def test_a_non_university_google_account_cannot_create_an_account(self):
        response, _ = self.google({"email": "someone@gmail.com", "email_verified": True, "name": "Someone"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("@student.uol.edu.pk", response.data["detail"])
        self.assertFalse(User.objects.filter(email="someone@gmail.com").exists())

    def test_a_disabled_account_cannot_log_in_with_google(self):
        user = make_user("70144204")
        user.is_active = False
        user.save()
        response, _ = self.google({"email": user.email, "email_verified": True})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Token.objects.filter(user=user).exists())

    def test_an_invalid_google_token_is_refused(self):
        response, _ = self.google(error=True)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    def test_the_credential_is_required(self):
        response = self.client.post(GOOGLE_URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("credential", response.data)

    @override_settings(GOOGLE_CLIENT_ID="")
    def test_google_sign_in_is_off_without_a_client_id(self):
        response = self.client.post(GOOGLE_URL, {"credential": "x"}, format="json")
        self.assertEqual(response.status_code, 503)

    def test_the_real_check_refuses_unverified_emails_and_other_issuers(self):
        from .google import GoogleTokenError, verify_google_id_token

        target = "accounts.google.id_token.verify_oauth2_token"
        for claims in ({"iss": "accounts.google.com", "email": "a@student.uol.edu.pk", "email_verified": False},
                       {"iss": "evil.example.com", "email": "a@student.uol.edu.pk", "email_verified": True}):
            with mock.patch(target, return_value=claims):
                with self.assertRaises(GoogleTokenError):
                    verify_google_id_token("token")
        with mock.patch(target, side_effect=ValueError("Token expired")):
            with self.assertRaises(GoogleTokenError):
                verify_google_id_token("token")
        good = {"iss": "https://accounts.google.com", "email": "a@student.uol.edu.pk", "email_verified": True}
        with mock.patch(target, return_value=good) as verify:
            self.assertEqual(verify_google_id_token("token"), good)
        self.assertEqual(verify.call_args.args[2], "test-client.apps.googleusercontent.com")
