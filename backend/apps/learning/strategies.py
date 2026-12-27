from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

import chess
from django.db.models import QuerySet

from apps.ai.engine_client import (
    IChessEngineClient,
    build_chess_engine_client,
    choose_move_with_fallback,
)
from apps.ai.tactics import PIECE_NAMES
from config.constants import (
    AI_DIFFICULTY_INTERMEDIATE,
    PUZZLE_CORRECT_MESSAGE,
    PUZZLE_ILLEGAL_MOVE_MESSAGE,
    PUZZLE_INVALID_FORMAT_MESSAGE,
    PUZZLE_RETRY_MESSAGE,
)

from .models import Puzzle


@dataclass(frozen=True)
class PuzzleAttemptResult:
    is_correct: bool
    is_valid_submission: bool
    status: str
    message: str
    coach_message: str
    move_san: str = ""
    opponent_best_move_uci: str = ""
    opponent_best_move_san: str = ""
    next_fen: str = ""
    next_legal_moves: tuple[str, ...] = ()
    next_turn: str = ""
    next_expected_index: int = 0


class PuzzleCoach:
    def build_intro(self, puzzle: Puzzle, turn_color: str) -> str:
        side = "White" if turn_color == "WHITE" else "Black"
        return f"{side} to move. Look for a {puzzle.theme} idea!"

    def build_feedback(
        self,
        *,
        is_correct: bool,
        board_after: chess.Board,
        move_san: str,
        theme: str,
        hint: str,
        opponent_color: str = "Opponent",
        opponent_reply_san: str = "",
        opponent_reply_is_checkmate: bool = False,
        opponent_reply_is_check: bool = False,
        captured_piece_name: str = "",
    ) -> str:
        if is_correct:
            if board_after.is_checkmate():
                return f"Good work! {move_san} delivers checkmate ({theme})."
            if board_after.is_check():
                return f"Nice find! {move_san} gives check and solves the {theme}."
            return f"Good work! {move_san} is the winning tactic."
        if board_after.is_stalemate():
            return f"Careful — {move_san} results in stalemate! {hint}"
        if opponent_reply_san:
            if opponent_reply_is_checkmate:
                return f"{move_san} allows {opponent_color} to play {opponent_reply_san} — checkmate! {hint}"
            if captured_piece_name:
                return (
                    f"{move_san} hangs your {captured_piece_name}! "
                    f"{opponent_color} can respond with {opponent_reply_san}. {hint}"
                )
            if opponent_reply_is_check:
                return (
                    f"After {move_san}, {opponent_color} can strike back with check: "
                    f"{opponent_reply_san}. {hint}"
                )
            return (
                f"{move_san} misses the winning line — {opponent_color}'s best reply is "
                f"{opponent_reply_san}. {hint}"
            )
        if board_after.is_check():
            return f"{move_san} gives check, but it isn't the strongest finish. {hint}"
        return f"{move_san} misses the winning line. {hint}"


class PuzzleSelectionStrategy(ABC):
    @abstractmethod
    def select(
        self,
        queryset: QuerySet[Puzzle],
        *,
        target_date: date,
        difficulty: str | None = None,
        theme: str | None = None,
    ) -> list[Puzzle]:
        raise NotImplementedError


class DailyPuzzleStrategy(PuzzleSelectionStrategy):
    def select(
        self,
        queryset: QuerySet[Puzzle],
        *,
        target_date: date,
        difficulty: str | None = None,
        theme: str | None = None,
    ) -> list[Puzzle]:
        scheduled = queryset.filter(puzzle_date=target_date).first()
        if scheduled is not None:
            return [scheduled]
        all_puzzles = list(queryset.order_by("id"))
        if not all_puzzles:
            return []
        return [all_puzzles[target_date.toordinal() % len(all_puzzles)]]


class FilteredPuzzleStrategy(PuzzleSelectionStrategy):
    def select(
        self,
        queryset: QuerySet[Puzzle],
        *,
        target_date: date,
        difficulty: str | None = None,
        theme: str | None = None,
    ) -> list[Puzzle]:
        filtered = queryset.order_by("id")
        if difficulty:
            filtered = filtered.filter(difficulty=difficulty.strip().upper())
        if theme:
            filtered = filtered.filter(theme__icontains=theme.strip())
        return list(filtered)


PUZZLE_STRATEGIES: dict[str, PuzzleSelectionStrategy] = {
    "DAILY": DailyPuzzleStrategy(),
    "FILTERED": FilteredPuzzleStrategy(),
}


def get_puzzle_strategy(mode: str) -> PuzzleSelectionStrategy:
    return PUZZLE_STRATEGIES.get(mode, PUZZLE_STRATEGIES["FILTERED"])


class PuzzleMoveValidator:
    def __init__(
        self,
        coach: PuzzleCoach | None = None,
        engine_client: IChessEngineClient | None = None,
    ):
        self.coach = coach or PuzzleCoach()
        self.engine_client = engine_client or build_chess_engine_client()

    def _find_opponent_refutation(self, board_after: chess.Board) -> dict:
        empty = {
            "uci": "",
            "san": "",
            "opponent_color": "White" if board_after.turn == chess.WHITE else "Black",
            "is_checkmate": False,
            "is_check": False,
            "captured_piece_name": "",
        }
        if board_after.is_game_over():
            return empty

        legal_moves = list(board_after.legal_moves)
        if not legal_moves:
            return empty

        reply_move = None
        if len(legal_moves) == 1:
            reply_move = legal_moves[0]
        else:
            try:
                reply_uci, _ = choose_move_with_fallback(
                    self.engine_client,
                    board_after.fen(),
                    AI_DIFFICULTY_INTERMEDIATE,
                )
                candidate = chess.Move.from_uci(reply_uci)
                if candidate in board_after.legal_moves:
                    reply_move = candidate
            except Exception:
                reply_move = legal_moves[0]

        if reply_move is None:
            return empty

        captured_piece_name = ""
        if board_after.is_capture(reply_move):
            captured_piece = board_after.piece_at(reply_move.to_square)
            if captured_piece is not None:
                captured_piece_name = PIECE_NAMES.get(captured_piece.piece_type, "piece")

        reply_san = board_after.san(reply_move)
        test_board = board_after.copy()
        test_board.push(reply_move)
        return {
            "uci": reply_move.uci(),
            "san": reply_san,
            "opponent_color": empty["opponent_color"],
            "is_checkmate": test_board.is_checkmate(),
            "is_check": test_board.is_check(),
            "captured_piece_name": captured_piece_name,
        }

    def evaluate(
        self,
        *,
        fen: str,
        submitted_moves: list[str],
        expected_solution: list[str],
        theme: str = "Tactics",
        hint: str = "",
    ) -> PuzzleAttemptResult:
        board = chess.Board(fen)
        last_san = ""
        for uci_move in submitted_moves:
            try:
                parsed_move = chess.Move.from_uci(uci_move)
            except ValueError:
                return PuzzleAttemptResult(
                    is_correct=False,
                    is_valid_submission=False,
                    status="INVALID",
                    message=PUZZLE_INVALID_FORMAT_MESSAGE,
                    coach_message=PUZZLE_INVALID_FORMAT_MESSAGE,
                )
            if parsed_move not in board.legal_moves:
                return PuzzleAttemptResult(
                    is_correct=False,
                    is_valid_submission=False,
                    status="INVALID",
                    message=PUZZLE_ILLEGAL_MOVE_MESSAGE,
                    coach_message=PUZZLE_ILLEGAL_MOVE_MESSAGE,
                )
            last_san = board.san(parsed_move)
            board.push(parsed_move)

        is_partial_match = (
            len(submitted_moves) < len(expected_solution)
            and expected_solution[: len(submitted_moves)] == submitted_moves
        )
        if is_partial_match:
            auto_reply_uci = expected_solution[len(submitted_moves)]
            auto_reply_move = chess.Move.from_uci(auto_reply_uci)
            auto_reply_san = ""
            if auto_reply_move in board.legal_moves:
                auto_reply_san = board.san(auto_reply_move)
                board.push(auto_reply_move)
            next_turn = "WHITE" if board.turn == chess.WHITE else "BLACK"
            return PuzzleAttemptResult(
                is_correct=False,
                is_valid_submission=True,
                status="CONTINUE",
                message="Good move! Keep going.",
                coach_message=(
                    f"Good move! After {last_san}, opponent played {auto_reply_san}. "
                    "Find the next winning move!"
                ),
                move_san=last_san,
                opponent_best_move_uci=auto_reply_uci,
                opponent_best_move_san=auto_reply_san,
                next_fen=board.fen(),
                next_legal_moves=tuple(move.uci() for move in board.legal_moves),
                next_turn=next_turn,
                next_expected_index=len(submitted_moves) + 1,
            )

        is_correct = submitted_moves == expected_solution or (
            len(expected_solution) == 1 and len(submitted_moves) == 1 and board.is_checkmate()
        )
        refutation = (
            self._find_opponent_refutation(board)
            if not is_correct
            else {
                "uci": "",
                "san": "",
                "opponent_color": "",
                "is_checkmate": False,
                "is_check": False,
                "captured_piece_name": "",
            }
        )
        coach_message = self.coach.build_feedback(
            is_correct=is_correct,
            board_after=board,
            move_san=last_san,
            theme=theme,
            hint=hint,
            opponent_color=refutation["opponent_color"],
            opponent_reply_san=refutation["san"],
            opponent_reply_is_checkmate=refutation["is_checkmate"],
            opponent_reply_is_check=refutation["is_check"],
            captured_piece_name=refutation["captured_piece_name"],
        )
        return PuzzleAttemptResult(
            is_correct=is_correct,
            is_valid_submission=True,
            status="SOLVED" if is_correct else "WRONG",
            message=PUZZLE_CORRECT_MESSAGE if is_correct else PUZZLE_RETRY_MESSAGE,
            coach_message=coach_message,
            move_san=last_san,
            opponent_best_move_uci=refutation["uci"],
            opponent_best_move_san=refutation["san"],
        )
