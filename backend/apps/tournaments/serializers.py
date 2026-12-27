from rest_framework import serializers

from apps.games.serializers import TimeControlInputSerializer
from config.constants import (
    MAX_CHAT_MESSAGE_LENGTH,
    TOURNAMENT_DEFAULT_DURATION_MINUTES,
    TOURNAMENT_DEFAULT_MAX_PLAYERS,
    TOURNAMENT_DEFAULT_ROUNDS,
    TOURNAMENT_MAX_PLAYERS_LIMIT,
    TOURNAMENT_MAX_ROUNDS_LIMIT,
    TOURNAMENT_MIN_PLAYERS,
)

from .models import Tournament, TournamentPairing


class CreateTournamentSerializer(serializers.Serializer):
    name = serializers.CharField(min_length=3, max_length=120)
    description = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    rules = serializers.CharField(max_length=1500, required=False, allow_blank=True, default="")
    trophy_name = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    trophy_icon = serializers.CharField(max_length=16, required=False, allow_blank=True, default="🏆")
    format = serializers.ChoiceField(choices=Tournament.Format.choices, default=Tournament.Format.SWISS)
    is_rated = serializers.BooleanField(default=True)
    pairing_logic = serializers.ChoiceField(
        choices=Tournament.PairingLogic.choices,
        default=Tournament.PairingLogic.RATING_BASED,
    )
    time_control = TimeControlInputSerializer(required=False)
    max_players = serializers.IntegerField(
        min_value=TOURNAMENT_MIN_PLAYERS,
        max_value=TOURNAMENT_MAX_PLAYERS_LIMIT,
        default=TOURNAMENT_DEFAULT_MAX_PLAYERS,
    )
    total_rounds = serializers.IntegerField(
        min_value=1,
        max_value=TOURNAMENT_MAX_ROUNDS_LIMIT,
        default=TOURNAMENT_DEFAULT_ROUNDS,
    )
    duration_minutes = serializers.IntegerField(
        min_value=5,
        max_value=360,
        default=TOURNAMENT_DEFAULT_DURATION_MINUTES,
    )
    starts_at = serializers.DateTimeField()


class RecordPairingResultSerializer(serializers.Serializer):
    result = serializers.ChoiceField(
        choices=[
            TournamentPairing.Result.WHITE_WIN,
            TournamentPairing.Result.BLACK_WIN,
            TournamentPairing.Result.DRAW,
        ]
    )


class CreateTournamentMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=MAX_CHAT_MESSAGE_LENGTH, trim_whitespace=True)
