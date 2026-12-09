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
        value = value.strip().lower()
        domain = settings.UNIVERSITY_EMAIL_DOMAIN.lower()
        if not value.endswith("@" + domain):
            raise serializers.ValidationError(
                f"Only university email addresses ending with @{domain} can register."
            )
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value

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


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    password = serializers.CharField(
        write_only=True, trim_whitespace=False, style={"input_type": "password"}
    )

    def validate(self, attrs):
        user = user_from_uid(attrs["uid"])
        if (
            user is None
            or not user.is_active
            or not default_token_generator.check_token(user, attrs["token"])
        ):
            raise serializers.ValidationError("This password reset link is invalid or has expired.")
        try:
            password_validation.validate_password(attrs["password"], user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": list(exc.messages)})
        attrs["user"] = user
        return attrs
