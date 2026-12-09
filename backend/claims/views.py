from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response

from .models import Claim, ItemReturn, Notification
from .serializers import (
    ClaimSerializer,
    DecisionSerializer,
    ItemReturnSerializer,
    NotificationSerializer,
)
from .services import (
    ClaimError,
    approve_claim,
    complete_return,
    notify_claim_submitted,
    reject_claim,
    start_review,
)


class ClaimFilterSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Claim.STATUS_CHOICES, required=False)


class ClaimViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    """
    Claims on found items.

    create   POST /api/claims/                submit a claim (any logged-in user)
    mine     GET  /api/claims/mine/           the logged-in user's own claims
    retrieve GET  /api/claims/<id>/           one claim (its owner, or staff)
    list     GET  /api/claims/                all claims (staff only; ?status=pending&page=2)
    review   POST /api/claims/<id>/review/    start checking the proof (staff only)
    approve  POST /api/claims/<id>/approve/   verify the claim, close the item (staff only)
    reject   POST /api/claims/<id>/reject/    reject the claim (staff only)
    complete POST /api/claims/<id>/complete/  the item was handed over (staff only)

    review / approve / reject / complete accept an optional {"remarks": "..."}.
    """

    serializer_class = ClaimSerializer
    STAFF_ACTIONS = ("list", "review", "approve", "reject", "complete")

    def get_permissions(self):
        if self.action in self.STAFF_ACTIONS:
            return [IsAdminUser()]
        return [IsAuthenticated()]

    def get_queryset(self):
        claims = Claim.objects.select_related(
            "claimant", "item__category", "item__location", "return_record"
        )
        user = self.request.user
        if self.action == "mine":
            return claims.filter(claimant=user)
        if self.action == "retrieve" and not user.is_staff:
            return claims.filter(claimant=user)
        return claims

    def list(self, request, *args, **kwargs):
        filters = ClaimFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        claims = self.get_queryset()
        if "status" in filters.validated_data:
            claims = claims.filter(status=filters.validated_data["status"])
        page = self.paginate_queryset(claims)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def perform_create(self, serializer):
        try:
            with transaction.atomic():
                claim = serializer.save(claimant=self.request.user)
                notify_claim_submitted(claim)
        except IntegrityError:
            # Two identical requests arrived at the same moment (double click).
            raise ValidationError({"item": ["You have already submitted a claim for this item."]})

    @action(detail=False, methods=["get"])
    def mine(self, request):
        page = self.paginate_queryset(self.get_queryset())
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        return self._decide(start_review)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._decide(approve_claim)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._decide(reject_claim)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._decide(complete_return)

    def _decide(self, decision):
        claim = self.get_object()
        body = DecisionSerializer(data=self.request.data)
        body.is_valid(raise_exception=True)
        try:
            decision(claim, self.request.user, body.validated_data["remarks"].strip())
        except ClaimError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        # Read the claim again so the response shows the saved values.
        return Response(self.get_serializer(self.get_queryset().get(pk=claim.pk)).data)


class ItemReturnViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Return records (staff only).

    list     GET /api/returns/        every return (?status=pending|completed)
    retrieve GET /api/returns/<id>/   one return
    """

    serializer_class = ItemReturnSerializer
    permission_classes = [IsAdminUser]

    def get_queryset(self):
        records = ItemReturn.objects.select_related(
            "item__category", "item__location", "claimant", "verified_by"
        )
        wanted = self.request.query_params.get("status")
        if wanted in (ItemReturn.PENDING, ItemReturn.COMPLETED):
            records = records.filter(status=wanted)
        return records


class NotificationViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """
    The logged-in user's own notifications. Nobody can see another user's.

    list          GET  /api/notifications/                newest first (?unread=true)
    unread_count  GET  /api/notifications/unread-count/   {"unread": 3}
    read          POST /api/notifications/<id>/read/      mark one as read
    read_all      POST /api/notifications/read-all/       mark all as read
    """

    serializer_class = NotificationSerializer

    def get_queryset(self):
        notifications = Notification.objects.filter(user=self.request.user)
        if self.action == "list" and self.request.query_params.get("unread") in ("true", "1"):
            notifications = notifications.filter(is_read=False)
        return notifications

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"unread": self.get_queryset().filter(is_read=False).count()})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notification = self.get_object()
        if not notification.is_read:
            notification.is_read = True
            notification.read_at = timezone.now()
            notification.save(update_fields=["is_read", "read_at"])
        return Response(self.get_serializer(notification).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        updated = self.get_queryset().filter(is_read=False).update(is_read=True, read_at=timezone.now())
        return Response({"marked_read": updated})
