from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Claim


@receiver(post_delete, sender=Claim)
def delete_proof_photo_file(sender, instance, **kwargs):
    """Remove the proof photo from the media folder when the claim is deleted."""
    if instance.proof_photo:
        transaction.on_commit(lambda: instance.proof_photo.delete(save=False))
