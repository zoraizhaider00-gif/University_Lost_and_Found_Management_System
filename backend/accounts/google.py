"""
"Continue with Google": checking the ID token that Google gives the React app.

How it works:
  1. The login or registration page shows Google's own sign-in button
     (Google Identity Services). The user chooses their Google account.
  2. Google gives the page an ID token: a JWT signed by Google that says who the
     user is (e-mail, name, whether the e-mail is verified) and for which app
     (the "aud" field = our Client ID).
  3. The page sends the token to POST /api/auth/google/.
  4. Here the signature, expiry, issuer and audience are checked with Google's
     public keys (google-auth library). Only then is the e-mail trusted.

No Google password or secret ever reaches this server, so only the Client ID
needs to be configured (GOOGLE_CLIENT_ID in .env).
"""
from django.conf import settings
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleTokenError(Exception):
    """The ID token cannot be trusted (bad signature, expired, wrong app, unverified e-mail...)."""


def verify_google_id_token(token):
    """
    Check a Google ID token and return its claims (a dict with "email", "name", ...).

    Raises GoogleTokenError when the token is not valid for this app.
    """
    try:
        claims = id_token.verify_oauth2_token(
            token, google_requests.Request(), settings.GOOGLE_CLIENT_ID
        )
    except ValueError as exc:  # bad signature, expired, wrong audience, malformed
        raise GoogleTokenError(str(exc)) from exc
    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise GoogleTokenError("The token was not issued by Google.")
    if not claims.get("email") or not claims.get("email_verified"):
        raise GoogleTokenError("Google has not verified this e-mail address.")
    return claims
