from django.conf import settings
from rest_framework import generics, serializers, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import send_password_reset_email
from .google import GoogleTokenError, verify_google_id_token
from .models import User
from .throttles import AuthRateThrottle
from .serializers import (
    EmailSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetLinkSerializer,
    RegisterEmailSerializer,
    RegisterSerializer,
    UserSerializer,
)


class PublicAPIView(APIView):
    """
    Base for the endpoints that need no login.

    No token check is done, so an old token left in the browser cannot block them.
    """

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]


class RegisterView(generics.CreateAPIView):
    """Create a new account. Open to everyone. The user can log in straight away."""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]


class RegisterCheckEmailView(PublicAPIView):
    """
    Step 1 of the registration page: check the e-mail address before the rest
    of the form is shown (university domain, no account with it yet).
    The account itself is created by RegisterView.
    """

    def post(self, request):
        serializer = RegisterEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"email": serializer.validated_data["email"]})


class LoginView(PublicAPIView):
    """
    Check the e-mail and password and return the user's token.

    One step: a correct e-mail and password log the user in at once.
    """

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)
        return Response({"token": token.key, "user": UserSerializer(user).data})


class LogoutView(APIView):
    """Delete the user's token. It cannot be used again; the next login makes a new one."""

    def post(self, request):
        Token.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetRequestView(PublicAPIView):
    """E-mail a password reset link. The answer is the same whether or not the account exists."""

    def post(self, request):
        serializer = EmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].strip()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            send_password_reset_email(user)
        return Response(
            {
                "detail": "If an account with this e-mail address exists, "
                "a password reset link has been sent."
            }
        )


class PasswordResetValidateView(PublicAPIView):
    """Is a reset link still usable? The reset page asks this as soon as it opens."""

    def post(self, request):
        serializer = PasswordResetLinkSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"detail": "The link is valid."})


class PasswordResetConfirmView(PublicAPIView):
    """Set the new password (the page that the link in the e-mail opens calls this)."""

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        user.set_password(serializer.validated_data["password"])
        user.save(update_fields=["password"])
        # Everyone who was logged in with the old password is logged out.
        Token.objects.filter(user=user).delete()
        return Response({"detail": "Your password has been changed. You can now log in."})


class GoogleCredentialSerializer(serializers.Serializer):
    credential = serializers.CharField()


class GoogleLoginView(PublicAPIView):
    """
    "Continue with Google" on the login and registration pages.

    Receives the ID token that Google gave the React app, checks it (see
    google.py) and logs the user in with the same kind of token as LoginView.
      - An existing account with this e-mail address: logged in.
      - No account yet: one is created, but only for a university e-mail
        address (the same rule as normal registration). It has no password;
        the user can set one later with "Forgot Password?".
    """

    def post(self, request):
        if not settings.GOOGLE_CLIENT_ID:
            return Response(
                {"detail": "Google sign-in is not set up on this server yet."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        serializer = GoogleCredentialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            claims = verify_google_id_token(serializer.validated_data["credential"])
        except GoogleTokenError:
            return Response(
                {"detail": "Google sign-in failed. Please try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        email = claims["email"].strip().lower()
        user = User.objects.filter(email__iexact=email).first()
        created = False
        if user is None:
            domain = settings.UNIVERSITY_EMAIL_DOMAIN.lower()
            if not email.endswith("@" + domain):
                return Response(
                    {"detail": f"Only university email addresses ending with @{domain} can create an "
                               f"account. Choose your university Google account."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            full_name = (claims.get("name") or "").strip()[:150] or email.split("@")[0]
            user = User.objects.create_user(email=email, full_name=full_name, password=None)
            created = True
        elif not user.is_active:
            return Response(
                {"detail": "This account has been disabled. Please contact the lost property office."},
                status=status.HTTP_403_FORBIDDEN,
            )

        token, _ = Token.objects.get_or_create(user=user)
        return Response(
            {"token": token.key, "user": UserSerializer(user).data, "created": created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )
