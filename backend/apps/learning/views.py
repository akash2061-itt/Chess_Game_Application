from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer

from .openings import identify_opening, list_openings_library
from .serializers import CreatePuzzleRushRunSerializer, SubmitPuzzleAttemptSerializer
from .services import PuzzleService

puzzle_service = PuzzleService()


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
        return Response(
            {
                "current": identify_opening([]),
                "openings": list_openings_library(),
            },
            status=status.HTTP_200_OK,
        )
