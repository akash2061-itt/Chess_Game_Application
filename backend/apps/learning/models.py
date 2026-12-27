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
