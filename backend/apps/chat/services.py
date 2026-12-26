from rest_framework.exceptions import ValidationError

from apps.games.broadcaster import broadcast_game_event
from apps.games.exceptions import GamePermissionError, InvalidGameStateError
from apps.games.models import Game
from apps.games.services import GameService
from config.constants import (
    CHAT_MESSAGE_HISTORY_LIMIT,
    MAX_CHAT_MESSAGE_LENGTH,
    QUICK_CHAT_REACTIONS,
    WS_OUTBOUND_EVENTS,
)

from .models import ChatMessage


def serialize_chat_message(message: ChatMessage) -> dict:
    return {
        "id": message.id,
        "game_id": str(message.game_id),
        "sender_id": message.sender_id,
        "sender_username": message.sender.username,
        "content": message.content,
        "message_type": message.message_type,
        "created_at": message.created_at.isoformat(),
    }


class ChatService:
    def __init__(self, game_service: GameService | None = None):
        self.game_service = game_service or GameService()

    def list_messages(self, *, game_id, user) -> list[dict]:
        game = self.game_service.get_game_by_id(game_id)
        if not game.is_participant(user.id):
            raise GamePermissionError()
        messages = (
            ChatMessage.objects.filter(game=game)
            .select_related("sender")
            .order_by("created_at", "id")[:CHAT_MESSAGE_HISTORY_LIMIT]
        )
        return [serialize_chat_message(message) for message in messages]

    def send_message(
        self,
        *,
        game_id,
        user,
        content: str,
        message_type: str = ChatMessage.MessageType.TEXT,
        broadcast: bool = False,
    ) -> dict:
        game, _ = self.game_service.get_game_for_participant(game_id, user)
        if game.status == Game.Status.COMPLETED:
            raise InvalidGameStateError("Chat is closed because the game is over.")
        cleaned_content = str(content or "").strip()
        if not cleaned_content:
            raise ValidationError("Chat message cannot be empty.")
        if len(cleaned_content) > MAX_CHAT_MESSAGE_LENGTH:
            raise ValidationError(
                f"Chat message exceeds {MAX_CHAT_MESSAGE_LENGTH} characters."
            )
        if message_type == ChatMessage.MessageType.REACTION and cleaned_content not in QUICK_CHAT_REACTIONS:
            raise ValidationError("Unsupported quick reaction.")
        if message_type not in (ChatMessage.MessageType.TEXT, ChatMessage.MessageType.REACTION):
            raise ValidationError("Unsupported chat message type.")

        message = ChatMessage.objects.create(
            game=game,
            sender=user,
            content=cleaned_content,
            message_type=message_type,
        )
        payload = serialize_chat_message(message)
        if broadcast:
            broadcast_game_event(str(game.id), WS_OUTBOUND_EVENTS["CHAT"], payload)
        return payload
