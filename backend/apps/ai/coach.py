import math

import chess

from apps.games.engine import COLOR_BLACK, COLOR_WHITE
from apps.learning.openings import identify_opening, is_book_move
from config.constants import (
    AI_COACH_ANALYSIS_MULTIPV,
    AI_COACH_BEST_MAX_CP_LOSS,
    AI_COACH_GOOD_MAX_CP_LOSS,
    AI_COACH_INACCURACY_MAX_CP_LOSS,
    AI_COACH_MISTAKE_MAX_CP_LOSS,
    AI_MOVE_BEST,
    AI_MOVE_BLUNDER,
    AI_MOVE_BOOK,
    AI_MOVE_GOOD,
    AI_MOVE_INACCURACY,
    AI_MOVE_INFO,
    AI_MOVE_MISTAKE,
    ENGINE_MATE_CENTIPAWNS,
    EVAL_ZERO,
    RESULT_BLACK_WIN_TEXT,
    RESULT_WHITE_WIN_TEXT,
)

from .engine_client import (
    IChessEngineClient,
    analyze_batch_with_fallback,
    analyze_with_fallback,
)
from .tactics import build_dynamic_move_comment, build_dynamic_strategy_tip


def _classify_centipawn_loss(cp_loss: int) -> str:
    if cp_loss <= AI_COACH_BEST_MAX_CP_LOSS:
        return AI_MOVE_BEST
    if cp_loss <= AI_COACH_GOOD_MAX_CP_LOSS:
        return AI_MOVE_GOOD
    if cp_loss <= AI_COACH_INACCURACY_MAX_CP_LOSS:
        return AI_MOVE_INACCURACY
    if cp_loss <= AI_COACH_MISTAKE_MAX_CP_LOSS:
        return AI_MOVE_MISTAKE
    return AI_MOVE_BLUNDER


def _score_from_player_perspective(white_centipawns: int, player_color: str) -> int:
    return white_centipawns if player_color == COLOR_WHITE else -white_centipawns


def _safe_top_move(analysis: dict) -> dict | None:
    best_moves = analysis.get("best_moves") or []
    return best_moves[0] if best_moves else None


ACCURACY_MIN = 0.0
ACCURACY_MAX = 100.0
ACCURACY_SCALE = 103.1668
ACCURACY_DECAY = -0.04354
ACCURACY_OFFSET = 3.1669


def _compute_accuracy_percent(cp_losses: list[int]) -> float:
    if not cp_losses:
        return ACCURACY_MAX
    per_move_scores = [
        max(
            ACCURACY_MIN,
            min(
                ACCURACY_MAX,
                ACCURACY_SCALE * math.exp(ACCURACY_DECAY * max(0, loss)) - ACCURACY_OFFSET,
            ),
        )
        for loss in cp_losses
    ]
    return round(sum(per_move_scores) / len(per_move_scores), 1)


def _checkmate_outcome_values(board: chess.Board) -> tuple[str, str, int]:
    winner_color = COLOR_WHITE if board.turn == chess.BLACK else COLOR_BLACK
    mate_cp = ENGINE_MATE_CENTIPAWNS if winner_color == COLOR_WHITE else -ENGINE_MATE_CENTIPAWNS
    result_text = RESULT_WHITE_WIN_TEXT if winner_color == COLOR_WHITE else RESULT_BLACK_WIN_TEXT
    return winner_color, result_text, mate_cp


def _empty_classification_summary() -> dict:
    return {
        AI_MOVE_BEST: 0,
        AI_MOVE_GOOD: 0,
        AI_MOVE_BOOK: 0,
        AI_MOVE_INACCURACY: 0,
        AI_MOVE_MISTAKE: 0,
        AI_MOVE_BLUNDER: 0,
        "accuracy": 100.0,
    }


class ChessCoachService:
    def __init__(self, engine_client: IChessEngineClient):
        self.engine_client = engine_client

    def _evaluate_player_move(
        self,
        *,
        fen_before_player: str,
        player_uci: str,
        player_san: str,
        fen_after_player: str,
        player_color: str,
        move_history_before_player: list[str] | tuple[str, ...],
        top_before: dict | None,
        top_after: dict | None,
    ) -> tuple[str, int, str, str, str]:
        best_uci = top_before["uci"] if top_before else player_uci
        best_san = top_before["san"] if top_before else player_san
        best_white_cp = top_before["centipawns"] if top_before else 0
        after_white_cp = top_after["centipawns"] if top_after else best_white_cp

        if is_book_move(move_history_before_player, player_uci):
            opening_after_player = identify_opening([*move_history_before_player, player_uci])
            move_comment = f"{player_san} is a book move in the {opening_after_player['name']}!"
            return AI_MOVE_BOOK, 0, move_comment, best_uci, best_san

        cp_loss = (
            0
            if player_uci == best_uci
            else max(
                0,
                _score_from_player_perspective(best_white_cp, player_color)
                - _score_from_player_perspective(after_white_cp, player_color),
            )
        )
        classification = _classify_centipawn_loss(cp_loss)
        move_comment = build_dynamic_move_comment(
            move_classification=classification,
            position_fen_before_move=fen_before_player,
            played_move_uci=player_uci,
            played_move_notation=player_san,
            position_fen_after_move=fen_after_player,
            recommended_move_uci=best_uci,
            recommended_move_notation=best_san,
            recommended_move_evaluation=top_before["evaluation"] if top_before else EVAL_ZERO,
            opponent_reply_uci=top_after["uci"] if top_after else None,
            opponent_reply_notation=top_after["san"] if top_after else None,
            opponent_reply_evaluation=top_after["evaluation"] if top_after else None,
        )
        return classification, cp_loss, move_comment, best_uci, best_san

    def _apply_checkmate_override(
        self,
        board_after_ai: chess.Board,
        player_color: str,
        move_comment: str,
        tip_comment: str,
        final_eval_text: str,
        final_white_cp: int,
    ) -> tuple[str, str, str, int]:
        if not board_after_ai.is_checkmate():
            return move_comment, tip_comment, final_eval_text, final_white_cp

        winner_color, result_text, mate_cp = _checkmate_outcome_values(board_after_ai)

        if winner_color != player_color:
            return (
                "That's checkmate, thanks for the game. Let's review it!",
                "Before moving, always be mindful of possible checkmates on the board.",
                result_text,
                mate_cp,
            )
        return (
            move_comment,
            "Great calculation — you found the winning checkmate!",
            result_text,
            mate_cp,
        )

    def build_opening_feedback(self, fen: str, ai_move_uci: str | None = None) -> dict:
        analysis = analyze_with_fallback(self.engine_client, fen, multipv=AI_COACH_ANALYSIS_MULTIPV)
        top_move = _safe_top_move(analysis)
        ai_is_book = bool(ai_move_uci and is_book_move([], ai_move_uci))
        return {
            "classification": AI_MOVE_INFO,
            "centipawn_loss": 0,
            "move_uci": None,
            "ai_move_uci": ai_move_uci,
            "ai_is_book": ai_is_book,
            "best_move_uci": None,
            "best_move_san": None,
            "evaluation": analysis["evaluation"],
            "centipawns": top_move["centipawns"] if top_move else 0,
            "move_comment": "Welcome! I'll comment on your moves and suggest stronger ideas as we play.",
            "tip_comment": "Start by claiming space in the center with a pawn or developing a knight.",
        }

    def evaluate_turn(
        self,
        *,
        fen_before_player: str,
        player_uci: str,
        player_san: str,
        fen_after_player: str,
        fen_after_ai: str,
        player_color: str,
        move_history_before_player: list[str] | tuple[str, ...] = (),
        ai_uci: str | None = None,
    ) -> dict:
        before_analysis = analyze_with_fallback(
            self.engine_client,
            fen_before_player,
            multipv=AI_COACH_ANALYSIS_MULTIPV,
        )
        after_player_analysis = analyze_with_fallback(
            self.engine_client,
            fen_after_player,
            multipv=AI_COACH_ANALYSIS_MULTIPV,
        )
        final_analysis = (
            after_player_analysis
            if fen_after_ai == fen_after_player
            else analyze_with_fallback(
                self.engine_client,
                fen_after_ai,
                multipv=AI_COACH_ANALYSIS_MULTIPV,
            )
        )
        top_before = _safe_top_move(before_analysis)
        top_after = _safe_top_move(after_player_analysis)
        top_final = _safe_top_move(final_analysis)

        classification, cp_loss, move_comment, best_uci, best_san = self._evaluate_player_move(
            fen_before_player=fen_before_player,
            player_uci=player_uci,
            player_san=player_san,
            fen_after_player=fen_after_player,
            player_color=player_color,
            move_history_before_player=move_history_before_player,
            top_before=top_before,
            top_after=top_after,
        )

        board_after_ai = chess.Board(fen_after_ai)
        fallback_white_cp = top_after["centipawns"] if top_after else (top_before["centipawns"] if top_before else 0)
        final_white_cp = top_final["centipawns"] if top_final else fallback_white_cp
        next_best_uci = top_final["uci"] if top_final else None
        tip_comment = build_dynamic_strategy_tip(
            board_after_ai,
            player_color == COLOR_WHITE,
            suggested_next_move_uci=next_best_uci,
        )
        move_comment, tip_comment, final_eval_text, final_white_cp = self._apply_checkmate_override(
            board_after_ai,
            player_color,
            move_comment,
            tip_comment,
            final_analysis["evaluation"],
            final_white_cp,
        )
        ai_is_book = bool(
            ai_uci and is_book_move([*move_history_before_player, player_uci], ai_uci)
        )

        return {
            "classification": classification,
            "centipawn_loss": cp_loss,
            "move_uci": player_uci,
            "ai_move_uci": ai_uci,
            "ai_is_book": ai_is_book,
            "best_move_uci": best_uci,
            "best_move_san": best_san,
            "evaluation": final_eval_text,
            "centipawns": final_white_cp,
            "move_comment": move_comment,
            "tip_comment": tip_comment,
        }

    def evaluate_game_moves(self, moves: list[dict]) -> dict:
        if not moves:
            return {
                "engine_name": self.engine_client.engine_name,
                "summary": {
                    "white": _empty_classification_summary(),
                    "black": _empty_classification_summary(),
                },
                "moves": [],
            }

        fens = [chess.STARTING_FEN, *(move["fen_after"] for move in moves)]
        analyses = analyze_batch_with_fallback(self.engine_client, fens)
        engine_name = analyses[0]["engine_name"] if analyses else self.engine_client.engine_name

        white_summary = _empty_classification_summary()
        black_summary = _empty_classification_summary()
        white_losses: list[int] = []
        black_losses: list[int] = []
        reviewed_moves = []
        history_uci: list[str] = []

        for index, move in enumerate(moves):
            fen_before = fens[index]
            fen_after = fens[index + 1]
            top_before = _safe_top_move(analyses[index])
            top_after = _safe_top_move(analyses[index + 1])
            player_color = move["color"]

            classification, cp_loss, move_comment, best_uci, best_san = self._evaluate_player_move(
                fen_before_player=fen_before,
                player_uci=move["uci"],
                player_san=move["notation"],
                fen_after_player=fen_after,
                player_color=player_color,
                move_history_before_player=history_uci,
                top_before=top_before,
                top_after=top_after,
            )

            board_after = chess.Board(fen_after)
            eval_text = analyses[index + 1]["evaluation"]
            centipawns = top_after["centipawns"] if top_after else (top_before["centipawns"] if top_before else 0)
            if board_after.is_checkmate():
                _, eval_text, centipawns = _checkmate_outcome_values(board_after)

            target_summary = white_summary if player_color == COLOR_WHITE else black_summary
            target_losses = white_losses if player_color == COLOR_WHITE else black_losses
            target_summary[classification] = target_summary.get(classification, 0) + 1
            target_losses.append(cp_loss)

            reviewed_moves.append(
                {
                    "ply": index + 1,
                    "move_number": move["move_number"],
                    "color": player_color,
                    "uci": move["uci"],
                    "notation": move["notation"],
                    "fen_after": fen_after,
                    "classification": classification,
                    "centipawn_loss": cp_loss,
                    "evaluation": eval_text,
                    "centipawns": centipawns,
                    "best_move_uci": best_uci,
                    "best_move_san": best_san,
                    "best_move_evaluation": top_before["evaluation"] if top_before else EVAL_ZERO,
                    "move_comment": move_comment,
                }
            )
            history_uci.append(move["uci"])

        white_summary["accuracy"] = _compute_accuracy_percent(white_losses)
        black_summary["accuracy"] = _compute_accuracy_percent(black_losses)

        return {
            "engine_name": engine_name,
            "summary": {
                "white": white_summary,
                "black": black_summary,
            },
            "moves": reviewed_moves,
        }
