from django.conf import settings
from django.contrib.auth import authenticate, password_validation
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers

from .models import User, phone_validator, student_id_validator


class UserSerializer(serializers.ModelSerializer):
    """User details sent back to React after login."""

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "is_staff", "role", "student_id", "phone_number", "date_joined")
        read_only_fields = fields


def university_domain():
    return settings.UNIVERSITY_EMAIL_DOMAIN.lower()


def check_new_email(value):
    """The rules for the e-mail address of a new account (used by both registration steps)."""
    value = value.strip().lower()
    domain = university_domain()
    if not value.endswith("@" + domain):
        raise serializers.ValidationError(
            f"Only university email addresses ending with @{domain} can register."
        )
    if User.objects.filter(email__iexact=value).exists():
        raise serializers.ValidationError("An account with this email already exists.")
    return value


class RegisterEmailSerializer(serializers.Serializer):
    """Step 1 of the registration page: is this e-mail address allowed and still free?"""

    email = serializers.EmailField()

    def validate_email(self, value):
        return check_new_email(value)


class RegisterSerializer(serializers.ModelSerializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, style={"input_type": "password"}
    )
    # Both optional. The model's validators check the format.
    student_id = serializers.CharField(
        max_length=30, required=False, allow_blank=True, validators=[student_id_validator]
    )
    phone_number = serializers.CharField(
        max_length=20, required=False, allow_blank=True, validators=[phone_validator]
    )

    class Meta:
        model = User
        fields = ("id", "email", "full_name", "password", "student_id", "phone_number")

    def validate_student_id(self, value):
        value = value.strip().upper()
        if value and User.objects.filter(student_id__iexact=value).exists():
            raise serializers.ValidationError("An account with this student ID already exists.")
        return value

    def validate_phone_number(self, value):
        return value.strip()

    def validate_email(self, value):
        return check_new_email(value)

    def validate(self, attrs):
        # Uses the password rules from AUTH_PASSWORD_VALIDATORS in settings.py.
        candidate = User(email=attrs["email"], full_name=attrs["full_name"])
        try:
            password_validation.validate_password(attrs["password"], candidate)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, style={"input_type": "password"}
    )

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].strip().lower(),
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError("Incorrect email or password.")
        attrs["user"] = user
        return attrs


def user_from_uid(uid):
    """Find the user an e-mail link belongs to. Returns None when the link is broken."""
    try:
        return User.objects.get(pk=urlsafe_base64_decode(uid).decode())
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        return None


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


INVALID_RESET_LINK = (
    "This password reset link is invalid, has expired or has already been used. "
    "Please ask for a new link."
)


def user_for_reset_link(uid, token):
    """
    The user a reset link belongs to, or None when the link cannot be used.

    Django's token generator signs the user id, the current password hash, the
    last login time and a timestamp. So a link stops working when it is older
    than PASSWORD_RESET_TIMEOUT, and also once it has been used (the password
    hash changes), and it cannot be changed to point at another user.
    """
    user = user_from_uid(uid)
    if user is None or not user.is_active or not default_token_generator.check_token(user, token):
        return None
    return user


class PasswordResetLinkSerializer(serializers.Serializer):
    """Is a reset link (uid + token) still usable? Checked when the reset page opens."""

    uid = serializers.CharField()
    token = serializers.CharField()

    def validate(self, attrs):
        user = user_for_reset_link(attrs["uid"], attrs["token"])
        if user is None:
            raise serializers.ValidationError(INVALID_RESET_LINK)
        attrs["user"] = user
        return attrs


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, style={"input_type": "password"}
    )

    def validate(self, attrs):
        user = user_for_reset_link(attrs["uid"], attrs["token"])
        if user is None:
            raise serializers.ValidationError(INVALID_RESET_LINK)
        try:
            password_validation.validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        attrs["user"] = user
        return attrs
