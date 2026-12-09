from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    """Creates users that log in with their e-mail address."""

    use_in_migrations = True

    def create_user(self, email, full_name, password=None, **extra_fields):
        if not email:
            raise ValueError("The email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, full_name=full_name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self.create_user(email, full_name, password, **extra_fields)


student_id_validator = RegexValidator(
    r"^[A-Za-z0-9-]{3,30}$",
    "Use 3 to 30 letters, digits or dashes (for example 70123456 or FA22-BSCS-001).",
)
phone_validator = RegexValidator(
    r"^\+?[0-9][0-9 -]{6,18}[0-9]$",
    "Enter a phone number with 8 to 20 digits, for example +92 300 1234567.",
)


class User(AbstractBaseUser, PermissionsMixin):
    """
    A person who uses the system (table "users"). The e-mail address is used to log in.

    Django adds the password (stored only as a salted PBKDF2 hash, never as plain
    text), "last login" and the permission fields for us.

    Role:  "admin" users can enter the admin panel and use the staff-only API
           endpoints; "user" is every normal student or staff member.
           "is_staff" is the switch Django itself uses. "role" always mirrors it
           (save() keeps them in step and a CHECK constraint guards the table).

    Account status: "is_active" (False = the account is disabled and cannot
           log in). A new account can log in as soon as it is registered.
    """

    ROLE_USER = "user"
    ROLE_ADMIN = "admin"
    ROLE_CHOICES = [(ROLE_USER, "User"), (ROLE_ADMIN, "Administrator")]

    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=150)
    # Optional: the university ID number and a contact number.
    student_id = models.CharField(
        "student / university ID", max_length=30, unique=True, null=True, blank=True,
        validators=[student_id_validator],
    )
    phone_number = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_USER, editable=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "users"
        indexes = [models.Index(fields=["role"], name="users_role_idx")]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(role="admin", is_staff=True) | models.Q(role="user", is_staff=False)
                ),
                name="users_role_matches_is_staff",
            ),
        ]

    def save(self, *args, **kwargs):
        self.role = self.ROLE_ADMIN if self.is_staff else self.ROLE_USER
        # An empty ID is stored as NULL, so many users can leave it empty.
        if not self.student_id:
            self.student_id = None
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "is_staff" in update_fields:
            kwargs["update_fields"] = set(update_fields) | {"role"}
        super().save(*args, **kwargs)

    @property
    def account_status(self):
        return "active" if self.is_active else "disabled"

    def __str__(self):
        return self.email
