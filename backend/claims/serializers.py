from django.contrib.auth import get_user_model
from rest_framework import serializers

from items.fields import LimitedImageField
from items.models import Item

from .models import Claim, ItemReturn, Notification


class ClaimantSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = ("id", "email", "full_name", "student_id")
        read_only_fields = fields


class ItemSummarySerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = Item
        fields = ("id", "item_type", "title", "category_name", "location_name", "date", "status")
        read_only_fields = fields


class ReturnSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemReturn
        fields = ("id", "status", "return_date", "remarks")
        read_only_fields = fields


class ClaimSerializer(serializers.ModelSerializer):
    """
    Used to submit a claim (POST, multipart because of the photo) and to show claims.
    Send: item (id), proof (text), proof_photo (image file).
    """

    claimant = ClaimantSerializer(read_only=True)
    item_details = ItemSummarySerializer(source="item", read_only=True)
    return_record = serializers.SerializerMethodField()
    proof = serializers.CharField(max_length=2000)
    proof_photo = LimitedImageField()

    class Meta:
        model = Claim
        fields = (
            "id",
            "item",
            "item_details",
            "claimant",
            "proof",
            "proof_photo",
            "status",
            "admin_remarks",
            "created_at",
            "updated_at",
            "reviewed_at",
            "return_record",
        )
        read_only_fields = ("status", "admin_remarks", "created_at", "updated_at", "reviewed_at")

    def get_return_record(self, claim):
        record = getattr(claim, "return_record", None)
        return ReturnSummarySerializer(record).data if record else None

    def validate_item(self, item):
        if item.item_type != Item.FOUND or item.status != Item.LISTED:
            raise serializers.ValidationError("You can only claim a listed found item.")
        return item

    def validate(self, attrs):
        user = self.context["request"].user
        if attrs["item"].reporter_id == user.id:
            raise serializers.ValidationError(
                {"item": "This is your own report, so you cannot claim it."}
            )
        if Claim.objects.filter(item=attrs["item"], claimant=user).exists():
            raise serializers.ValidationError(
                {"item": "You have already submitted a claim for this item."}
            )
        return attrs


class DecisionSerializer(serializers.Serializer):
    """The optional note an admin can add when changing a claim."""

    remarks = serializers.CharField(max_length=1000, required=False, allow_blank=True, default="")


class ItemReturnSerializer(serializers.ModelSerializer):
    item_details = ItemSummarySerializer(source="item", read_only=True)
    claimant = ClaimantSerializer(read_only=True)
    verified_by_email = serializers.EmailField(source="verified_by.email", read_only=True, default=None)

    class Meta:
        model = ItemReturn
        fields = (
            "id", "claim", "item", "item_details", "claimant", "verified_by_email",
            "status", "return_date", "remarks", "created_at", "updated_at",
        )
        read_only_fields = fields


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = (
            "id", "notification_type", "title", "message", "item", "claim",
            "is_read", "read_at", "created_at",
        )
        read_only_fields = fields
