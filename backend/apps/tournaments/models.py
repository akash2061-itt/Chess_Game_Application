from decimal import Decimal

from django.conf import settings
from django.db import models

from config.constants import (
    DEFAULT_INCREMENT_SECONDS,
    DEFAULT_INITIAL_SECONDS,
    TOURNAMENT_DEFAULT_DURATION_MINUTES,
    TOURNAMENT_DEFAULT_MAX_PLAYERS,
    TOURNAMENT_DEFAULT_ROUNDS,
)


class Tournament(models.Model):
    class Format(models.TextChoices):
        ARENA = "ARENA", "Arena"
        SWISS = "SWISS", "Swiss"
        KNOCKOUT = "KNOCKOUT", "Knockout"
        ROUND_ROBIN = "ROUND_ROBIN", "Round Robin"

    class Status(models.TextChoices):
        REGISTRATION = "REGISTRATION", "Registration"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class PairingLogic(models.TextChoices):
        RATING_BASED = "RATING_BASED", "Rating-based"
        RANDOM = "RANDOM", "Random"

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True, default="")
    rules = models.TextField(blank=True, default="")
    trophy_name = models.CharField(max_length=80, blank=True, default="")
    trophy_icon = models.CharField(max_length=16, blank=True, default="🏆")
    format = models.CharField(max_length=16, choices=Format.choices, default=Format.SWISS)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.REGISTRATION,
    )
    is_rated = models.BooleanField(default=True)
    pairing_logic = models.CharField(
        max_length=24,
        choices=PairingLogic.choices,
        default=PairingLogic.RATING_BASED,
    )
    time_control_category = models.CharField(max_length=16, default="RAPID")
    initial_seconds = models.IntegerField(default=DEFAULT_INITIAL_SECONDS)
    increment_seconds = models.IntegerField(default=DEFAULT_INCREMENT_SECONDS)
    max_players = models.IntegerField(default=TOURNAMENT_DEFAULT_MAX_PLAYERS)
    total_rounds = models.IntegerField(default=TOURNAMENT_DEFAULT_ROUNDS)
    current_round = models.IntegerField(default=0)
    duration_minutes = models.IntegerField(default=TOURNAMENT_DEFAULT_DURATION_MINUTES)
    starts_at = models.DateTimeField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tournaments_created",
    )
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tournaments_won",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tournaments"
        ordering = ["-starts_at", "-id"]
        indexes = [
            models.Index(fields=["status", "starts_at"], name="idx_tourn_status_start"),
            models.Index(fields=["format"], name="idx_tourn_format"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.format} - {self.status})"


class TournamentParticipant(models.Model):
    tournament = models.ForeignKey(
        Tournament,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tournament_entries",
    )
    score = models.DecimalField(max_digits=5, decimal_places=1, default=Decimal("0.0"))
    wins = models.IntegerField(default=0)
    draws = models.IntegerField(default=0)
    losses = models.IntegerField(default=0)
    games_played = models.IntegerField(default=0)
    bye_count = models.IntegerField(default=0)
    win_streak = models.IntegerField(default=0)
    eliminated = models.BooleanField(default=False)
    seed_rating = models.IntegerField(default=1200)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tournament_participants"
        ordering = ["-score", "-wins", "-seed_rating", "player_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "player"],
                name="uniq_tournament_participant",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tournament", "-score", "-wins"],
                name="idx_tourn_part_standing",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.player_id} in tournament {self.tournament_id} ({self.score})"


class TournamentPairing(models.Model):
    class Result(models.TextChoices):
        PENDING = "PENDING", "Pending"
        WHITE_WIN = "WHITE_WIN", "White Win"
        BLACK_WIN = "BLACK_WIN", "Black Win"
        DRAW = "DRAW", "Draw"
        BYE = "BYE", "Bye"

    tournament = models.ForeignKey(
        Tournament,
        on_delete=models.CASCADE,
        related_name="pairings",
    )
    round_number = models.IntegerField()
    board_number = models.IntegerField()
    white_player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="+",
    )
    black_player = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
    )
    game = models.ForeignKey(
        "games.Game",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tournament_pairings",
    )
    result = models.CharField(
        max_length=16,
        choices=Result.choices,
        default=Result.PENDING,
    )
    is_bye = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tournament_pairings"
        ordering = ["round_number", "board_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "round_number", "board_number"],
                name="uniq_tournament_round_board",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tournament", "round_number"],
                name="idx_tourn_pair_round",
            ),
        ]

    def __str__(self) -> str:
        return f"T{self.tournament_id} R{self.round_number} B{self.board_number} ({self.result})"


class TournamentMessage(models.Model):
    tournament = models.ForeignKey(
        Tournament,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="tournament_messages",
    )
    content = models.TextField(max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tournament_messages"
        ordering = ["created_at", "id"]
        indexes = [
            models.Index(fields=["tournament", "created_at"], name="idx_tourn_msg_created"),
        ]

    def __str__(self) -> str:
        return f"TournamentMessage #{self.id} in T{self.tournament_id}"


class TournamentTrophy(models.Model):
    tournament = models.OneToOneField(
        Tournament,
        on_delete=models.CASCADE,
        related_name="awarded_trophy",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trophies",
    )
    trophy_name = models.CharField(max_length=80)
    trophy_icon = models.CharField(max_length=16, default="🏆")
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tournament_trophies"
        ordering = ["-awarded_at", "-id"]
        indexes = [
            models.Index(fields=["recipient", "-awarded_at"], name="idx_trophy_recip_time"),
        ]

    def __str__(self) -> str:
        return f"{self.trophy_icon} {self.trophy_name} -> {self.recipient_id}"
