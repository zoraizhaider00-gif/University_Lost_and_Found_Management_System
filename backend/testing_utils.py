"""Small helpers shared by the tests of all apps."""
import datetime
import io
import os

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from items.models import Category, Item, Location

User = get_user_model()

PASSWORD = "Str0ng!Pass#2026"


def days_ago(days):
    return timezone.localdate() - datetime.timedelta(days=days)


def make_image(name="photo.jpg"):
    """A small real JPEG picture (under 1 KB), ready to be uploaded."""
    buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(buffer, format="JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def make_big_image(name="big.png"):
    """A picture of about 30 KB that does not compress (used to test the size limit)."""
    buffer = io.BytesIO()
    Image.frombytes("RGB", (100, 100), os.urandom(100 * 100 * 3)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def make_user(number="70000001", full_name="Test Student", **extra):
    """A normal user who can log in with PASSWORD."""
    return User.objects.create_user(
        email=f"{number}@student.uol.edu.pk",
        full_name=full_name,
        password=PASSWORD,
        **extra,
    )


def make_item(reporter, item_type=Item.FOUND, status=Item.LISTED, category="Wallet",
              location="Library", date=None, description="Black leather wallet"):
    return Item.objects.create(
        reporter=reporter,
        item_type=item_type,
        status=status,
        category=Category.objects.get_or_create(name=category)[0],
        location=Location.objects.get_or_create(name=location)[0],
        date=date or days_ago(3),
        description=description,
    )
