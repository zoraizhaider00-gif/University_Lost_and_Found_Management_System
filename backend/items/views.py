from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import APIException
from rest_framework.response import Response

from audit.models import AdminActivityLog, log_admin_action

from .found_email import FoundActionRefused, mark_found, retry_found_email
from .models import Category, FoundEmail, Item, Location
from .moderation import moderate
from .serializers import (
    CategorySerializer,
    ItemSearchSerializer,
    ItemSerializer,
    LocationSerializer,
    ModerationFilterSerializer,
)


class ReportLocked(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = (
        "This report can no longer be changed or deleted, "
        "because it is closed, marked as found, or someone has already claimed it."
    )
    default_code = "report_locked"


class IsReporter(permissions.BasePermission):
    """Only the person who made the report can change or delete it."""

    def has_object_permission(self, request, view, obj):
        return obj.reporter_id == request.user.id


class LookupViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    A drop-down list (categories or locations).

    list     GET    /api/<list>/              every logged-in user (for the drop-downs).
                                              Staff can add ?details=true for the number of reports.
    create   POST   /api/<list>/              staff: add {"name": "..."}
    update   PATCH  /api/<list>/<id>/         staff: rename
    destroy  DELETE /api/<list>/<id>/         staff: delete (refused while reports use it)

    Every change is written to the admin activity log, as in the admin panel.
    """

    pagination_class = None
    noun = ""  # "category" or "location", used in messages

    def get_permissions(self):
        if self.action == "list":
            return [permissions.IsAuthenticated()]
        return [permissions.IsAdminUser()]

    def wants_details(self):
        return self.request.user.is_staff and self.request.query_params.get("details") in ("true", "1")

    def get_queryset(self):
        rows = self.queryset.all()
        if self.action != "list" or self.wants_details():
            # Counting drops the model's default order, so sort A to Z again.
            rows = rows.annotate(report_count=Count("items")).order_by("name")
        return rows

    def get_serializer(self, *args, **kwargs):
        kwargs["details"] = self.action != "list" or self.wants_details()
        return super().get_serializer(*args, **kwargs)

    def perform_create(self, serializer):
        obj = serializer.save()
        obj.report_count = 0
        log_admin_action(self.request.user, AdminActivityLog.RECORD_CREATED, f"Created {self.noun} '{obj}'.", obj)

    def perform_update(self, serializer):
        old_name = serializer.instance.name
        obj = serializer.save()
        log_admin_action(
            self.request.user, AdminActivityLog.RECORD_CHANGED,
            f"Renamed {self.noun} '{old_name}' to '{obj}'.", obj,
        )

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        if obj.report_count:
            return Response(
                {"detail": f"'{obj}' is used by {obj.report_count} report(s), so it cannot be deleted. Rename it instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            with transaction.atomic():
                log_admin_action(request.user, AdminActivityLog.RECORD_DELETED, f"Deleted {self.noun} '{obj}'.", obj)
                obj.delete()
        except ProtectedError:  # a report was added at the same moment
            return Response(
                {"detail": f"'{obj}' is used by a report, so it cannot be deleted. Rename it instead."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class CategoryViewSet(LookupViewSet):
    """/api/categories/ - the category drop-down list (see LookupViewSet)."""

    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    noun = "category"


class LocationViewSet(LookupViewSet):
    """/api/locations/ - the location drop-down list (see LookupViewSet)."""

    queryset = Location.objects.all()
    serializer_class = LocationSerializer
    noun = "location"


class ItemViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """
    Lost and found reports.

    list     GET    /api/items/        search approved (listed) LOST reports
                    GET    /api/items/?item_type=found   approved FOUND reports
                    GET    /api/items/?item_type=all     both (the website's Search Items page)
                    (filters: category, location, date, keyword; ?page=2)
    create   POST   /api/items/        report a lost or found item
    retrieve GET    /api/items/<id>/   one item
    update   PUT / PATCH /api/items/<id>/   change your own report
    destroy  DELETE /api/items/<id>/   delete your own report
    mine     GET    /api/items/mine/   your own reports, with their status

    Staff only (the website's Approve Reports page; the admin panel does the same):
    moderation GET  /api/items/moderation/?status=pending   every report with that status
                    (pending is the default; also listed or closed; item_type and keyword filters)
    approve    POST /api/items/<id>/approve/   pending -> listed (searchable)
    unlist     POST /api/items/<id>/unlist/    listed  -> pending (hidden from the search)
    close      POST /api/items/<id>/close/     pending, listed or found -> closed (rejects a report)
    mark_found POST /api/items/<id>/mark_found/   an approved lost report -> found, and its
                    reporter is e-mailed that the item is at the Administration Office
    retry_email POST /api/items/<id>/retry_email/  send that e-mail again if it failed
                    (the report's status does not change; see found_email.py)
    """

    serializer_class = ItemSerializer
    STAFF_ACTIONS = ("moderation", "approve", "unlist", "close", "mark_found", "retry_email")

    def get_permissions(self):
        if self.action in self.STAFF_ACTIONS:
            return [permissions.IsAdminUser()]
        if self.action in ("update", "partial_update", "destroy"):
            return [permissions.IsAuthenticated(), IsReporter()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        items = Item.objects.select_related("category", "location", "reporter", "found_email").prefetch_related("photos")
        user = self.request.user
        if self.action == "list":
            # Only items approved by the admin can be searched.
            return items.filter(status=Item.LISTED)
        if self.action == "mine":
            return items.filter(reporter=user)
        # One item: a listed item can be opened by anyone logged in.
        # Other items only by the person who reported them (or by staff).
        if user.is_staff:
            return items
        return items.filter(Q(status=Item.LISTED) | Q(reporter=user))

    def list(self, request, *args, **kwargs):
        filters = ItemSearchSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data

        items = self.get_queryset()
        if "category" in data:
            items = items.filter(category_id=data["category"])
        if "location" in data:
            items = items.filter(location_id=data["location"])
        if "date" in data:
            items = items.filter(date=data["date"])
        # Without item_type the list holds lost reports only (kept for older
        # clients). The website's Search Items page sends item_type=all, or
        # "lost" / "found" when the user picks one type.
        item_type = data.get("item_type", Item.LOST)
        if item_type != ItemSearchSerializer.ALL:
            items = items.filter(item_type=item_type)
        # Every word of the keyword must appear in the item name, the description,
        # the category name or the location name (capital letters do not matter).
        for word in data.get("keyword", "").split():
            items = items.filter(
                Q(title__icontains=word)
                | Q(description__icontains=word)
                | Q(category__name__icontains=word)
                | Q(location__name__icontains=word)
            )
        return self.paginated_response(items)

    @action(detail=False, methods=["get"])
    def mine(self, request):
        return self.paginated_response(self.get_queryset())

    # --- staff: approving and moderating reports --------------------------------

    @action(detail=False, methods=["get"])
    def moderation(self, request):
        filters = ModerationFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        data = filters.validated_data
        items = self.get_queryset().filter(status=data.get("status", Item.PENDING))
        if "item_type" in data:
            items = items.filter(item_type=data["item_type"])
        for word in data.get("keyword", "").split():
            items = items.filter(
                Q(title__icontains=word)
                | Q(description__icontains=word)
                | Q(reporter__full_name__icontains=word)
                | Q(reporter__email__icontains=word)
            )
        if data.get("status", Item.PENDING) == Item.PENDING:
            items = items.order_by("created_at")  # the oldest waiting report first
        return self.paginated_response(items)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        return self._moderate("approve", "Only a report that is waiting for approval can be approved.")

    @action(detail=True, methods=["post"])
    def unlist(self, request, pk=None):
        return self._moderate("unlist", "Only a listed report can be hidden from the search.")

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        return self._moderate("close", "This report is already closed.")

    # --- staff: Mark as Found and Retry Email ---------------------------------------

    @action(detail=True, methods=["post"])
    def mark_found(self, request, pk=None):
        item = self.get_object()  # 404 for a report that does not exist
        try:
            record = mark_found(request.user, item.pk)
        except FoundActionRefused as refused:
            return Response({"detail": str(refused)}, status=status.HTTP_400_BAD_REQUEST)
        if record.status == FoundEmail.SENT:
            message = "Item successfully marked as Found. Email notification has been sent to the original reporter."
        else:
            message = ("Item marked as Found, but the email notification could not be sent. "
                       "You can retry sending the email.")
        return self._found_response(item, message)

    @action(detail=True, methods=["post"])
    def retry_email(self, request, pk=None):
        item = self.get_object()
        try:
            record = retry_found_email(request.user, item.pk)
        except FoundActionRefused as refused:
            return Response({"detail": str(refused)}, status=status.HTTP_400_BAD_REQUEST)
        if record.status == FoundEmail.SENT:
            message = "Email notification successfully sent to the original reporter."
        else:
            message = "Email notification could not be sent. Please try again later."
        return self._found_response(item, message)

    def _found_response(self, item, message):
        data = self.get_serializer(self.get_queryset().get(pk=item.pk)).data
        return Response({"message": message, "item": data})

    def _moderate(self, name, refused):
        item = self.get_object()
        if moderate(self.request.user, Item.objects.filter(pk=item.pk), name) == 0:
            return Response({"detail": refused}, status=status.HTTP_400_BAD_REQUEST)
        return Response(self.get_serializer(self.get_queryset().get(pk=item.pk)).data)

    def paginated_response(self, items):
        page = self.paginate_queryset(items)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    # --- changing and deleting your own report --------------------------------

    def update(self, request, *args, **kwargs):
        with transaction.atomic():
            self.ensure_not_locked(self.get_object())
            return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        with transaction.atomic():
            self.ensure_not_locked(self.get_object())
            return super().destroy(request, *args, **kwargs)

    def ensure_not_locked(self, item):
        """A closed or found report, or a report that has claims, can no longer be changed or deleted."""
        # Locking the row stops a claim being added at the same moment.
        item = Item.objects.select_for_update().get(pk=item.pk)
        if item.status in (Item.CLOSED, Item.MARKED_FOUND) or item.claims.exists():
            raise ReportLocked()
