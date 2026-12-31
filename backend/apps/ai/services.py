from datetime import datetime

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied

from apps.games.clocks import classify_time_control
from apps.games.engine import (
    COLOR_BLACK,
    COLOR_WHITE,
    OUTCOME_BLACK_WIN,
    OUTCOME_ONGOING,
    OUTCOME_WHITE_WIN,
    ChessRulesEngine,
    IChessEngine,
)
from apps.games.exceptions import (
    GameNotFoundError,
    GamePermissionError,
    InvalidGameStateError,
    InvalidMoveError,
)
from apps.games.models import Game, Move
from apps.games.services import GameService
from apps.learning.openings import identify_opening
from config.constants import (
    AI_COACH_DISPLAY_NAME,
    AI_DEFAULT_ELO_RATING,
    AI_GUEST_ALLOWED_DIFFICULTIES,
    AI_GUEST_GAME_ID,
    AI_OPPONENT_DISPLAY_NAME,
    DEFAULT_INCREMENT_SECONDS,
    DEFAULT_INITIAL_SECONDS,
    MILLISECONDS_PER_SECOND,
    PGN_DATE_FORMAT,
)

from .coach import ChessCoachService
from .engine_client import (
    DIFFICULTY_CONFIG_MAP,
    IChessEngineClient,
    analyze_with_fallback,
    build_chess_engine_client,
    choose_move_with_fallback,
)
from .models import AIGame


def _opposite_color(color: str) -> str:
    return COLOR_BLACK if color == COLOR_WHITE else COLOR_WHITE


def _build_guest_move_entry(color: str, move_eval, move_number: int | None = None) -> dict:
    entry = {
        "color": color,
        "uci": move_eval.uci,
        "notation": move_eval.san,
        "fen_after": move_eval.fen_after,
    }
    if move_number is not None:
        entry["move_number"] = move_number
    return entry


def _resolve_winner_id(game: Game, outcome: str):
    if outcome == OUTCOME_WHITE_WIN:
        return game.white_player_id
    if outcome == OUTCOME_BLACK_WIN:
        return game.black_player_id
    return None


class AIGameService:
    def __init__(
        self,
        chess_engine: IChessEngine | None = None,
        engine_client: IChessEngineClient | None = None,
        game_service: GameService | None = None,
    ):
        self.chess_engine = chess_engine or ChessRulesEngine()
        self.engine_client = engine_client or build_chess_engine_client()
        self.game_service = game_service or GameService(chess_engine=self.chess_engine)
        self.coach_service = ChessCoachService(self.engine_client)

    def _assert_guest_difficulty(self, difficulty: str) -> None:
        if difficulty not in AI_GUEST_ALLOWED_DIFFICULTIES:
            raise PermissionDenied(
                "Guests can only play Beginner and Intermediate AI. Register for Advanced and Master."
            )

    def _apply_guest_ai_move(
        self,
        *,
        fen: str,
        difficulty: str,
        ai_color: str,
        move_history_uci: list[str],
        move_number: int | None = None,
    ) -> tuple[object, str, dict]:
        ai_uci, engine_name = choose_move_with_fallback(self.engine_client, fen, difficulty)
        ai_eval = self.chess_engine.apply_move(fen, ai_uci, move_history_uci)
        return ai_eval, engine_name, _build_guest_move_entry(ai_color, ai_eval, move_number=move_number)

    def _get_ai_game_for_user(self, game_id, user) -> tuple[Game, AIGame]:
        game = self.game_service.get_game_by_id(game_id)
        if game.mode != Game.Mode.AI:
            raise GameNotFoundError("AI game not found.")
        if not game.is_participant(user.id):
            raise GamePermissionError()
        try:
            return game, game.ai_metadata
        except AIGame.DoesNotExist:
            raise GameNotFoundError("AI game metadata not found.")

    def _get_ai_rating(self, difficulty: str) -> int:
        config = DIFFICULTY_CONFIG_MAP.get(difficulty)
        return config["elo_rating"] if config else AI_DEFAULT_ELO_RATING

    def _serialize_registered_ai_game(
        self,
        game: Game,
        ai_metadata: AIGame,
        *,
        last_ai_move_uci: str | None = None,
        coach_feedback: dict | None = None,
        current_time: datetime | None = None,
    ) -> dict:
        payload = self.game_service.build_game_state_payload(game, current_time=current_time)
        opponent_name = (
            AI_COACH_DISPLAY_NAME if ai_metadata.coach_mode else AI_OPPONENT_DISPLAY_NAME
        )
        move_history_uci = [move["uci"] for move in payload["moves"]]
        return {
            **payload,
            "is_guest": False,
            "saved": True,
            "coach_mode": ai_metadata.coach_mode,
            "coach_feedback": coach_feedback,
            "opening": identify_opening(move_history_uci),
            "difficulty": ai_metadata.difficulty,
            "ai_rating": self._get_ai_rating(ai_metadata.difficulty),
            "player_color": ai_metadata.player_color,
            "engine_name": ai_metadata.engine_name,
            "ai_opponent_name": opponent_name,
            "last_ai_move_uci": last_ai_move_uci,
        }

    def _apply_ai_reply_to_saved_game(
        self,
        game: Game,
        ai_metadata: AIGame,
        current_time: datetime,
    ) -> tuple[Game, str]:
        move_history_uci = list(game.moves.order_by("move_number").values_list("uci", flat=True))
        ai_uci, used_engine_name = choose_move_with_fallback(
            self.engine_client,
            game.current_fen,
            ai_metadata.difficulty,
        )
        ai_eval = self.chess_engine.apply_move(game.current_fen, ai_uci, move_history_uci)
        ai_color = _opposite_color(ai_metadata.player_color)
        game_is_ongoing = ai_eval.outcome == OUTCOME_ONGOING
        winner_id = _resolve_winner_id(game, ai_eval.outcome)

        next_move_number = game.move_count + 1
        with transaction.atomic():
            Game.objects.filter(pk=game.pk, status=Game.Status.ACTIVE).update(
                current_fen=ai_eval.fen_after,
                move_count=next_move_number,
                last_move_uci=ai_eval.uci,
                turn_started_at=current_time if game_is_ongoing else None,
                status=Game.Status.ACTIVE if game_is_ongoing else Game.Status.COMPLETED,
                result=ai_eval.outcome,
                termination=ai_eval.termination,
                winner_id=winner_id,
                ended_at=None if game_is_ongoing else current_time,
                updated_at=current_time,
            )
            Move.objects.create(
                game=game,
                move_number=next_move_number,
                player=None,
                color=ai_color,
                uci=ai_eval.uci,
                notation=ai_eval.san,
                fen_after=ai_eval.fen_after,
                time_remaining_ms=(
                    game.white_time_remaining_ms
                    if ai_color == COLOR_WHITE
                    else game.black_time_remaining_ms
                ),
            )
            if ai_metadata.engine_name != used_engine_name:
                ai_metadata.engine_name = used_engine_name
                ai_metadata.save(update_fields=["engine_name"])

        refreshed = self.game_service.get_game_by_id(game.pk)
        if not game_is_ongoing:
            refreshed.pgn = self.chess_engine.build_pgn(
                move_history_uci=[*move_history_uci, ai_eval.uci],
                white_name=refreshed.white_player.username if refreshed.white_player else AI_OPPONENT_DISPLAY_NAME,
                black_name=refreshed.black_player.username if refreshed.black_player else AI_OPPONENT_DISPLAY_NAME,
                outcome=ai_eval.outcome,
                date_str=current_time.strftime(PGN_DATE_FORMAT),
            )
            refreshed.save(update_fields=["pgn"])
        return refreshed, ai_eval.uci

    def create_guest_ai_game(
        self,
        *,
        difficulty: str,
        player_color: str,
        coach_mode: bool = False,
        initial_seconds: int = DEFAULT_INITIAL_SECONDS,
        increment_seconds: int = DEFAULT_INCREMENT_SECONDS,
    ) -> dict:
        self._assert_guest_difficulty(difficulty)
        starting_fen = self.chess_engine.starting_fen()
        current_fen = starting_fen
        move_history_uci = []
        moves = []
        last_ai_move_uci = None
        engine_name = self.engine_client.engine_name

        if player_color == COLOR_BLACK:
            ai_eval, engine_name, move_entry = self._apply_guest_ai_move(
                fen=current_fen,
                difficulty=difficulty,
                ai_color=COLOR_WHITE,
                move_history_uci=move_history_uci,
                move_number=1,
            )
            current_fen = ai_eval.fen_after
            move_history_uci.append(ai_eval.uci)
            last_ai_move_uci = ai_eval.uci
            moves.append(move_entry)

        coach_feedback = (
            self.coach_service.build_opening_feedback(
                current_fen,
                ai_move_uci=last_ai_move_uci,
            )
            if coach_mode
            else None
        )

        return {
            "game_id": AI_GUEST_GAME_ID,
            "mode": Game.Mode.AI,
            "is_guest": True,
            "saved": False,
            "is_rated": False,
            "coach_mode": coach_mode,
            "coach_feedback": coach_feedback,
            "opening": identify_opening(move_history_uci),
            "difficulty": difficulty,
            "ai_rating": self._get_ai_rating(difficulty),
            "player_color": player_color,
            "engine_name": engine_name,
            "ai_opponent_name": AI_COACH_DISPLAY_NAME if coach_mode else AI_OPPONENT_DISPLAY_NAME,
            "time_control_category": classify_time_control(initial_seconds, increment_seconds),
            "initial_seconds": initial_seconds,
            "increment_seconds": increment_seconds,
            "status": Game.Status.ACTIVE,
            "result": OUTCOME_ONGOING,
            "termination": Game.Termination.NONE,
            "current_fen": current_fen,
            "turn": self.chess_engine.get_turn(current_fen),
            "is_check": self.chess_engine.is_in_check(current_fen),
            "legal_moves": self.chess_engine.get_legal_moves(current_fen),
            "last_move_uci": last_ai_move_uci or "",
            "last_ai_move_uci": last_ai_move_uci,
            "move_count": len(moves),
            "moves": moves,
            "move_history_uci": move_history_uci,
        }

    def play_guest_move(
        self,
        *,
        fen: str,
        uci_move: str,
        difficulty: str,
        player_color: str,
        move_history_uci: list[str],
        coach_mode: bool = False,
    ) -> dict:
        self._assert_guest_difficulty(difficulty)
        active_turn = self.chess_engine.get_turn(fen)
        if active_turn != player_color:
            raise InvalidMoveError("It is not your turn.")

        player_eval = self.chess_engine.apply_move(fen, uci_move, move_history_uci)
        updated_history = [*move_history_uci, player_eval.uci]
        new_moves = [_build_guest_move_entry(player_color, player_eval)]
        current_fen = player_eval.fen_after
        outcome = player_eval.outcome
        termination = player_eval.termination
        last_ai_move_uci = None
        engine_name = self.engine_client.engine_name

        if outcome == OUTCOME_ONGOING:
            ai_eval, engine_name, move_entry = self._apply_guest_ai_move(
                fen=current_fen,
                difficulty=difficulty,
                ai_color=_opposite_color(player_color),
                move_history_uci=updated_history,
            )
            updated_history.append(ai_eval.uci)
            new_moves.append(move_entry)
            current_fen = ai_eval.fen_after
            outcome = ai_eval.outcome
            termination = ai_eval.termination
            last_ai_move_uci = ai_eval.uci

        coach_feedback = None
        if coach_mode:
            coach_feedback = self.coach_service.evaluate_turn(
                fen_before_player=fen,
                player_uci=player_eval.uci,
                player_san=player_eval.san,
                fen_after_player=player_eval.fen_after,
                fen_after_ai=current_fen,
                player_color=player_color,
                move_history_before_player=move_history_uci,
                ai_uci=last_ai_move_uci,
            )

        return {
            "game_id": AI_GUEST_GAME_ID,
            "is_guest": True,
            "saved": False,
            "coach_mode": coach_mode,
            "coach_feedback": coach_feedback,
            "opening": identify_opening(updated_history),
            "difficulty": difficulty,
            "ai_rating": self._get_ai_rating(difficulty),
            "player_color": player_color,
            "engine_name": engine_name,
            "status": Game.Status.ACTIVE if outcome == OUTCOME_ONGOING else Game.Status.COMPLETED,
            "result": outcome,
            "termination": termination,
            "current_fen": current_fen,
            "turn": self.chess_engine.get_turn(current_fen),
            "is_check": self.chess_engine.is_in_check(current_fen),
            "legal_moves": (
                self.chess_engine.get_legal_moves(current_fen) if outcome == OUTCOME_ONGOING else []
            ),
            "last_move_uci": last_ai_move_uci or player_eval.uci,
            "last_ai_move_uci": last_ai_move_uci,
            "appended_moves": new_moves,
            "move_history_uci": updated_history,
        }

    def create_registered_ai_game(
        self,
        *,
        user,
        difficulty: str,
        player_color: str,
        coach_mode: bool = False,
        initial_seconds: int = DEFAULT_INITIAL_SECONDS,
        increment_seconds: int = DEFAULT_INCREMENT_SECONDS,
        current_time: datetime | None = None,
    ) -> dict:
        now = current_time or timezone.now()
        initial_ms = initial_seconds * MILLISECONDS_PER_SECOND
        category = classify_time_control(initial_seconds, increment_seconds)
        white_player = user if player_color == COLOR_WHITE else None
        black_player = user if player_color == COLOR_BLACK else None

        with transaction.atomic():
            game = Game.objects.create(
                white_player=white_player,
                black_player=black_player,
                mode=Game.Mode.AI,
                is_rated=False,
                status=Game.Status.ACTIVE,
                result=Game.Result.ONGOING,
                termination=Game.Termination.NONE,
                time_control_category=category,
                initial_seconds=initial_seconds,
                increment_seconds=increment_seconds,
                white_time_remaining_ms=initial_ms,
                black_time_remaining_ms=initial_ms,
                current_fen=self.chess_engine.starting_fen(),
                started_at=now,
                turn_started_at=now,
            )
            ai_metadata = AIGame.objects.create(
                game=game,
                difficulty=difficulty,
                player_color=player_color,
                engine_name=self.engine_client.engine_name,
                coach_mode=coach_mode,
            )

        last_ai_move_uci = None
        if player_color == COLOR_BLACK:
            game, last_ai_move_uci = self._apply_ai_reply_to_saved_game(game, ai_metadata, now)
        else:
            game = self.game_service.get_game_by_id(game.pk)

        coach_feedback = (
            self.coach_service.build_opening_feedback(
                game.current_fen,
                ai_move_uci=last_ai_move_uci,
            )
            if coach_mode
            else None
        )

        return self._serialize_registered_ai_game(
            game,
            ai_metadata,
            last_ai_move_uci=last_ai_move_uci,
            coach_feedback=coach_feedback,
            current_time=now,
        )

    def get_registered_ai_game(self, *, game_id, user) -> dict:
        game, ai_metadata = self._get_ai_game_for_user(game_id, user)
        return self._serialize_registered_ai_game(game, ai_metadata)

    def play_registered_move(
        self,
        *,
        game_id,
        user,
        uci_move: str | None = None,
        from_square: str | None = None,
        to_square: str | None = None,
        promotion: str | None = None,
        current_time: datetime | None = None,
    ) -> dict:
        now = current_time or timezone.now()
        game, ai_metadata = self._get_ai_game_for_user(game_id, user)

        if game.status != Game.Status.ACTIVE:
            raise InvalidGameStateError("AI game is already completed.")

        active_turn = self.chess_engine.get_turn(game.current_fen)
        if active_turn != ai_metadata.player_color:
            raise InvalidMoveError("It is not your turn.")

        fen_before_player = game.current_fen
        history_before_player = list(
            game.moves.order_by("move_number").values_list("uci", flat=True)
        )
        updated_game = self.game_service.make_move(
            game_id=game.pk,
            user=user,
            uci_move=uci_move,
            from_square=from_square,
            to_square=to_square,
            promotion=promotion,
            current_time=now,
        )
        fen_after_player = updated_game.current_fen
        player_san = updated_game.moves.order_by("-move_number").first().notation
        player_uci = updated_game.last_move_uci

        last_ai_move_uci = None
        if updated_game.status == Game.Status.ACTIVE:
            updated_game, last_ai_move_uci = self._apply_ai_reply_to_saved_game(
                updated_game,
                ai_metadata,
                now,
            )

        coach_feedback = None
        if ai_metadata.coach_mode:
            coach_feedback = self.coach_service.evaluate_turn(
                fen_before_player=fen_before_player,
                player_uci=player_uci,
                player_san=player_san,
                fen_after_player=fen_after_player,
                fen_after_ai=updated_game.current_fen,
                player_color=ai_metadata.player_color,
                move_history_before_player=history_before_player,
                ai_uci=last_ai_move_uci,
            )

        return self._serialize_registered_ai_game(
            updated_game,
            ai_metadata,
            last_ai_move_uci=last_ai_move_uci,
            coach_feedback=coach_feedback,
            current_time=now,
        )

    def analyze_position(self, *, fen: str) -> dict:
        return analyze_with_fallback(self.engine_client, fen)

    def review_game(self, *, game_id, requesting_user=None) -> dict:
        game = self.game_service.get_game_record(game_id, requesting_user=requesting_user)
        record_payload = self.game_service.build_game_record_payload(game)
        review_payload = self.coach_service.evaluate_game_moves(record_payload["moves"])
        return {
            "game_id": str(game.id),
            **review_payload,
        }

    def resign_ai_game(self, *, game_id, user, current_time: datetime | None = None) -> dict:
        game, ai_metadata = self._get_ai_game_for_user(game_id, user)
        updated_game = self.game_service.resign_game(
            game_id=game.pk,
            user=user,
            current_time=current_time,
        )
        return self._serialize_registered_ai_game(updated_game, ai_metadata, current_time=current_time)
