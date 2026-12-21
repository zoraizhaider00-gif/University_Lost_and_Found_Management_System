from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from .fields import LimitedImageField
from .models import Category, Item, ItemPhoto, Location


class LookupSerializer(serializers.ModelSerializer):
    """
    A category or a location. Normal users get only {id, name}. Staff managing
    the list (details=True) also get the number of reports using it and the dates.
    """

    report_count = serializers.IntegerField(read_only=True)

    def __init__(self, *args, details=False, **kwargs):
        super().__init__(*args, **kwargs)
        if not details:
            for name in ("report_count", "created_at", "updated_at"):
                self.fields.pop(name, None)

    def validate_name(self, value):
        value = " ".join(value.split())  # no extra spaces
        if not value:
            raise serializers.ValidationError("Enter a name.")
        clash = self.Meta.model.objects.filter(name__iexact=value)
        if self.instance is not None:
            clash = clash.exclude(pk=self.instance.pk)
        if clash.exists():
            raise serializers.ValidationError(f"'{value}' already exists.")
        return value


class CategorySerializer(LookupSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "report_count", "created_at", "updated_at")
        read_only_fields = ("created_at", "updated_at")
        # The case-insensitive check in validate_name replaces the default unique check.
        extra_kwargs = {"name": {"validators": []}}


class LocationSerializer(LookupSerializer):
    class Meta:
        model = Location
        fields = ("id", "name", "report_count", "created_at", "updated_at")
        read_only_fields = ("created_at", "updated_at")
        extra_kwargs = {"name": {"validators": []}}


class ItemPhotoSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemPhoto
        fields = ("id", "image")


class ItemSerializer(serializers.ModelSerializer):
    """
    Used to report an item (POST), change it (PUT / PATCH) and to show items (GET).

    Photos:
      * send new photos in "uploaded_photos" (repeat the field for every file)
      * when changing a report, remove photos by sending their ids in "remove_photos"
      * photos are returned in "photos" with their full web address
    """

    category_name = serializers.CharField(source="category.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    photos = ItemPhotoSerializer(many=True, read_only=True)
    title = serializers.CharField(max_length=120, required=False, allow_blank=True)
    description = serializers.CharField(max_length=2000)
    identifying_features = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    uploaded_photos = serializers.ListField(
        child=LimitedImageField(), write_only=True, required=False
    )
    remove_photos = serializers.ListField(
        child=serializers.IntegerField(min_value=1), write_only=True, required=False
    )

    class Meta:
        model = Item
        fields = (
            "id",
            "item_type",
            "title",
            "category",
            "category_name",
            "location",
            "location_name",
            "date",
            "description",
            "identifying_features",
            "status",
            "created_at",
            "updated_at",
            "reporter",
            "photos",
            "uploaded_photos",
            "remove_photos",
        )
        # The user cannot choose these. A new report always starts as "pending".
        read_only_fields = ("status", "created_at", "updated_at", "reporter")

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # The identifying details are private: only the reporter and the admins see them.
        user = getattr(self.context.get("request"), "user", None)
        if not (user and (user.is_staff or user.id == instance.reporter_id)):
            data.pop("identifying_features", None)
        if user and user.is_staff:
            # Staff need to know who sent a report to approve it.
            reporter = instance.reporter
            data["reporter_details"] = {
                "full_name": reporter.full_name,
                "email": reporter.email,
                "student_id": reporter.student_id,
            }
            # The "Mark as Found" e-mail, kept apart from the report's status.
            record = getattr(instance, "found_email", None) if instance.item_type == "lost" else None
            data["found_email"] = record and {
                "status": record.status,
                "attempts": record.attempts,
                "last_attempt_at": record.last_attempt_at,
                "sent_at": record.sent_at,
                "last_error": record.last_error,
            }
        return data

    def validate_item_type(self, value):
        if self.instance is not None and value != self.instance.item_type:
            raise serializers.ValidationError(
                "The type of a report cannot be changed. Delete the report and make a new one."
            )
        return value

    def validate_title(self, value):
        return value.strip()

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("The date cannot be in the future.")
        return value

    def validate(self, attrs):
        new_photos = attrs.get("uploaded_photos", [])
        remove_ids = set(attrs.get("remove_photos", []))
        current_ids = set(self.instance.photos.values_list("id", flat=True)) if self.instance else set()

        unknown = remove_ids - current_ids
        if unknown:
            raise serializers.ValidationError(
                {"remove_photos": [f"Photo {pk} does not belong to this report." for pk in sorted(unknown)]}
            )
        if len(current_ids) - len(remove_ids) + len(new_photos) > settings.MAX_PHOTOS_PER_ITEM:
            raise serializers.ValidationError(
                {"uploaded_photos": [f"A report can have at most {settings.MAX_PHOTOS_PER_ITEM} photos."]}
            )
        return attrs

    def create(self, validated_data):
        photos = validated_data.pop("uploaded_photos", [])
        validated_data.pop("remove_photos", None)
        with transaction.atomic():
            item = Item.objects.create(
                reporter=self.context["request"].user, **validated_data
            )
            for image in photos:
                ItemPhoto.objects.create(item=item, image=image)
        return item

    def update(self, instance, validated_data):
        new_photos = validated_data.pop("uploaded_photos", [])
        remove_ids = validated_data.pop("remove_photos", [])
        with transaction.atomic():
            for field, value in validated_data.items():
                setattr(instance, field, value)
            if instance.status == Item.LISTED:
                # A changed report is checked by an admin again before it is searchable.
                instance.status = Item.PENDING
            instance.save()
            instance.photos.filter(id__in=remove_ids).delete()
            for image in new_photos:
                ItemPhoto.objects.create(item=instance, image=image)
        return instance


class ItemSearchSerializer(serializers.Serializer):
    """
    Checks the search filters sent in the URL, for example
    ?category=1&location=2&date=2026-11-20&keyword=black wallet
    item_type is "lost" when it is not sent (see ItemViewSet.list);
    "all" lists lost and found reports together (the website's Search Items page).
    """

    ALL = "all"

    category = serializers.IntegerField(required=False, min_value=1)
    location = serializers.IntegerField(required=False, min_value=1)
    date = serializers.DateField(required=False)
    item_type = serializers.ChoiceField(
        choices=list(Item.TYPE_CHOICES) + [(ALL, "Lost and found")], required=False
    )
    keyword = serializers.CharField(required=False, allow_blank=True, max_length=100)


class ModerationFilterSerializer(serializers.Serializer):
    """Filters of the staff list GET /api/items/moderation/ (status is "pending" when not sent)."""

    status = serializers.ChoiceField(choices=Item.STATUS_CHOICES, required=False)
    item_type = serializers.ChoiceField(choices=Item.TYPE_CHOICES, required=False)
    keyword = serializers.CharField(required=False, allow_blank=True, max_length=100)
