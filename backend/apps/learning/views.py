from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer

from .openings import identify_opening, list_openings_library
from .serializers import SubmitPuzzleAttemptSerializer
from .services import PuzzleService

puzzle_service = PuzzleService()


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
        result = puzzle_service.submit_attempt(
            puzzle_id=puzzle_id,
            submitted_moves=submitted_moves,
            user=requesting_user,
        )
        return Response(result, status=status.HTTP_200_OK)


class PuzzleHistoryView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request):
        history = puzzle_service.get_user_puzzle_history(request.user)
        return Response(history, status=status.HTTP_200_OK)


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
