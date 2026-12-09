from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .emails import send_password_reset_email
from .models import User
from .throttles import AuthRateThrottle
from .serializers import (
    EmailSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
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
