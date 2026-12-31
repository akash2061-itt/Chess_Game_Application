from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer
from apps.games.exceptions import GameDomainError
from apps.games.views import map_domain_error_response

from .serializers import (
    RespondFriendRequestSerializer,
    RespondGameInvitationSerializer,
    SendFriendRequestSerializer,
    SendGameInvitationSerializer,
)
from .services import SocialService

social_service = SocialService()


class PlayerSearchView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        query = request.query_params.get("query", "")
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        players = social_service.search_players(query=query, current_user=requesting_user)
        return Response(players, status=status.HTTP_200_OK)


class PublicPlayerProfileView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, player_id: int):
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        profile = social_service.get_public_profile(player_id=player_id, current_user=requesting_user)
        return Response(profile, status=status.HTTP_200_OK)


class FriendsListView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request):
        payload = social_service.list_friends(request.user)
        return Response(payload, status=status.HTTP_200_OK)


class SendFriendRequestView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request):
        serializer = SendFriendRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = social_service.send_friend_request(
            requester=request.user,
            addressee_id=serializer.validated_data["addressee_id"],
        )
        return Response(payload, status=status.HTTP_201_CREATED)


class RespondFriendRequestView(APIView):
    permission_classes = [IsActivePlayer]

    def patch(self, request, request_id: int):
        serializer = RespondFriendRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = social_service.respond_friend_request(
            user=request.user,
            request_id=request_id,
            action=serializer.validated_data["action"],
        )
        return Response(payload, status=status.HTTP_200_OK)


class RemoveFriendView(APIView):
    permission_classes = [IsActivePlayer]

    def delete(self, request, friend_id: int):
        social_service.remove_friend(user=request.user, friend_user_id=friend_id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class BlockPlayerView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, player_id: int):
        payload = social_service.block_player(user=request.user, target_user_id=player_id)
        return Response(payload, status=status.HTTP_200_OK)


class GameInvitationsListView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request):
        payload = social_service.list_invitations(request.user)
        return Response(payload, status=status.HTTP_200_OK)


class CreateGameInvitationView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, game_id):
        serializer = SendGameInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = social_service.send_game_invitation(
                game_id=game_id,
                sender=request.user,
                recipient_id=serializer.validated_data["recipient_id"],
            )
        except GameDomainError as error:
            return map_domain_error_response(error)
        return Response(payload, status=status.HTTP_201_CREATED)


class RespondGameInvitationView(APIView):
    permission_classes = [IsActivePlayer]

    def patch(self, request, invitation_id: int):
        serializer = RespondGameInvitationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            payload = social_service.respond_game_invitation(
                user=request.user,
                invitation_id=invitation_id,
                action=serializer.validated_data["action"],
            )
        except GameDomainError as error:
            return map_domain_error_response(error)
        return Response(payload, status=status.HTTP_200_OK)
