from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from audit.admin import LoggedModelAdmin

from .models import User


class UserAddForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email", "full_name")


class UserEditForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(LoggedModelAdmin, DjangoUserAdmin):
    """
    Manage users in the Django admin panel (the login is the e-mail).

    Tick "Staff status" to make someone an administrator; the role column
    follows automatically. A user who has reports or claims cannot be deleted
    (the history is kept): untick "Active" to disable the account instead.
    Every change made here is written to the admin activity log.
    """

    add_form = UserAddForm
    form = UserEditForm
    ordering = ("email",)
    list_display = (
        "email", "full_name", "role", "student_id", "is_active", "date_joined",
    )
    list_filter = ("role", "is_active", "date_joined")
    readonly_fields = ("role", "date_joined", "updated_at", "last_login")
    search_fields = ("email", "full_name", "student_id")
    filter_horizontal = ("groups", "user_permissions")

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("full_name", "student_id", "phone_number")}),
        (
            "Role and status",
            {
                "fields": (
                    "role", "is_staff", "is_active", "is_superuser",
                    "groups", "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("date_joined", "updated_at", "last_login")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "full_name", "password1", "password2")}),
    )
