"""
Where uploaded photos are saved, and under which name.

Every photo gets a random name (for example items/2026/12/3f2a...e9.jpg).
The original file name is not kept, because it can contain private details
(a person's name, a phone model ...), and a random name cannot be guessed,
so nobody can find other people's photos by trying addresses.
"""
import os
import uuid

from django.utils import timezone


def _random_name(folder, filename):
    extension = os.path.splitext(filename)[1].lower()[:10]
    return f"{folder}/{timezone.now():%Y/%m}/{uuid.uuid4().hex}{extension}"


def item_photo_path(instance, filename):
    return _random_name("items", filename)


def claim_photo_path(instance, filename):
    return _random_name("claims", filename)
