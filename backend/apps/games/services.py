import secrets
from datetime import datetime, timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from config.constants import (
    ACTIVE_AI_GAME_TIMEOUT_MINUTES,
    DEFAULT_INCREMENT_SECONDS,
    DEFAULT_INITIAL_SECONDS,
    DEFAULT_RECONNECT_TIMEOUT_SECONDS,
    MAX_ROOM_CODE_GENERATION_ATTEMPTS,
    MILLISECONDS_PER_SECOND,
    ROOM_CODE_ALPHABET,
    ROOM_CODE_LENGTH,
    WAITING_ROOM_TIMEOUT_MINUTES,
)

from .clocks import (
    ClockSnapshot,
    apply_increment,
    classify_time_control,
    compute_clock_snapshot,
    has_disconnect_expired,
)
from .engine import (
    COLOR_BLACK,
    COLOR_WHITE,
    OUTCOME_BLACK_WIN,
    OUTCOME_DRAW,
    OUTCOME_ONGOING,
    OUTCOME_WHITE_WIN,
    ChessRulesEngine,
    IChessEngine,
)
from .exceptions import (
    GameNotFoundError,
    GamePermissionError,
    InvalidGameStateError,
    InvalidMoveError,
    StaleMoveError,
)
from .models import FavoriteGame, Game, Move
from .serializers import DRAW_ACTION_ACCEPT, DRAW_ACTION_DECLINE, DRAW_ACTION_OFFER


def get_reconnect_timeout_seconds() -> int:
    return getattr(settings, "RECONNECT_TIMEOUT_SECONDS", DEFAULT_RECONNECT_TIMEOUT_SECONDS)


def _generate_candidate_room_code() -> str:
    return "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(ROOM_CODE_LENGTH))


def _serialize_player(user) -> dict | None:
    if user is None:
        return None
    return {
        "id": user.id,
        "username": user.username,
        "rating": user.rating,
        "ratings": user.get_ratings_map(),
    }


def _serialize_move(move: Move) -> dict:
    return {
        "move_number": move.move_number,
        "color": move.color,
        "uci": move.uci,
        "notation": move.notation,
        "fen_after": move.fen_after,
        "time_remaining_ms": move.time_remaining_ms,
        "created_at": move.created_at.isoformat(),
    }


class GameService:
    def __init__(self, chess_engine: IChessEngine | None = None):
        self.chess_engine = chess_engine or ChessRulesEngine()

    def _get_game_or_raise(self, game_id) -> Game:
        try:
            return Game.objects.select_related(
                "white_player",
                "black_player",
                "winner",
            ).get(pk=game_id)
        except (Game.DoesNotExist, ValueError):
            raise GameNotFoundError()

    def get_game_by_id(self, game_id) -> Game:
        return self._get_game_or_raise(game_id)

    def _calculate_duration_seconds(self, game: Game) -> int | None:
        if not game.started_at or not game.ended_at:
            return None
        return max(0, int((game.ended_at - game.started_at).total_seconds()))

    def _resolve_personal_result(self, game: Game, user_id: int) -> str:
        if game.result == Game.Result.DRAW:
            return "DRAW"
        if game.winner_id == user_id:
            return "WIN"
        return "LOSS"

    def _assert_participant(self, game: Game, user_id: int | None) -> None:
        if not game.is_participant(user_id):
            raise GamePermissionError()

    def _compute_active_clock_snapshot(
        self,
        game: Game,
        current_time: datetime,
    ) -> tuple[str, ClockSnapshot]:
        active_turn = self.chess_engine.get_turn(game.current_fen)
        clock_snapshot = compute_clock_snapshot(
            white_remaining_ms=game.white_time_remaining_ms,
            black_remaining_ms=game.black_time_remaining_ms,
            active_turn=active_turn,
            turn_started_at=game.turn_started_at,
            current_time=current_time,
            is_active=game.status == Game.Status.ACTIVE,
        )
        return active_turn, clock_snapshot

    def _outcome_when_color_loses(self, game: Game, losing_color: str) -> tuple[str, int | None]:
        if losing_color == COLOR_WHITE:
            return Game.Result.BLACK_WIN, game.black_player_id
        return Game.Result.WHITE_WIN, game.white_player_id

    def _determine_winner_id(self, game: Game, outcome: str) -> int | None:
        if outcome == OUTCOME_WHITE_WIN:
            return game.white_player_id
        if outcome == OUTCOME_BLACK_WIN:
            return game.black_player_id
        return None

    def _resolve_candidate_uci(
        self,
        uci_move: str | None,
        from_square: str | None,
        to_square: str | None,
        promotion: str | None,
    ) -> str:
        if uci_move:
            return uci_move
        if not from_square or not to_square:
            raise InvalidMoveError("Provide either uci or from_square and to_square.")
        return self.chess_engine.build_move_uci(from_square, to_square, promotion)

    def _compute_post_move_clocks(
        self,
        game: Game,
        player_color: str,
        clock_snapshot: ClockSnapshot,
        game_is_ongoing: bool,
    ) -> tuple[int, int, int]:
        updated_white_ms = clock_snapshot.white_time_remaining_ms
        updated_black_ms = clock_snapshot.black_time_remaining_ms
        if game_is_ongoing:
            if player_color == COLOR_WHITE:
                updated_white_ms = apply_increment(updated_white_ms, game.increment_seconds)
            else:
                updated_black_ms = apply_increment(updated_black_ms, game.increment_seconds)
        mover_remaining_ms = updated_white_ms if player_color == COLOR_WHITE else updated_black_ms
        return updated_white_ms, updated_black_ms, mover_remaining_ms

    def _build_pgn_for_game(self, game: Game, outcome: str) -> str:
        move_history_uci = list(game.moves.order_by("move_number").values_list("uci", flat=True))
        white_name = game.white_player.username if game.white_player else "White"
        black_name = game.black_player.username if game.black_player else "Black"
        event_date = (game.started_at or game.created_at or timezone.now()).strftime("%Y.%m.%d")
        return self.chess_engine.build_pgn(
            move_history_uci=move_history_uci,
            white_name=white_name,
            black_name=black_name,
            outcome=outcome,
            date_str=event_date,
        )

    def _persist_pgn(self, game: Game, outcome: str) -> Game:
        game.pgn = self._build_pgn_for_game(game, outcome)
        game.save(update_fields=["pgn"])
        return game

    def _apply_ratings_if_rated(self, game: Game) -> Game:
        if not game.is_rated or game.ratings_applied or game.status != Game.Status.COMPLETED:
            return game
        from apps.ratings.services import RatingService

        RatingService().apply_game_result(game)
        return self._get_game_or_raise(game.pk)

    def _complete_game_post_processing(self, game: Game, outcome: str) -> Game:
        game_with_pgn = self._persist_pgn(game, outcome)
        return self._apply_ratings_if_rated(game_with_pgn)

    def _finalize_game(
        self,
        game: Game,
        *,
        result: str,
        termination: str,
        winner_id: int | None,
        ended_at: datetime,
        white_time_remaining_ms: int | None = None,
        black_time_remaining_ms: int | None = None,
    ) -> Game:
        update_values = {
            "status": Game.Status.COMPLETED,
            "result": result,
            "termination": termination,
            "winner_id": winner_id,
            "draw_offered_by": None,
            "turn_started_at": None,
            "ended_at": ended_at,
            "updated_at": ended_at,
        }
        if white_time_remaining_ms is not None:
            update_values["white_time_remaining_ms"] = white_time_remaining_ms
        if black_time_remaining_ms is not None:
            update_values["black_time_remaining_ms"] = black_time_remaining_ms

        rows_updated = Game.objects.filter(
            pk=game.pk,
            status=Game.Status.ACTIVE,
        ).update(**update_values)

        if rows_updated != 1:
            return self._get_game_or_raise(game.pk)

        return self._complete_game_post_processing(self._get_game_or_raise(game.pk), result)

    def _check_disconnect_forfeit(self, game: Game, current_time: datetime) -> Game | None:
        timeout_seconds = get_reconnect_timeout_seconds()
        white_expired = has_disconnect_expired(game.white_disconnected_at, current_time, timeout_seconds)
        black_expired = has_disconnect_expired(game.black_disconnected_at, current_time, timeout_seconds)
        if not white_expired and not black_expired:
            return None

        if white_expired and black_expired:
            result, winner_id = Game.Result.DRAW, None
        elif white_expired:
            result, winner_id = self._outcome_when_color_loses(game, COLOR_WHITE)
        else:
            result, winner_id = self._outcome_when_color_loses(game, COLOR_BLACK)

        return self._finalize_game(
            game,
            result=result,
            termination=Game.Termination.ABANDONMENT,
            winner_id=winner_id,
            ended_at=current_time,
        )

    def _offer_draw(self, game: Game, user) -> Game:
        if game.draw_offered_by_id == user.id:
            raise InvalidGameStateError("You already have a pending draw offer.")
        game.draw_offered_by = user
        game.save(update_fields=["draw_offered_by", "updated_at"])
        return self._get_game_or_raise(game.pk)

    def _decline_draw(self, game: Game, user) -> Game:
        if game.draw_offered_by_id is None or game.draw_offered_by_id == user.id:
            raise InvalidGameStateError("No opponent draw offer to decline.")
        game.draw_offered_by = None
        game.save(update_fields=["draw_offered_by", "updated_at"])
        return self._get_game_or_raise(game.pk)

    def _accept_draw(self, game: Game, user, current_time: datetime) -> Game:
        if game.draw_offered_by_id is None or game.draw_offered_by_id == user.id:
            raise InvalidGameStateError("No opponent draw offer to accept.")
        _, clock_snapshot = self._compute_active_clock_snapshot(game, current_time)
        return self._finalize_game(
            game,
            result=OUTCOME_DRAW,
            termination=Game.Termination.DRAW_AGREEMENT,
            winner_id=None,
            ended_at=current_time,
            white_time_remaining_ms=clock_snapshot.white_time_remaining_ms,
            black_time_remaining_ms=clock_snapshot.black_time_remaining_ms,
        )

    def create_game(
        self,
        *,
        creator,
        game_mode: str = Game.Mode.PRIVATE,
        initial_seconds: int = DEFAULT_INITIAL_SECONDS,
        increment_seconds: int = DEFAULT_INCREMENT_SECONDS,
        is_rated: bool | None = None,
    ) -> Game:
        category = classify_time_control(initial_seconds, increment_seconds)
        initial_ms = initial_seconds * MILLISECONDS_PER_SECOND
        starting_fen = self.chess_engine.starting_fen()
        resolved_is_rated = (game_mode == Game.Mode.ONLINE) if is_rated is None else bool(is_rated)

        for _ in range(MAX_ROOM_CODE_GENERATION_ATTEMPTS):
            room_code = _generate_candidate_room_code() if game_mode == Game.Mode.PRIVATE else None
            try:
                with transaction.atomic():
                    created_game = Game.objects.create(
                        white_player=creator,
                        mode=game_mode,
                        is_rated=resolved_is_rated,
                        status=Game.Status.WAITING,
                        result=Game.Result.ONGOING,
                        termination=Game.Termination.NONE,
                        room_code=room_code,
                        time_control_category=category,
                        initial_seconds=initial_seconds,
                        increment_seconds=increment_seconds,
                        white_time_remaining_ms=initial_ms,
                        black_time_remaining_ms=initial_ms,
                        current_fen=starting_fen,
                    )
                return self._get_game_or_raise(created_game.pk)
            except IntegrityError:
                continue

        raise InvalidGameStateError("Unable to generate a unique room code. Please retry.")

    def join_game_by_code(
        self,
        *,
        joining_user,
        room_code: str,
        current_time: datetime | None = None,
    ) -> Game:
        now = current_time or timezone.now()
        normalized_code = room_code.strip().upper()
        try:
            game = Game.objects.select_related("white_player", "black_player").get(
                room_code=normalized_code
            )
        except Game.DoesNotExist:
            raise GameNotFoundError("No room found for that room code.")

        if game.status != Game.Status.WAITING or game.black_player_id is not None:
            raise InvalidGameStateError("This room is no longer available to join.")

        waiting_cutoff = now - timedelta(minutes=WAITING_ROOM_TIMEOUT_MINUTES)
        if game.updated_at < waiting_cutoff:
            game.delete()
            raise GameNotFoundError("This room has expired.")

        if game.white_player_id == joining_user.id:
            raise InvalidGameStateError("You cannot join your own room.")

        with transaction.atomic():
            rows_updated = Game.objects.filter(
                pk=game.pk,
                status=Game.Status.WAITING,
                black_player__isnull=True,
            ).update(
                black_player=joining_user,
                status=Game.Status.ACTIVE,
                started_at=now,
                turn_started_at=now,
                updated_at=now,
            )

        if rows_updated != 1:
            raise InvalidGameStateError("This room has already been filled.")

        return self._get_game_or_raise(game.pk)

    def check_game_timeouts(
        self,
        game_id,
        current_time: datetime | None = None,
    ) -> tuple[Game, bool]:
        now = current_time or timezone.now()
        game = self._get_game_or_raise(game_id)
        if game.status != Game.Status.ACTIVE:
            return game, False

        forfeited_game = self._check_disconnect_forfeit(game, now)
        if forfeited_game is not None:
            return forfeited_game, True

        _, clock_snapshot = self._compute_active_clock_snapshot(game, now)
        if clock_snapshot.flagged_color is None:
            return game, False

        result, winner_id = self._outcome_when_color_loses(game, clock_snapshot.flagged_color)
        timed_out_game = self._finalize_game(
            game,
            result=result,
            termination=Game.Termination.TIMEOUT,
            winner_id=winner_id,
            ended_at=now,
            white_time_remaining_ms=clock_snapshot.white_time_remaining_ms,
            black_time_remaining_ms=clock_snapshot.black_time_remaining_ms,
        )
        return timed_out_game, True

    def get_game_for_participant(
        self,
        game_id,
        user,
        current_time: datetime | None = None,
    ) -> tuple[Game, bool]:
        game = self._get_game_or_raise(game_id)
        self._assert_participant(game, user.id)
        return self.check_game_timeouts(game.pk, current_time=current_time)

    def cleanup_stale_games(self, current_time: datetime | None = None) -> int:
        now = current_time or timezone.now()
        waiting_cutoff = now - timedelta(minutes=WAITING_ROOM_TIMEOUT_MINUTES)
        ai_cutoff = now - timedelta(minutes=ACTIVE_AI_GAME_TIMEOUT_MINUTES)

        deleted_waiting, _ = Game.objects.filter(
            status=Game.Status.WAITING,
            updated_at__lt=waiting_cutoff,
        ).delete()
        deleted_ai, _ = Game.objects.filter(
            mode=Game.Mode.AI,
            status=Game.Status.ACTIVE,
            updated_at__lt=ai_cutoff,
        ).delete()
        return deleted_waiting + deleted_ai

    def list_active_games_for_user(
        self,
        user,
        current_time: datetime | None = None,
    ) -> list[Game]:
        now = current_time or timezone.now()
        self.cleanup_stale_games(current_time=now)
        candidates = list(
            Game.objects.filter(
                Q(white_player=user) | Q(black_player=user),
                status__in=(Game.Status.WAITING, Game.Status.ACTIVE),
            )
            .select_related("white_player", "black_player", "winner")
            .order_by("-updated_at")
        )
        active_games = []
        for game in candidates:
            if game.status == Game.Status.ACTIVE and game.mode != Game.Mode.AI:
                updated_game, did_timeout = self.check_game_timeouts(game.pk, current_time=now)
                if did_timeout:
                    continue
                active_games.append(updated_game)
                continue
            active_games.append(game)
        return active_games

    def make_move(
        self,
        *,
        game_id,
        user,
        uci_move: str | None = None,
        from_square: str | None = None,
        to_square: str | None = None,
        promotion: str | None = None,
        expected_move_number: int | None = None,
        current_time: datetime | None = None,
    ) -> Game:
        now = current_time or timezone.now()
        game = self._get_game_or_raise(game_id)
        self._assert_participant(game, user.id)

        game, did_timeout = self.check_game_timeouts(game.pk, current_time=now)
        if did_timeout:
            raise InvalidGameStateError("Game ended due to timeout or abandonment.")

        if game.status != Game.Status.ACTIVE:
            raise InvalidGameStateError("Moves can only be played in an active game.")

        if expected_move_number is not None and game.move_count != expected_move_number:
            raise StaleMoveError()

        active_turn, clock_snapshot = self._compute_active_clock_snapshot(game, now)
        player_color = game.get_player_color(user.id)
        if player_color != active_turn:
            raise InvalidMoveError("It is not your turn.")

        candidate_uci = self._resolve_candidate_uci(uci_move, from_square, to_square, promotion)
        move_history_uci = list(game.moves.order_by("move_number").values_list("uci", flat=True))
        evaluation = self.chess_engine.apply_move(game.current_fen, candidate_uci, move_history_uci)

        game_is_ongoing = evaluation.outcome == OUTCOME_ONGOING
        updated_white_ms, updated_black_ms, mover_remaining_ms = self._compute_post_move_clocks(
            game,
            player_color,
            clock_snapshot,
            game_is_ongoing,
        )
        previous_move_count = game.move_count
        next_move_number = previous_move_count + 1

        with transaction.atomic():
            rows_updated = Game.objects.filter(
                pk=game.pk,
                status=Game.Status.ACTIVE,
                move_count=previous_move_count,
            ).update(
                current_fen=evaluation.fen_after,
                move_count=next_move_number,
                last_move_uci=evaluation.uci,
                white_time_remaining_ms=updated_white_ms,
                black_time_remaining_ms=updated_black_ms,
                draw_offered_by=None,
                turn_started_at=now if game_is_ongoing else None,
                status=Game.Status.ACTIVE if game_is_ongoing else Game.Status.COMPLETED,
                result=evaluation.outcome,
                termination=evaluation.termination,
                winner_id=self._determine_winner_id(game, evaluation.outcome),
                ended_at=None if game_is_ongoing else now,
                updated_at=now,
            )

            if rows_updated != 1:
                raise StaleMoveError()

            Move.objects.create(
                game=game,
                move_number=next_move_number,
                player=user,
                color=player_color,
                uci=evaluation.uci,
                notation=evaluation.san,
                fen_after=evaluation.fen_after,
                time_remaining_ms=mover_remaining_ms,
            )

        refreshed_game = self._get_game_or_raise(game.pk)
        if not game_is_ongoing:
            return self._complete_game_post_processing(refreshed_game, evaluation.outcome)
        return refreshed_game

    def resign_game(
        self,
        *,
        game_id,
        user,
        current_time: datetime | None = None,
    ) -> Game:
        now = current_time or timezone.now()
        game = self._get_game_or_raise(game_id)
        self._assert_participant(game, user.id)

        game, did_timeout = self.check_game_timeouts(game.pk, current_time=now)
        if did_timeout:
            return game

        if game.status != Game.Status.ACTIVE:
            raise InvalidGameStateError("Only an active game can be resigned.")

        result, winner_id = self._outcome_when_color_loses(game, game.get_player_color(user.id))
        _, clock_snapshot = self._compute_active_clock_snapshot(game, now)

        return self._finalize_game(
            game,
            result=result,
            termination=Game.Termination.RESIGNATION,
            winner_id=winner_id,
            ended_at=now,
            white_time_remaining_ms=clock_snapshot.white_time_remaining_ms,
            black_time_remaining_ms=clock_snapshot.black_time_remaining_ms,
        )

    def handle_draw_action(
        self,
        *,
        game_id,
        user,
        action: str,
        current_time: datetime | None = None,
    ) -> Game:
        now = current_time or timezone.now()
        game = self._get_game_or_raise(game_id)
        self._assert_participant(game, user.id)

        game, did_timeout = self.check_game_timeouts(game.pk, current_time=now)
        if did_timeout:
            return game

        if game.status != Game.Status.ACTIVE:
            raise InvalidGameStateError("Draw actions are only allowed in an active game.")

        normalized_action = action.strip().upper()
        if normalized_action == DRAW_ACTION_OFFER:
            return self._offer_draw(game, user)
        if normalized_action == DRAW_ACTION_DECLINE:
            return self._decline_draw(game, user)
        if normalized_action == DRAW_ACTION_ACCEPT:
            return self._accept_draw(game, user, now)

        raise InvalidGameStateError("Unsupported draw action.")

    def mark_player_disconnected(
        self,
        *,
        game_id,
        user_id: int,
        disconnected_at: datetime | None = None,
    ) -> Game:
        now = disconnected_at or timezone.now()
        game = self._get_game_or_raise(game_id)
        if game.status != Game.Status.ACTIVE:
            return game

        color = game.get_player_color(user_id)
        if color == COLOR_WHITE and game.white_disconnected_at is None:
            Game.objects.filter(pk=game.pk, status=Game.Status.ACTIVE).update(
                white_disconnected_at=now,
                updated_at=now,
            )
        elif color == COLOR_BLACK and game.black_disconnected_at is None:
            Game.objects.filter(pk=game.pk, status=Game.Status.ACTIVE).update(
                black_disconnected_at=now,
                updated_at=now,
            )
        return self._get_game_or_raise(game.pk)

    def mark_player_reconnected(
        self,
        *,
        game_id,
        user_id: int,
        current_time: datetime | None = None,
    ) -> tuple[Game, bool]:
        now = current_time or timezone.now()
        game, did_end = self.check_game_timeouts(game_id, current_time=now)
        if did_end or game.status != Game.Status.ACTIVE:
            return game, did_end

        color = game.get_player_color(user_id)
        if color == COLOR_WHITE and game.white_disconnected_at is not None:
            Game.objects.filter(pk=game.pk).update(white_disconnected_at=None, updated_at=now)
        elif color == COLOR_BLACK and game.black_disconnected_at is not None:
            Game.objects.filter(pk=game.pk).update(black_disconnected_at=None, updated_at=now)

        return self._get_game_or_raise(game.pk), False

    def build_clock_payload(self, game: Game, current_time: datetime | None = None) -> dict:
        now = current_time or timezone.now()
        active_turn, clock_snapshot = self._compute_active_clock_snapshot(game, now)
        return {
            "game_id": str(game.id),
            "white_time_remaining_ms": clock_snapshot.white_time_remaining_ms,
            "black_time_remaining_ms": clock_snapshot.black_time_remaining_ms,
            "active_turn": active_turn,
            "is_running": game.status == Game.Status.ACTIVE and game.turn_started_at is not None,
            "server_timestamp": now.isoformat(),
        }

    def get_game_record(self, game_id, requesting_user=None) -> Game:
        game = self._get_game_or_raise(game_id)
        if game.status != Game.Status.COMPLETED:
            requester_id = requesting_user.id if requesting_user and requesting_user.is_authenticated else None
            self._assert_participant(game, requester_id)
        if game.status == Game.Status.COMPLETED and not game.pgn:
            game = self._persist_pgn(game, game.result)
        return game

    def _serialize_history_row(
        self,
        game: Game,
        user,
        *,
        rating_entry=None,
        is_favorite: bool = False,
    ) -> dict:
        player_color = game.get_player_color(user.id)
        if player_color == COLOR_WHITE:
            opponent = game.black_player
            personal_result = self._resolve_personal_result(game, user.id)
        elif player_color == COLOR_BLACK:
            opponent = game.white_player
            personal_result = self._resolve_personal_result(game, user.id)
        else:
            opponent = None
            personal_result = "SAVED"
        return {
            "game_id": str(game.id),
            "mode": game.mode,
            "is_rated": game.is_rated,
            "time_control_category": game.time_control_category,
            "initial_seconds": game.initial_seconds,
            "increment_seconds": game.increment_seconds,
            "player_color": player_color,
            "white_player": _serialize_player(game.white_player),
            "black_player": _serialize_player(game.black_player),
            "opponent": _serialize_player(opponent),
            "result": game.result,
            "personal_result": personal_result,
            "termination": game.termination,
            "move_count": game.move_count,
            "rating_delta": rating_entry.rating_delta if rating_entry else None,
            "new_rating": rating_entry.new_rating if rating_entry else None,
            "duration_seconds": self._calculate_duration_seconds(game),
            "ended_at": game.ended_at.isoformat() if game.ended_at else None,
            "is_favorite": is_favorite,
        }

    def _load_rating_entries_by_game_id(self, user, game_ids: list) -> dict:
        if not game_ids:
            return {}
        from apps.ratings.models import RatingHistory

        entries = RatingHistory.objects.filter(game_id__in=game_ids, player=user)
        return {entry.game_id: entry for entry in entries}

    def list_completed_games_for_user(self, user) -> list[dict]:
        games = list(
            Game.objects.filter(
                Q(white_player=user) | Q(black_player=user),
                status=Game.Status.COMPLETED,
            )
            .select_related("white_player", "black_player", "winner")
            .order_by("-ended_at", "-created_at")
        )
        game_ids = [game.id for game in games]
        delta_by_game_id = self._load_rating_entries_by_game_id(user, game_ids)
        favorite_game_ids = set(
            FavoriteGame.objects.filter(user=user, game_id__in=game_ids).values_list(
                "game_id",
                flat=True,
            )
        )
        return [
            self._serialize_history_row(
                game,
                user,
                rating_entry=delta_by_game_id.get(game.id),
                is_favorite=game.id in favorite_game_ids,
            )
            for game in games
        ]

    def list_favorite_games_for_user(self, user) -> list[dict]:
        favorites = list(
            FavoriteGame.objects.filter(user=user, game__status=Game.Status.COMPLETED)
            .select_related("game__white_player", "game__black_player", "game__winner")
            .order_by("-created_at")
        )
        game_ids = [fav.game_id for fav in favorites]
        delta_by_game_id = self._load_rating_entries_by_game_id(user, game_ids)
        return [
            self._serialize_history_row(
                fav.game,
                user,
                rating_entry=delta_by_game_id.get(fav.game_id),
                is_favorite=True,
            )
            for fav in favorites
        ]

    def set_favorite_game(self, *, game_id, user, is_favorite: bool) -> dict:
        game = self._get_game_or_raise(game_id)
        if game.status != Game.Status.COMPLETED:
            raise InvalidGameStateError("Only completed games can be saved to favorites.")
        if is_favorite:
            FavoriteGame.objects.get_or_create(user=user, game=game)
        else:
            FavoriteGame.objects.filter(user=user, game=game).delete()
        return {"game_id": str(game.id), "is_favorite": is_favorite}

    def build_game_record_payload(self, game: Game, requesting_user=None) -> dict:
        from apps.learning.openings import identify_opening

        state_payload = self.build_game_state_payload(game)
        move_history_uci = [move["uci"] for move in state_payload["moves"]]
        is_favorite = bool(
            requesting_user
            and requesting_user.is_authenticated
            and FavoriteGame.objects.filter(user=requesting_user, game=game).exists()
        )

        return {
            **state_payload,
            "opening": identify_opening(move_history_uci),
            "duration_seconds": self._calculate_duration_seconds(game),
            "started_at": game.started_at.isoformat() if game.started_at else None,
            "ended_at": game.ended_at.isoformat() if game.ended_at else None,
            "is_favorite": is_favorite,
        }

    def _load_rating_changes(self, game: Game) -> dict:
        if not game.ratings_applied and game.status != Game.Status.COMPLETED:
            return {}
        from apps.ratings.models import RatingHistory

        return {
            str(entry.player_id): {
                "old_rating": entry.old_rating,
                "new_rating": entry.new_rating,
                "rating_delta": entry.rating_delta,
                "outcome": entry.outcome,
            }
            for entry in RatingHistory.objects.filter(game=game)
        }

    def build_game_state_payload(self, game: Game, current_time: datetime | None = None) -> dict:
        now = current_time or timezone.now()
        clock_payload = self.build_clock_payload(game, current_time=now)
        is_active = game.status == Game.Status.ACTIVE
        moves_list = [_serialize_move(move) for move in game.moves.order_by("move_number")]
        rating_changes = self._load_rating_changes(game)

        return {
            "game_id": str(game.id),
            "room_code": game.room_code,
            "mode": game.mode,
            "is_rated": game.is_rated,
            "ratings_applied": game.ratings_applied,
            "rating_changes": rating_changes,
            "status": game.status,
            "result": game.result,
            "termination": game.termination,
            "winner_id": game.winner_id,
            "time_control_category": game.time_control_category,
            "initial_seconds": game.initial_seconds,
            "increment_seconds": game.increment_seconds,
            "white_player": _serialize_player(game.white_player),
            "black_player": _serialize_player(game.black_player),
            "current_fen": game.current_fen,
            "turn": clock_payload["active_turn"],
            "is_clock_running": clock_payload["is_running"],
            "is_check": self.chess_engine.is_in_check(game.current_fen),
            "legal_moves": self.chess_engine.get_legal_moves(game.current_fen) if is_active else [],
            "move_count": game.move_count,
            "last_move_uci": game.last_move_uci,
            "draw_offered_by_id": game.draw_offered_by_id,
            "white_time_remaining_ms": clock_payload["white_time_remaining_ms"],
            "black_time_remaining_ms": clock_payload["black_time_remaining_ms"],
            "white_disconnected_at": (
                game.white_disconnected_at.isoformat() if game.white_disconnected_at else None
            ),
            "black_disconnected_at": (
                game.black_disconnected_at.isoformat() if game.black_disconnected_at else None
            ),
            "reconnect_timeout_seconds": get_reconnect_timeout_seconds(),
            "server_timestamp": now.isoformat(),
            "pgn": game.pgn,
            "moves": moves_list,
        }
