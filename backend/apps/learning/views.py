from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer

from .battles import PuzzleBattleService
from .openings import (
    DEFAULT_OPENINGS_PAGE_SIZE,
    get_opening_detail,
    identify_opening,
    list_openings_library,
    sync_openings_from_external,
)
from .serializers import CreatePuzzleRushRunSerializer, SubmitPuzzleAttemptSerializer
from .services import PuzzleService

puzzle_service = PuzzleService()
battle_service = PuzzleBattleService()


class PuzzleGenerateView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        count = request.data.get("count", 10)
        difficulty = request.data.get("difficulty")
        theme = request.data.get("theme")
        include_games = bool(request.data.get("include_games", True))
        try:
            parsed_count = int(count)
        except (TypeError, ValueError):
            parsed_count = 10
        payload = puzzle_service.generate_puzzles(
            user=requesting_user,
            count=parsed_count,
            difficulty=difficulty,
            theme=theme,
            include_games=include_games,
        )
        return Response(payload, status=status.HTTP_201_CREATED)


class PuzzleListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        difficulty = request.query_params.get("difficulty")
        theme = request.query_params.get("theme")
        payload = puzzle_service.list_puzzles(
            user=requesting_user,
            difficulty=difficulty,
            theme=theme,
        )
        return Response(payload, status=status.HTTP_200_OK)


class DailyPuzzleView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        payload = puzzle_service.get_daily_puzzle(user=requesting_user)
        return Response(payload, status=status.HTTP_200_OK)


class SubmitPuzzleAttemptView(APIView):
    permission_classes = [AllowAny]

    def post(self, request, puzzle_id: int):
        serializer = SubmitPuzzleAttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submitted_moves = serializer.validated_data.get("moves") or [
            serializer.validated_data["uci"]
        ]
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        is_daily = bool(serializer.validated_data.get("is_daily", False))
        result = puzzle_service.submit_attempt(
            puzzle_id=puzzle_id,
            submitted_moves=submitted_moves,
            user=requesting_user,
            is_daily=is_daily,
        )
        return Response(result, status=status.HTTP_200_OK)


class PuzzleHistoryView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request):
        history = puzzle_service.get_user_puzzle_history(request.user)
        return Response(history, status=status.HTTP_200_OK)


class PuzzleRushSummaryView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        mode = request.query_params.get("mode", "5MIN")
        requesting_user = request.user if request.user and request.user.is_authenticated else None
        payload = puzzle_service.get_rush_summary(mode=mode, user=requesting_user)
        return Response(payload, status=status.HTTP_200_OK)


class PuzzleRushRunsView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request):
        serializer = CreatePuzzleRushRunSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = puzzle_service.record_rush_run(
            user=request.user,
            mode=serializer.validated_data["mode"],
            score=serializer.validated_data["score"],
            strikes=serializer.validated_data["strikes"],
        )
        return Response(payload, status=status.HTTP_201_CREATED)


class OpeningsLibraryView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        moves_param = request.query_params.get("moves", "").strip()
        if moves_param:
            move_list = [item.strip() for item in moves_param.split(",") if item.strip()]
            return Response(identify_opening(move_list), status=status.HTTP_200_OK)
        try:
            limit = int(request.query_params.get("limit", DEFAULT_OPENINGS_PAGE_SIZE))
        except (TypeError, ValueError):
            limit = DEFAULT_OPENINGS_PAGE_SIZE
        try:
            offset = int(request.query_params.get("offset", 0))
        except (TypeError, ValueError):
            offset = 0
        library_payload = list_openings_library(
            query=request.query_params.get("query", ""),
            side=request.query_params.get("side", ""),
            level=request.query_params.get("level", ""),
            family=request.query_params.get("family", ""),
            limit=limit,
            offset=offset,
        )
        return Response(
            {
                "current": identify_opening([]),
                **library_payload,
            },
            status=status.HTTP_200_OK,
        )


class OpeningDetailView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, opening_id: str):
        try:
            parsed_id = int(opening_id)
        except ValueError:
            return Response({"detail": "Opening not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(get_opening_detail(parsed_id), status=status.HTTP_200_OK)


class OpeningsSyncView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        result = sync_openings_from_external()
        return Response(result, status=status.HTTP_200_OK)


class PuzzleBattleQueueView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request):
        battle = battle_service.join_queue(request.user)
        return Response(battle, status=status.HTTP_200_OK)

    def delete(self, request):
        cancelled = battle_service.leave_queue(request.user)
        return Response({"cancelled": cancelled}, status=status.HTTP_200_OK)


class PuzzleBattleDetailView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request, battle_id):
        return Response(battle_service.get_battle_state(battle_id, request.user), status=status.HTTP_200_OK)


class PuzzleBattleMoveView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, battle_id):
        serializer = SubmitPuzzleAttemptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submitted_moves = serializer.validated_data.get("moves") or [
            serializer.validated_data["uci"]
        ]
        result = battle_service.submit_move(
            battle_id=battle_id,
            user=request.user,
            submitted_moves=submitted_moves,
        )
        return Response(result, status=status.HTTP_200_OK)


class PuzzleBattleResignView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request, battle_id):
        return Response(
            battle_service.resign_battle(battle_id=battle_id, user=request.user),
            status=status.HTTP_200_OK,
        )
