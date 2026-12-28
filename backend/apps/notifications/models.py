from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Type(models.TextChoices):
        FRIEND_REQUEST = "FRIEND_REQUEST", "Friend Request"
        FRIEND_ACCEPTED = "FRIEND_ACCEPTED", "Friend Accepted"
        GAME_INVITATION = "GAME_INVITATION", "Game Invitation"
        INVITATION_ACCEPTED = "INVITATION_ACCEPTED", "Invitation Accepted"
        INVITATION_DECLINED = "INVITATION_DECLINED", "Invitation Declined"
        CHAT_MESSAGE = "CHAT_MESSAGE", "Chat Message"
        SYSTEM = "SYSTEM", "System"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    notification_type = models.CharField(
        max_length=32,
        choices=Type.choices,
        default=Type.SYSTEM,
    )
    title = models.CharField(max_length=120)
    message = models.TextField()
    metadata = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["recipient", "is_read"], name="idx_notif_recip_read"),
            models.Index(fields=["created_at"], name="idx_notif_created"),
        ]

    def __str__(self) -> str:
        return f"Notification #{self.id}: {self.notification_type} -> {self.recipient_id}"
