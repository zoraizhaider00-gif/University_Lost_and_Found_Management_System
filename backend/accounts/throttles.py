from django.conf import settings
from rest_framework.throttling import SimpleRateThrottle


class AuthRateThrottle(SimpleRateThrottle):
    """
    Limits how often one computer (IP address) can call a login / register /
    password endpoint, for example 20 times a minute. This slows down password
    guessing and stops someone from flooding a person's inbox with e-mails.

    Every view counts separately (login attempts do not use up the register limit).
    The limit is AUTH_THROTTLE_RATE in settings.py (set it in .env).
    An empty value switches the limit off.
    """

    def get_rate(self):
        return settings.AUTH_THROTTLE_RATE or None

    def get_cache_key(self, request, view):
        scope = getattr(view, "throttle_scope", view.__class__.__name__)
        return f"throttle_auth_{scope}_{self.get_ident(request)}"
