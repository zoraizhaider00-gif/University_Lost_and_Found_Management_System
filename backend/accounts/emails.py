"""The e-mail sent to users about their account: the password reset link."""
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from claims.notifications import send_logged_email


def _link(path, user, token_generator):
    """A link to a page of the React app. It carries the user id and a one-time token."""
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = token_generator.make_token(user)
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}?uid={uid}&token={token}"


def send_password_reset_email(user):
    link = _link(settings.FRONTEND_RESET_PASSWORD_PATH, user, default_token_generator)
    message = (
        f"Hello {user.full_name},\n\n"
        "We received a request to reset your password. Open this link to choose a new one:\n"
        f"{link}\n\n"
        "If you did not ask for this, you can ignore this e-mail. Your password will not change.\n\n"
        "University Lost and Found"
    )
    return send_logged_email(
        user,
        "Reset your password",
        message,
        logged_message="A password reset link was sent. (The link is not stored.)",
    )
