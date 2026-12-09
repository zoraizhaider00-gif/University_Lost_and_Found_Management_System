from rest_framework import serializers, viewsets
from rest_framework.permissions import IsAdminUser
from rest_framework.routers import SimpleRouter

from .models import AdminActivityLog


class AdminActivityLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AdminActivityLog
        fields = ("id", "admin", "admin_email", "action", "description", "target_type", "target_id", "created_at")
        read_only_fields = fields


class AdminActivityLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    The admin activity log (staff only, read-only).

    list     GET /api/activity-logs/        newest first (?action=claim_approved&target_type=claim)
    retrieve GET /api/activity-logs/<id>/
    """

    serializer_class = AdminActivityLogSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        logs = AdminActivityLog.objects.all()
        params = self.request.query_params
        if params.get("action"):
            logs = logs.filter(action=params["action"])
        if params.get("target_type"):
            logs = logs.filter(target_type=params["target_type"])
        return logs


router = SimpleRouter()
router.register("activity-logs", AdminActivityLogViewSet, basename="activity-log")
urlpatterns = router.urls
