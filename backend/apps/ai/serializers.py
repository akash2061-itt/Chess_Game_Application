from rest_framework import serializers

from apps.games.serializers import TimeControlInputSerializer
from config.constants import (
    AI_DIFFICULTY_INTERMEDIATE,
    MAX_FEN_LENGTH,
    PROMOTION_CHAR_LENGTH,
    SQUARE_NAME_LENGTH,
    UCI_MAX_LENGTH,
    UCI_MIN_LENGTH,
)

from .models import AIGame


class CreateAIGameSerializer(serializers.Serializer):
    difficulty = serializers.ChoiceField(
        choices=AIGame.Difficulty.choices,
        default=AI_DIFFICULTY_INTERMEDIATE,
    )
    player_color = serializers.ChoiceField(
        choices=AIGame.PlayerColor.choices,
        default=AIGame.PlayerColor.WHITE,
    )
    coach_mode = serializers.BooleanField(default=False)
    time_control = TimeControlInputSerializer(required=False)


class AIMoveSerializer(serializers.Serializer):
    uci = serializers.CharField(
        min_length=UCI_MIN_LENGTH,
        max_length=UCI_MAX_LENGTH,
        required=False,
    )
    from_square = serializers.CharField(
        min_length=SQUARE_NAME_LENGTH,
        max_length=SQUARE_NAME_LENGTH,
        required=False,
    )
    to_square = serializers.CharField(
        min_length=SQUARE_NAME_LENGTH,
        max_length=SQUARE_NAME_LENGTH,
        required=False,
    )
    promotion = serializers.CharField(
        min_length=PROMOTION_CHAR_LENGTH,
        max_length=PROMOTION_CHAR_LENGTH,
        required=False,
        allow_blank=True,
    )


class GuestAIMoveSerializer(serializers.Serializer):
    fen = serializers.CharField(max_length=MAX_FEN_LENGTH)
    uci = serializers.CharField(min_length=UCI_MIN_LENGTH, max_length=UCI_MAX_LENGTH)
    difficulty = serializers.ChoiceField(choices=AIGame.Difficulty.choices)
    player_color = serializers.ChoiceField(
        choices=AIGame.PlayerColor.choices,
        default=AIGame.PlayerColor.WHITE,
    )
    coach_mode = serializers.BooleanField(default=False)
    move_history_uci = serializers.ListField(
        child=serializers.CharField(min_length=UCI_MIN_LENGTH, max_length=UCI_MAX_LENGTH),
        required=False,
        default=list,
    )


class AnalyzePositionSerializer(serializers.Serializer):
    fen = serializers.CharField(max_length=MAX_FEN_LENGTH)
