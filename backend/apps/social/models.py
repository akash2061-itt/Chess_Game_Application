from django.conf import settings
from django.db import models


class Friendship(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        BLOCKED = "BLOCKED", "Blocked"

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="friend_requests_sent",
    )
    addressee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="friend_requests_received",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "friendships"
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["requester", "addressee"],
                name="uniq_friendship_pair",
            ),
            models.CheckConstraint(
                condition=~models.Q(requester=models.F("addressee")),
                name="chk_friendship_no_self",
            ),
        ]
        indexes = [
            models.Index(fields=["requester", "status"], name="idx_friend_req_status"),
            models.Index(fields=["addressee", "status"], name="idx_friend_addr_status"),
        ]

    def __str__(self) -> str:
        return f"Friendship #{self.id}: {self.requester_id} -> {self.addressee_id} ({self.status})"


class GameInvitation(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        CANCELLED = "CANCELLED", "Cancelled"

    game = models.ForeignKey(
        "games.Game",
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="game_invitations_sent",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="game_invitations_received",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    responded_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "game_invitations"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "status"], name="idx_invite_recip_status"),
            models.Index(fields=["game", "status"], name="idx_invite_game_status"),
        ]

    def __str__(self) -> str:
        return f"Invite #{self.id}: {self.sender_id} -> {self.recipient_id} ({self.status})"
