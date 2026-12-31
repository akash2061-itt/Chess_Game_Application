from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer
from apps.games.exceptions import GameDomainError
from apps.games.views import map_domain_error_response

from .serializers import CreateChatMessageSerializer
from .services import ChatService

chat_service = ChatService()


class GameMessagesView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request, game_id):
        try:
            messages = chat_service.list_messages(game_id=game_id, user=request.user)
        except GameDomainError as error:
            return map_domain_error_response(error)
        return Response(messages, status=status.HTTP_200_OK)

    def post(self, request, game_id):
        serializer = CreateChatMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = chat_service.send_message(
                game_id=game_id,
                user=request.user,
                content=serializer.validated_data["content"],
                message_type=serializer.validated_data["message_type"],
                broadcast=True,
            )
        except GameDomainError as error:
            return map_domain_error_response(error)
        return Response(payload, status=status.HTTP_201_CREATED)
