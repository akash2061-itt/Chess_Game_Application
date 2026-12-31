import uuid

from django.conf import settings
from django.db import models


class Puzzle(models.Model):
    class Difficulty(models.TextChoices):
        BEGINNER = "BEGINNER", "Beginner"
        INTERMEDIATE = "INTERMEDIATE", "Intermediate"
        ADVANCED = "ADVANCED", "Advanced"

    title = models.CharField(max_length=120, unique=True)
    fen = models.CharField(max_length=128)
    solution_uci = models.JSONField(default=list)
    difficulty = models.CharField(
        max_length=16,
        choices=Difficulty.choices,
        default=Difficulty.BEGINNER,
    )
    theme = models.CharField(max_length=64, default="Tactics")
    hint = models.CharField(max_length=255, blank=True, default="")
    puzzle_date = models.DateField(null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "puzzles"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.title} ({self.difficulty})"


class PuzzleAttempt(models.Model):
    puzzle = models.ForeignKey(
        Puzzle,
        on_delete=models.CASCADE,
        related_name="attempts",
    )
    player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="puzzle_attempts",
    )
    submitted_moves = models.JSONField(default=list)
    is_correct = models.BooleanField(default=False)
    attempted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "puzzle_attempts"
        ordering = ["-attempted_at"]
        indexes = [
            models.Index(fields=["player", "attempted_at"], name="idx_puzzle_att_player_time"),
        ]

    def __str__(self) -> str:
        return f"Attempt #{self.id}: user={self.player_id} puzzle={self.puzzle_id} ({self.is_correct})"


class PuzzleRushRun(models.Model):
    class Mode(models.TextChoices):
        THREE_MIN = "3MIN", "3 min"
        FIVE_MIN = "5MIN", "5 min"
        SURVIVAL = "SURVIVAL", "Survival"

    player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="puzzle_rush_runs",
    )
    mode = models.CharField(max_length=16, choices=Mode.choices, default=Mode.FIVE_MIN)
    score = models.IntegerField(default=0)
    strikes = models.IntegerField(default=0)
    played_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "puzzle_rush_runs"
        ordering = ["-score", "-played_at"]
        indexes = [
            models.Index(fields=["mode", "-score"], name="idx_rush_mode_score"),
            models.Index(fields=["player", "mode", "played_at"], name="idx_rush_player_mode"),
        ]

    def __str__(self) -> str:
        return f"Rush #{self.id}: user={self.player_id} {self.mode} score={self.score}"


class Opening(models.Model):
    eco = models.CharField(max_length=8, db_index=True)
    name = models.CharField(max_length=160)
    pgn = models.CharField(max_length=512)
    moves_key = models.CharField(max_length=512, unique=True)
    moves_uci = models.JSONField(default=list)
    moves_san = models.JSONField(default=list)
    fen = models.CharField(max_length=128)
    ply_count = models.IntegerField(default=0, db_index=True)
    family = models.CharField(max_length=16, db_index=True)
    side = models.CharField(max_length=8, db_index=True)
    level = models.CharField(max_length=16, db_index=True)
    source = models.CharField(max_length=24, default="LICHESS_ECO")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "openings"
        ordering = ["ply_count", "eco", "name"]
        indexes = [
            models.Index(fields=["family", "level", "side"], name="idx_openings_filters"),
        ]

    def __str__(self) -> str:
        return f"{self.eco} - {self.name}"


class PuzzleBattle(models.Model):
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class ResultReason(models.TextChoices):
        NONE = "NONE", "None"
        STRIKES = "STRIKES", "Strikes"
        TIMEOUT = "TIMEOUT", "Timeout"
        FORFEIT = "FORFEIT", "Forfeit"
        DRAW = "DRAW", "Draw"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    player_one = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="puzzle_battles_as_p1",
    )
    player_two = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="puzzle_battles_as_p2",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.WAITING,
        db_index=True,
    )
    puzzle_ids = models.JSONField(default=list)
    duration_seconds = models.IntegerField(default=180)
    max_strikes = models.IntegerField(default=3)
    p1_score = models.IntegerField(default=0)
    p1_strikes = models.IntegerField(default=0)
    p1_index = models.IntegerField(default=0)
    p1_finished = models.BooleanField(default=False)
    p2_score = models.IntegerField(default=0)
    p2_strikes = models.IntegerField(default=0)
    p2_index = models.IntegerField(default=0)
    p2_finished = models.BooleanField(default=False)
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="puzzle_battles_won",
    )
    result_reason = models.CharField(
        max_length=16,
        choices=ResultReason.choices,
        default=ResultReason.NONE,
    )
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "puzzle_battles"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="idx_pbattle_status_created"),
        ]

    def is_participant(self, user_id: int | None) -> bool:
        if user_id is None:
            return False
        return user_id in (self.player_one_id, self.player_two_id)

    def __str__(self) -> str:
        return f"PuzzleBattle {self.id} ({self.status})"
