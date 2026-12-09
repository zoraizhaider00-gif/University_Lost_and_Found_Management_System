from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import ItemPhoto


@receiver(post_delete, sender=ItemPhoto)
def delete_photo_file(sender, instance, **kwargs):
    """Remove the picture from the media folder when its database row is deleted."""
    if instance.image:
        transaction.on_commit(lambda: instance.image.delete(save=False))
