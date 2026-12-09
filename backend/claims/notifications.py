"""Creates notifications for users and, for some of them, sends an e-mail too."""
import logging

from django.core.mail import send_mail

from .models import Notification

logger = logging.getLogger(__name__)


def notify(user, notification_type, title, message, *, item=None, claim=None,
           email=False, email_message=None):
    """
    Save a notification for the user (shown in the website) and, when
    ``email`` is True, also e-mail it.

    ``email_message`` is the text of the e-mail when it must differ from what
    is stored, for example when the e-mail contains a private link that must
    not be saved in the database.

    If the e-mail cannot be sent (for example the internet is down) the problem
    is written to the log and the notification is kept with email_sent = False.
    """
    notification = Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title,
        message=message,
        item=item,
        claim=claim,
    )
    if email:
        try:
            send_mail(title, email_message or message, None, [user.email])
        except Exception:
            logger.exception("Could not send the e-mail '%s' to user #%s", title, user.pk)
            return notification
        notification.email_sent = True
        notification.save(update_fields=["email_sent"])
    return notification


def send_logged_email(user, subject, message, logged_message=None):
    """
    E-mail the user about their account and keep a notification of it.

    ``logged_message`` is what is saved in the table (the e-mail itself may
    contain a private link, which is not stored). Returns True when the e-mail
    was sent.
    """
    notification = notify(
        user,
        Notification.ACCOUNT,
        subject,
        logged_message or message,
        email=True,
        email_message=message,
    )
    return notification.email_sent
