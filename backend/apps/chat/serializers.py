from rest_framework import serializers

from config.constants import MAX_CHAT_MESSAGE_LENGTH

from .models import ChatMessage


class CreateChatMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=MAX_CHAT_MESSAGE_LENGTH, trim_whitespace=True)
    message_type = serializers.ChoiceField(
        choices=ChatMessage.MessageType.choices,
        default=ChatMessage.MessageType.TEXT,
    )
