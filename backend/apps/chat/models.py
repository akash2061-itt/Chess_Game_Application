from django.conf import settings
from django.db import models

from config.constants import MAX_CHAT_MESSAGE_LENGTH


class ChatMessage(models.Model):
    class MessageType(models.TextChoices):
        TEXT = "TEXT", "Text"
        REACTION = "REACTION", "Reaction"

    game = models.ForeignKey(
        "games.Game",
        on_delete=models.CASCADE,
        related_name="chat_messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="chat_messages_sent",
    )
    content = models.TextField(max_length=MAX_CHAT_MESSAGE_LENGTH)
    message_type = models.CharField(
        max_length=16,
        choices=MessageType.choices,
        default=MessageType.TEXT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "chat_messages"
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["game", "created_at"], name="idx_chat_game_created"),
        ]

    def __str__(self) -> str:
        return f"ChatMessage #{self.id} in {self.game_id} by {self.sender_id}"
