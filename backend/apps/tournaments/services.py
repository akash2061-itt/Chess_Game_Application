from datetime import datetime, timedelta
from decimal import Decimal

import chess
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from apps.games.clocks import classify_time_control
from apps.games.models import Game
from config.constants import (
    CHAT_MESSAGE_HISTORY_LIMIT,
    DEFAULT_INCREMENT_SECONDS,
    DEFAULT_INITIAL_SECONDS,
    MAX_CHAT_MESSAGE_LENGTH,
    MILLISECONDS_PER_SECOND,
    TOURNAMENT_DEFAULT_DURATION_MINUTES,
    TOURNAMENT_DEFAULT_MAX_PLAYERS,
    TOURNAMENT_DEFAULT_ROUNDS,
    TOURNAMENT_DRAW_POINTS,
    TOURNAMENT_LOSS_POINTS,
    TOURNAMENT_MIN_PLAYERS,
    TOURNAMENT_WIN_POINTS,
)

from .models import Tournament, TournamentMessage, TournamentPairing, TournamentParticipant, TournamentTrophy
from .pairings import PairingEntry, StandingCandidate, get_pairing_strategy

WIN_POINTS = Decimal(TOURNAMENT_WIN_POINTS)
DRAW_POINTS = Decimal(TOURNAMENT_DRAW_POINTS)
LOSS_POINTS = Decimal(TOURNAMENT_LOSS_POINTS)
STANDINGS_ORDER = ("-score", "-wins", "-seed_rating", "player_id")


def _pair_key(player_a_id: int, player_b_id: int) -> tuple[int, int]:
    return (player_a_id, player_b_id) if player_a_id < player_b_id else (player_b_id, player_a_id)


def _serialize_player(user) -> dict | None:
    if user is None:
        return None
    return {
        "id": user.id,
        "username": user.username,
        "rating": user.rating,
        "ratings": user.get_ratings_map(),
    }


def _compute_ends_at(tournament: Tournament) -> datetime:
    return tournament.starts_at + timedelta(minutes=tournament.duration_minutes)


def _seconds_until_start(starts_at: datetime, now: datetime) -> int:
    return max(0, int((starts_at - now).total_seconds()))


def _seconds_remaining(tournament: Tournament, now: datetime) -> int:
    return max(0, int((_compute_ends_at(tournament) - now).total_seconds()))


def _serialize_tournament(
    tournament: Tournament,
    *,
    participant_count: int = 0,
    is_registered: bool = False,
    now: datetime | None = None,
) -> dict:
    current_time = now or timezone.now()
    ends_at = _compute_ends_at(tournament)
    return {
        "id": tournament.id,
        "name": tournament.name,
        "description": tournament.description,
        "rules": tournament.rules,
        "trophy_name": tournament.trophy_name or f"{tournament.name} Champion",
        "trophy_icon": tournament.trophy_icon or "🏆",
        "created_by_id": tournament.created_by_id,
        "format": tournament.format,
        "status": tournament.status,
        "is_rated": tournament.is_rated,
        "pairing_logic": tournament.pairing_logic,
        "time_control_category": tournament.time_control_category,
        "initial_seconds": tournament.initial_seconds,
        "increment_seconds": tournament.increment_seconds,
        "max_players": tournament.max_players,
        "total_rounds": tournament.total_rounds,
        "current_round": tournament.current_round,
        "duration_minutes": tournament.duration_minutes,
        "starts_at": tournament.starts_at.isoformat(),
        "ends_at": ends_at.isoformat(),
        "seconds_until_start": _seconds_until_start(tournament.starts_at, current_time),
        "seconds_remaining": _seconds_remaining(tournament, current_time),
        "participant_count": participant_count,
        "is_registered": is_registered,
        "winner": _serialize_player(tournament.winner),
    }


def _serialize_standing(entry: TournamentParticipant, rank: int) -> dict:
    return {
        "rank": rank,
        "player": _serialize_player(entry.player),
        "score": float(entry.score),
        "wins": entry.wins,
        "draws": entry.draws,
        "losses": entry.losses,
        "games_played": entry.games_played,
        "bye_count": entry.bye_count,
        "win_streak": entry.win_streak,
        "eliminated": entry.eliminated,
        "seed_rating": entry.seed_rating,
    }


def _serialize_tournament_message(message: TournamentMessage) -> dict:
    return {
        "id": message.id,
        "tournament_id": message.tournament_id,
        "sender_id": message.sender_id,
        "sender_username": message.sender.username,
        "content": message.content,
        "created_at": message.created_at.isoformat(),
    }


def _resolve_pairing_outcome_ids(pairing: TournamentPairing) -> tuple[int | None, int | None]:
    if pairing.result == TournamentPairing.Result.WHITE_WIN:
        return pairing.white_player_id, pairing.black_player_id
    if pairing.result == TournamentPairing.Result.BLACK_WIN:
        return pairing.black_player_id, pairing.white_player_id
    if pairing.result == TournamentPairing.Result.BYE:
        return pairing.white_player_id, None
    return None, None


def _serialize_pairing(pairing: TournamentPairing) -> dict:
    winner_player_id, loser_player_id = _resolve_pairing_outcome_ids(pairing)
    return {
        "id": pairing.id,
        "round_number": pairing.round_number,
        "board_number": pairing.board_number,
        "white_player": _serialize_player(pairing.white_player),
        "black_player": _serialize_player(pairing.black_player),
        "winner_player_id": winner_player_id,
        "loser_player_id": loser_player_id,
        "game_id": str(pairing.game_id) if pairing.game_id else None,
        "result": pairing.result,
        "is_bye": pairing.is_bye,
    }


def serialize_trophy(trophy: TournamentTrophy) -> dict:
    return {
        "id": trophy.id,
        "tournament_id": trophy.tournament_id,
        "tournament_name": trophy.tournament.name,
        "tournament_format": trophy.tournament.format,
        "trophy_name": trophy.trophy_name,
        "trophy_icon": trophy.trophy_icon,
        "awarded_at": trophy.awarded_at.isoformat(),
    }


def _assert_can_manage_tournament(tournament: Tournament, user) -> None:
    if user is None or not user.is_authenticated:
        raise PermissionDenied("Authentication required.")
    if tournament.created_by_id == user.id or getattr(user, "is_admin_role", False):
        return
    raise PermissionDenied("Only the tournament creator or an administrator can perform this action.")


def _award_trophy_if_needed(tournament: Tournament) -> None:
    if tournament.status != Tournament.Status.COMPLETED or tournament.winner_id is None:
        return
    TournamentTrophy.objects.get_or_create(
        tournament=tournament,
        defaults={
            "recipient_id": tournament.winner_id,
            "trophy_name": tournament.trophy_name or f"{tournament.name} Champion",
            "trophy_icon": tournament.trophy_icon or "🏆",
        },
    )


def _group_pairings_by_round(serialized_pairings: list[dict]) -> list[dict]:
    rounds_map: dict[int, list[dict]] = {}
    for pairing in serialized_pairings:
        rounds_map.setdefault(pairing["round_number"], []).append(pairing)
    return [
        {"round_number": round_number, "pairings": round_pairings}
        for round_number, round_pairings in sorted(rounds_map.items())
    ]


class TournamentService:
    def _get_tournament(self, tournament_id: int) -> Tournament:
        try:
            return Tournament.objects.select_related("winner").get(pk=tournament_id)
        except Tournament.DoesNotExist:
            raise NotFound("Tournament not found.")

    def _get_reconciled_tournament(
        self,
        tournament_id: int,
        now: datetime | None = None,
    ) -> tuple[Tournament, datetime]:
        current_time = now or timezone.now()
        tournament = self._get_tournament(tournament_id)
        return self._reconcile_tournament_lifecycle(tournament, current_time), current_time

    def _ordered_standings_queryset(self, tournament: Tournament):
        return tournament.participants.select_related("player").order_by(*STANDINGS_ORDER)

    def _create_pairing_game(
        self,
        tournament: Tournament,
        white_player_id: int,
        black_player_id: int,
        now: datetime,
    ) -> Game:
        initial_ms = tournament.initial_seconds * MILLISECONDS_PER_SECOND
        return Game.objects.create(
            white_player_id=white_player_id,
            black_player_id=black_player_id,
            mode=Game.Mode.ONLINE,
            is_rated=tournament.is_rated,
            status=Game.Status.ACTIVE,
            result=Game.Result.ONGOING,
            termination=Game.Termination.NONE,
            time_control_category=tournament.time_control_category,
            initial_seconds=tournament.initial_seconds,
            increment_seconds=tournament.increment_seconds,
            white_time_remaining_ms=initial_ms,
            black_time_remaining_ms=initial_ms,
            current_fen=chess.STARTING_FEN,
            started_at=now,
            turn_started_at=None,
        )

    def _collect_previous_pairs(self, tournament: Tournament) -> set[tuple[int, int]]:
        return {
            _pair_key(white_id, black_id)
            for white_id, black_id in tournament.pairings.filter(is_bye=False).values_list(
                "white_player_id",
                "black_player_id",
            )
            if black_id is not None
        }

    def _build_candidates(
        self,
        tournament: Tournament,
        active_only: bool = False,
    ) -> list[StandingCandidate]:
        queryset = tournament.participants.all()
        if active_only:
            queryset = queryset.filter(eliminated=False)
        return [
            StandingCandidate(
                player_id=item.player_id,
                score=item.score,
                seed_rating=item.seed_rating,
                bye_count=item.bye_count,
            )
            for item in queryset
        ]

    def _finish_tournament(self, tournament: Tournament, winner_id: int | None) -> Tournament:
        tournament.status = (
            Tournament.Status.COMPLETED if winner_id is not None else Tournament.Status.CANCELLED
        )
        tournament.winner_id = winner_id
        tournament.save(update_fields=["status", "winner", "updated_at"])
        _award_trophy_if_needed(tournament)
        return tournament

    def _reconcile_tournament_lifecycle(
        self,
        tournament: Tournament,
        now: datetime,
    ) -> Tournament:
        ends_at = _compute_ends_at(tournament)
        if tournament.status == Tournament.Status.REGISTRATION and now >= ends_at:
            return self._finish_tournament(tournament, winner_id=None)

        if tournament.status != Tournament.Status.ACTIVE:
            return tournament

        self._sync_completed_linked_games(tournament)
        tournament.refresh_from_db()
        if tournament.status != Tournament.Status.ACTIVE or now < ends_at:
            return tournament

        unfinished_game_ids = list(
            tournament.pairings.filter(
                result=TournamentPairing.Result.PENDING,
                game__isnull=False,
            ).values_list("game_id", flat=True)
        )
        if unfinished_game_ids:
            Game.objects.filter(
                pk__in=unfinished_game_ids,
                status=Game.Status.ACTIVE,
            ).update(
                status=Game.Status.CANCELLED,
                termination=Game.Termination.CANCELLED,
                ended_at=now,
            )
        tournament.pairings.filter(
            result=TournamentPairing.Result.PENDING,
            completed_at__isnull=True,
        ).update(completed_at=now)

        top_participant = (
            tournament.participants.filter(games_played__gt=0).order_by(*STANDINGS_ORDER).first()
        )
        return self._finish_tournament(
            tournament,
            winner_id=top_participant.player_id if top_participant else None,
        )

    def _generate_round_entries(
        self,
        tournament: Tournament,
        round_number: int,
    ) -> list[PairingEntry]:
        strategy = get_pairing_strategy(tournament.format)
        candidates = self._build_candidates(tournament, active_only=strategy.active_only)
        previous_pairs = self._collect_previous_pairs(tournament)
        return strategy.generate_pairings(
            candidates,
            previous_pairs,
            round_number,
            is_random=tournament.pairing_logic == Tournament.PairingLogic.RANDOM,
            seed=f"{tournament.id}:{round_number}",
        )

    def _create_round_pairings(
        self,
        tournament: Tournament,
        round_number: int,
        now: datetime,
    ) -> None:
        entries = self._generate_round_entries(tournament, round_number)
        if not entries:
            return
        for entry in entries:
            if entry.is_bye or entry.black_player_id is None:
                TournamentPairing.objects.create(
                    tournament=tournament,
                    round_number=round_number,
                    board_number=entry.board_number,
                    white_player_id=entry.white_player_id,
                    black_player=None,
                    game=None,
                    result=TournamentPairing.Result.BYE,
                    is_bye=True,
                    completed_at=now,
                )
                bye_participant = TournamentParticipant.objects.get(
                    tournament=tournament,
                    player_id=entry.white_player_id,
                )
                bye_participant.score += WIN_POINTS
                bye_participant.wins += 1
                bye_participant.games_played += 1
                bye_participant.bye_count += 1
                bye_participant.save(update_fields=["score", "wins", "games_played", "bye_count"])
                continue

            game = self._create_pairing_game(
                tournament,
                entry.white_player_id,
                entry.black_player_id,
                now,
            )
            TournamentPairing.objects.create(
                tournament=tournament,
                round_number=round_number,
                board_number=entry.board_number,
                white_player_id=entry.white_player_id,
                black_player_id=entry.black_player_id,
                game=game,
                result=TournamentPairing.Result.PENDING,
                is_bye=False,
            )

        tournament.current_round = round_number
        tournament.save(update_fields=["current_round", "updated_at"])

    def _apply_result_to_participants(
        self,
        tournament: Tournament,
        pairing: TournamentPairing,
        result: str,
    ) -> None:
        white_entry = TournamentParticipant.objects.get(
            tournament=tournament,
            player_id=pairing.white_player_id,
        )
        black_entry = TournamentParticipant.objects.get(
            tournament=tournament,
            player_id=pairing.black_player_id,
        )

        if result == TournamentPairing.Result.WHITE_WIN:
            white_entry.score += WIN_POINTS
            white_entry.wins += 1
            white_entry.win_streak += 1
            black_entry.score += LOSS_POINTS
            black_entry.losses += 1
            black_entry.win_streak = 0
            if tournament.format == Tournament.Format.KNOCKOUT:
                black_entry.eliminated = True
        elif result == TournamentPairing.Result.BLACK_WIN:
            black_entry.score += WIN_POINTS
            black_entry.wins += 1
            black_entry.win_streak += 1
            white_entry.score += LOSS_POINTS
            white_entry.losses += 1
            white_entry.win_streak = 0
            if tournament.format == Tournament.Format.KNOCKOUT:
                white_entry.eliminated = True
        else:
            white_entry.score += DRAW_POINTS
            black_entry.score += DRAW_POINTS
            white_entry.draws += 1
            black_entry.draws += 1
            white_entry.win_streak = 0
            black_entry.win_streak = 0

        white_entry.games_played += 1
        black_entry.games_played += 1
        update_fields = ["score", "wins", "draws", "losses", "games_played", "win_streak", "eliminated"]
        white_entry.save(update_fields=update_fields)
        black_entry.save(update_fields=update_fields)

    def _advance_tournament_if_round_complete(self, tournament: Tournament, now: datetime) -> None:
        has_pending = tournament.pairings.filter(
            round_number=tournament.current_round,
            result=TournamentPairing.Result.PENDING,
        ).exists()
        if has_pending:
            return

        if tournament.format == Tournament.Format.KNOCKOUT:
            survivors = list(tournament.participants.filter(eliminated=False))
            if len(survivors) <= 1:
                self._finish_tournament(
                    tournament,
                    winner_id=survivors[0].player_id if survivors else None,
                )
                return
            self._create_round_pairings(tournament, tournament.current_round + 1, now)
            return

        if tournament.current_round >= tournament.total_rounds:
            top_participant = self._ordered_standings_queryset(tournament).first()
            self._finish_tournament(
                tournament,
                winner_id=top_participant.player_id if top_participant else None,
            )
            return

        self._create_round_pairings(tournament, tournament.current_round + 1, now)

    def _sync_completed_linked_games(self, tournament: Tournament) -> None:
        if tournament.status != Tournament.Status.ACTIVE:
            return
        pending_pairings = list(
            tournament.pairings.filter(
                round_number=tournament.current_round,
                result=TournamentPairing.Result.PENDING,
                game__isnull=False,
            ).select_related("game")
        )
        for pairing in pending_pairings:
            if pairing.game.status == Game.Status.COMPLETED and pairing.game.result in (
                TournamentPairing.Result.WHITE_WIN,
                TournamentPairing.Result.BLACK_WIN,
                TournamentPairing.Result.DRAW,
            ):
                self.record_pairing_result(
                    tournament_id=tournament.id,
                    pairing_id=pairing.id,
                    result=pairing.game.result,
                )

    def create_tournament(
        self,
        *,
        created_by,
        name: str,
        description: str = "",
        rules: str = "",
        trophy_name: str = "",
        trophy_icon: str = "🏆",
        format: str = Tournament.Format.SWISS,
        is_rated: bool = True,
        pairing_logic: str = Tournament.PairingLogic.RATING_BASED,
        initial_seconds: int = DEFAULT_INITIAL_SECONDS,
        increment_seconds: int = DEFAULT_INCREMENT_SECONDS,
        max_players: int = TOURNAMENT_DEFAULT_MAX_PLAYERS,
        total_rounds: int = TOURNAMENT_DEFAULT_ROUNDS,
        duration_minutes: int = TOURNAMENT_DEFAULT_DURATION_MINUTES,
        starts_at: datetime,
    ) -> dict:
        now = timezone.now()
        if starts_at < now - timedelta(minutes=1):
            raise ValidationError("Start time must be in the future.")
        category = classify_time_control(initial_seconds, increment_seconds)
        tournament = Tournament.objects.create(
            name=name.strip(),
            description=description.strip(),
            rules=rules.strip(),
            trophy_name=trophy_name.strip(),
            trophy_icon=(trophy_icon or "🏆").strip()[:16],
            format=format,
            status=Tournament.Status.REGISTRATION,
            is_rated=is_rated,
            pairing_logic=pairing_logic,
            time_control_category=category,
            initial_seconds=initial_seconds,
            increment_seconds=increment_seconds,
            max_players=max_players,
            total_rounds=total_rounds,
            duration_minutes=duration_minutes,
            starts_at=starts_at,
            created_by=created_by,
        )
        return _serialize_tournament(tournament, participant_count=0, is_registered=False, now=now)

    def list_tournaments(self, status_filter: str | None = None, user=None) -> list[dict]:
        now = timezone.now()
        all_tournaments = list(Tournament.objects.select_related("winner"))
        tournaments = []
        for item in all_tournaments:
            item = self._reconcile_tournament_lifecycle(item, now)
            if status_filter and item.status != status_filter.upper():
                continue
            tournaments.append(item)
        tournament_ids = [item.id for item in tournaments]
        counts_by_id = dict(
            TournamentParticipant.objects.filter(tournament_id__in=tournament_ids)
            .values("tournament_id")
            .annotate(total=Count("id"))
            .values_list("tournament_id", "total")
        )
        registered_ids = set()
        if user and user.is_authenticated:
            registered_ids = set(
                TournamentParticipant.objects.filter(
                    tournament_id__in=tournament_ids,
                    player=user,
                ).values_list("tournament_id", flat=True)
            )
        return [
            _serialize_tournament(
                item,
                participant_count=counts_by_id.get(item.id, 0),
                is_registered=item.id in registered_ids,
                now=now,
            )
            for item in tournaments
        ]

    def get_tournament_detail(
        self,
        tournament_id: int,
        user=None,
        now: datetime | None = None,
    ) -> dict:
        tournament, current_time = self._get_reconciled_tournament(tournament_id, now=now)
        participants = list(self._ordered_standings_queryset(tournament))
        is_registered = bool(
            user
            and user.is_authenticated
            and any(item.player_id == user.id for item in participants)
        )
        all_pairings_qs = list(
            tournament.pairings.select_related(
                "white_player",
                "black_player",
            ).order_by("round_number", "board_number")
        )
        serialized_all_pairings = [_serialize_pairing(pairing) for pairing in all_pairings_qs]
        current_pairings = [
            pairing
            for pairing in serialized_all_pairings
            if pairing["round_number"] == tournament.current_round
        ]
        return {
            **_serialize_tournament(
                tournament,
                participant_count=len(participants),
                is_registered=is_registered,
                now=current_time,
            ),
            "standings": [
                _serialize_standing(entry, rank=index + 1)
                for index, entry in enumerate(participants)
            ],
            "current_pairings": current_pairings,
            "all_pairings": serialized_all_pairings,
            "rounds": _group_pairings_by_round(serialized_all_pairings),
        }

    def register_player(
        self,
        tournament_id: int,
        user,
        now: datetime | None = None,
    ) -> dict:
        tournament, current_time = self._get_reconciled_tournament(tournament_id, now=now)
        if tournament.status != Tournament.Status.REGISTRATION:
            raise ValidationError("Registration is closed for this tournament.")
        if current_time >= tournament.starts_at or current_time >= _compute_ends_at(tournament):
            raise ValidationError("Registration closed once the tournament started.")
        if tournament.participants.filter(player=user).exists():
            raise ValidationError("You are already registered for this tournament.")
        if tournament.participants.count() >= tournament.max_players:
            raise ValidationError("This tournament is full.")

        TournamentParticipant.objects.create(
            tournament=tournament,
            player=user,
            seed_rating=user.get_rating_for_category(tournament.time_control_category),
        )
        return self.get_tournament_detail(tournament.id, user=user, now=current_time)

    def unregister_player(self, tournament_id: int, user) -> dict:
        tournament = self._get_tournament(tournament_id)
        if tournament.status != Tournament.Status.REGISTRATION:
            raise ValidationError("Cannot withdraw after the tournament has started.")
        deleted_count, _ = TournamentParticipant.objects.filter(
            tournament=tournament,
            player=user,
        ).delete()
        if deleted_count == 0:
            raise NotFound("You are not registered for this tournament.")
        return self.get_tournament_detail(tournament.id, user=user)

    def start_tournament(
        self,
        tournament_id: int,
        user=None,
        now: datetime | None = None,
    ) -> dict:
        current_time = now or timezone.now()
        with transaction.atomic():
            tournament, _ = self._get_reconciled_tournament(tournament_id, now=current_time)
            if user is not None:
                _assert_can_manage_tournament(tournament, user)
            if tournament.status != Tournament.Status.REGISTRATION:
                raise ValidationError("Tournament cannot be started from its current state.")
            participant_count = tournament.participants.count()
            if participant_count < TOURNAMENT_MIN_PLAYERS:
                raise ValidationError(
                    f"At least {TOURNAMENT_MIN_PLAYERS} players are required to start."
                )

            strategy = get_pairing_strategy(tournament.format)
            tournament.total_rounds = strategy.resolve_total_rounds(
                participant_count,
                tournament.total_rounds,
            )
            tournament.status = Tournament.Status.ACTIVE
            tournament.save(update_fields=["status", "total_rounds", "updated_at"])
            self._create_round_pairings(tournament, 1, current_time)

        return self.get_tournament_detail(tournament.id, now=current_time)

    def record_pairing_result(
        self,
        *,
        tournament_id: int,
        pairing_id: int,
        result: str,
        user=None,
        now: datetime | None = None,
    ) -> dict:
        current_time = now or timezone.now()
        with transaction.atomic():
            tournament = self._get_tournament(tournament_id)
            if user is not None:
                _assert_can_manage_tournament(tournament, user)
            if tournament.status != Tournament.Status.ACTIVE:
                raise ValidationError("Cannot record results for a tournament that is not active.")
            try:
                pairing = TournamentPairing.objects.select_related("game").get(
                    pk=pairing_id,
                    tournament=tournament,
                )
            except TournamentPairing.DoesNotExist:
                raise NotFound("Pairing not found.")

            if pairing.result != TournamentPairing.Result.PENDING:
                return self.get_tournament_detail(tournament.id, now=current_time)

            pairing.result = result
            pairing.completed_at = current_time
            pairing.save(update_fields=["result", "completed_at"])

            if pairing.black_player_id is not None:
                self._apply_result_to_participants(tournament, pairing, result)
            if pairing.game_id and pairing.game.status == Game.Status.ACTIVE:
                winner_id = (
                    pairing.white_player_id
                    if result == TournamentPairing.Result.WHITE_WIN
                    else pairing.black_player_id
                    if result == TournamentPairing.Result.BLACK_WIN
                    else None
                )
                Game.objects.filter(pk=pairing.game_id).update(
                    status=Game.Status.COMPLETED,
                    result=result,
                    winner_id=winner_id,
                    termination=(
                        Game.Termination.DRAW_AGREEMENT
                        if result == TournamentPairing.Result.DRAW
                        else Game.Termination.RESIGNATION
                    ),
                    ended_at=current_time,
                )
                if tournament.is_rated:
                    from apps.ratings.services import RatingService

                    completed_game = Game.objects.get(pk=pairing.game_id)
                    RatingService().apply_game_result(completed_game)

            self._advance_tournament_if_round_complete(tournament, current_time)

        return self.get_tournament_detail(tournament.id, now=current_time)

    def get_standings(self, tournament_id: int) -> list[dict]:
        tournament, _ = self._get_reconciled_tournament(tournament_id)
        participants = list(self._ordered_standings_queryset(tournament))
        return [
            _serialize_standing(entry, rank=index + 1)
            for index, entry in enumerate(participants)
        ]

    def get_current_round(self, tournament_id: int) -> dict:
        tournament, _ = self._get_reconciled_tournament(tournament_id)
        pairings = list(
            tournament.pairings.filter(round_number=tournament.current_round).select_related(
                "white_player",
                "black_player",
            )
        )
        return {
            "tournament_id": tournament.id,
            "current_round": tournament.current_round,
            "total_rounds": tournament.total_rounds,
            "status": tournament.status,
            "pairings": [_serialize_pairing(pairing) for pairing in pairings],
        }

    def list_messages(self, tournament_id: int) -> list[dict]:
        tournament = self._get_tournament(tournament_id)
        messages = (
            TournamentMessage.objects.filter(tournament=tournament)
            .select_related("sender")
            .order_by("created_at", "id")[:CHAT_MESSAGE_HISTORY_LIMIT]
        )
        return [_serialize_tournament_message(message) for message in messages]

    def post_message(self, tournament_id: int, user, content: str) -> dict:
        tournament, _ = self._get_reconciled_tournament(tournament_id)
        if tournament.status in (Tournament.Status.COMPLETED, Tournament.Status.CANCELLED):
            raise ValidationError("Tournament chat is closed.")
        cleaned = str(content or "").strip()
        if not cleaned:
            raise ValidationError("Message cannot be empty.")
        if len(cleaned) > MAX_CHAT_MESSAGE_LENGTH:
            raise ValidationError(f"Message exceeds {MAX_CHAT_MESSAGE_LENGTH} characters.")
        message = TournamentMessage.objects.create(
            tournament=tournament,
            sender=user,
            content=cleaned,
        )
        return _serialize_tournament_message(message)
