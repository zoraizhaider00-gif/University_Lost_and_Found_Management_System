"""
User management for staff (the website's Users page).

list        GET  /api/users/                    every account (?search=, ?role=user|admin, ?status=active|disabled)
retrieve    GET  /api/users/<id>/
deactivate  POST /api/users/<id>/deactivate/    the account can no longer log in (its logins end at once)
activate    POST /api/users/<id>/activate/
make_admin  POST /api/users/<id>/make-admin/    superusers only
remove_admin POST /api/users/<id>/remove-admin/ superusers only

Rules: nobody can change their own account here (so an admin cannot lock
themselves out), only a superuser can change roles or disable another admin,
and a superuser account can only be changed in the Django admin panel.
Passwords are never shown or changed here. Every change is written to the
admin activity log.
"""
from django.db import transaction
from django.db.models import Count, Q
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.authtoken.models import Token
from rest_framework.decorators import action
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from rest_framework.routers import SimpleRouter

from audit.models import AdminActivityLog, log_admin_action

from .models import User


class StaffUserSerializer(serializers.ModelSerializer):
    report_count = serializers.IntegerField(read_only=True)
    claim_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id", "full_name", "email", "student_id", "phone_number", "role", "is_active",
            "is_superuser", "date_joined", "last_login", "report_count", "claim_count",
        )
        read_only_fields = fields


class UserFilterSerializer(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True, max_length=100)
    role = serializers.ChoiceField(choices=User.ROLE_CHOICES, required=False)
    status = serializers.ChoiceField(choices=[("active", "Active"), ("disabled", "Disabled")], required=False)


class StaffUserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = StaffUserSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        return User.objects.annotate(
            report_count=Count("items", distinct=True),
            claim_count=Count("claims", distinct=True),
        ).order_by("-date_joined", "-id")

    def list(self, request, *args, **kwargs):
        filters = UserFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data
        users = self.get_queryset()
        for word in data.get("search", "").split():
            users = users.filter(
                Q(full_name__icontains=word) | Q(email__icontains=word) | Q(student_id__icontains=word)
            )
        if "role" in data:
            users = users.filter(role=data["role"])
        if "status" in data:
            users = users.filter(is_active=data["status"] == "active")
        page = self.paginate_queryset(users)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        return self._change(is_active=False, done="Disabled the account of")

    @action(detail=True, methods=["post"])
    def activate(self, request, pk=None):
        return self._change(is_active=True, done="Enabled the account of")

    @action(detail=True, methods=["post"], url_path="make-admin")
    def make_admin(self, request, pk=None):
        return self._change(is_staff=True, done="Made an administrator:", role_change=True)

    @action(detail=True, methods=["post"], url_path="remove-admin")
    def remove_admin(self, request, pk=None):
        return self._change(is_staff=False, done="Removed administrator rights from", role_change=True)

    def _change(self, done, role_change=False, **values):
        target = self.get_object()
        me = self.request.user
        refused = None
        if target.pk == me.pk:
            refused = "You cannot change your own account here."
        elif target.is_superuser:
            refused = "A superuser account can only be changed in the Django admin panel."
        elif role_change and not me.is_superuser:
            refused = "Only a superuser can give or remove administrator rights."
        elif target.is_staff and not me.is_superuser:
            refused = "Only a superuser can disable or enable another administrator."
        if refused:
            return Response({"detail": refused}, status=status.HTTP_403_FORBIDDEN)

        changed = [field for field, value in values.items() if getattr(target, field) != value]
        if changed:
            with transaction.atomic():
                for field in changed:
                    setattr(target, field, values[field])
                target.save(update_fields=changed + ["updated_at"])
                if values.get("is_active") is False:
                    Token.objects.filter(user=target).delete()  # log them out everywhere
                log_admin_action(me, AdminActivityLog.RECORD_CHANGED, f"{done} {target.full_name} ({target.email}).", target)
        return Response(self.get_serializer(self.get_queryset().get(pk=target.pk)).data)


router = SimpleRouter()
router.register("users", StaffUserViewSet, basename="staff-user")
urlpatterns = router.urls
