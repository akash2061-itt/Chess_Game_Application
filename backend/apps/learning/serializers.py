from rest_framework import serializers

from config.constants import UCI_MAX_LENGTH, UCI_MIN_LENGTH

from .models import PuzzleRushRun


class SubmitPuzzleAttemptSerializer(serializers.Serializer):
    uci = serializers.CharField(
        min_length=UCI_MIN_LENGTH,
        max_length=UCI_MAX_LENGTH,
        required=False,
    )
    moves = serializers.ListField(
        child=serializers.CharField(min_length=UCI_MIN_LENGTH, max_length=UCI_MAX_LENGTH),
        required=False,
    )
    is_daily = serializers.BooleanField(required=False, default=False)

    def validate(self, attrs):
        if not attrs.get("uci") and not attrs.get("moves"):
            raise serializers.ValidationError("Provide either uci or moves.")
        return attrs


class CreatePuzzleRushRunSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=PuzzleRushRun.Mode.choices)
    score = serializers.IntegerField(min_value=0, max_value=500)
    strikes = serializers.IntegerField(min_value=0, max_value=3)
