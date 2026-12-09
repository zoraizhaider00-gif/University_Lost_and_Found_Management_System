from django.conf import settings
from rest_framework import serializers


class LimitedImageField(serializers.ImageField):
    """An image field that refuses pictures bigger than MAX_PHOTO_SIZE_MB (settings.py)."""

    default_error_messages = {
        "too_large": "The photo is too large. The maximum size is {max_mb:g} MB.",
    }

    def to_internal_value(self, data):
        # Checked first, so a huge file is refused before it is opened as a picture.
        if getattr(data, "size", 0) > settings.MAX_PHOTO_SIZE_MB * 1024 * 1024:
            self.fail("too_large", max_mb=settings.MAX_PHOTO_SIZE_MB)
        return super().to_internal_value(data)
