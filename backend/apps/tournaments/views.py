from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer
from config.constants import DEFAULT_INCREMENT_SECONDS, DEFAULT_INITIAL_SECONDS

from .serializers import (
    CreateTournamentMessageSerializer,
    CreateTournamentSerializer,
    RecordPairingResultSerializer,
)
from .services import TournamentService

tournament_service = TournamentService()


class TournamentListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsActivePlayer()]
        return [AllowAny()]

    def get(self, request):
        status_filter = request.query_params.get("status")
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        payload = tournament_service.list_tournaments(
            status_filter=status_filter,
            user=requesting_user,
        )
        return Response(payload, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = CreateTournamentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        time_control = serializer.validated_data.get("time_control") or {}
        payload = tournament_service.create_tournament(
            created_by=request.user,
            name=serializer.validated_data["name"],
            description=serializer.validated_data["description"],
            rules=serializer.validated_data["rules"],
            trophy_name=serializer.validated_data["trophy_name"],
            trophy_icon=serializer.validated_data["trophy_icon"],
            format=serializer.validated_data["format"],
            is_rated=serializer.validated_data["is_rated"],
            pairing_logic=serializer.validated_data["pairing_logic"],
            initial_seconds=time_control.get("initial_seconds", DEFAULT_INITIAL_SECONDS),
            increment_seconds=time_control.get("increment_seconds", DEFAULT_INCREMENT_SECONDS),
            max_players=serializer.validated_data["max_players"],
            total_rounds=serializer.validated_data["total_rounds"],
            duration_minutes=serializer.validated_data["duration_minutes"],
            starts_at=serializer.validated_data["starts_at"],
        )
        return Response(payload, status=status.HTTP_201_CREATED)


class TournamentDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, tournament_id: int):
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        payload = tournament_service.get_tournament_detail(
            tournament_id=tournament_id,
            user=requesting_user,
        )
        return Response(payload, status=status.HTTP_200_OK)


class TournamentRegisterView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, tournament_id: int):
        payload = tournament_service.register_player(tournament_id=tournament_id, user=request.user)
        return Response(payload, status=status.HTTP_200_OK)

    def delete(self, request, tournament_id: int):
        payload = tournament_service.unregister_player(
            tournament_id=tournament_id,
            user=request.user,
        )
        return Response(payload, status=status.HTTP_200_OK)


class TournamentStartView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, tournament_id: int):
        payload = tournament_service.start_tournament(
            tournament_id=tournament_id,
            user=request.user,
        )
        return Response(payload, status=status.HTTP_200_OK)


class TournamentStandingsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, tournament_id: int):
        payload = tournament_service.get_standings(tournament_id=tournament_id)
        return Response(payload, status=status.HTTP_200_OK)


class TournamentCurrentRoundView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, tournament_id: int):
        payload = tournament_service.get_current_round(tournament_id=tournament_id)
        return Response(payload, status=status.HTTP_200_OK)


class TournamentPairingResultView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, tournament_id: int, pairing_id: int):
        serializer = RecordPairingResultSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = tournament_service.record_pairing_result(
            tournament_id=tournament_id,
            pairing_id=pairing_id,
            result=serializer.validated_data["result"],
            user=request.user,
        )
        return Response(payload, status=status.HTTP_200_OK)


class TournamentMessagesView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsActivePlayer()]
        return [AllowAny()]

    def get(self, request, tournament_id: int):
        return Response(
            tournament_service.list_messages(tournament_id),
            status=status.HTTP_200_OK,
        )

    def post(self, request, tournament_id: int):
        serializer = CreateTournamentMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = tournament_service.post_message(
            tournament_id=tournament_id,
            user=request.user,
            content=serializer.validated_data["content"],
        )
        return Response(payload, status=status.HTTP_201_CREATED)
