import asyncio
import concurrent.futures
import os
import shutil
import sys
import threading
from abc import ABC, abstractmethod

import chess
import chess.engine
from django.conf import settings

from config.chess_constants import CENTER_SQUARES, PIECE_VALUES_CP as PIECE_VALUES
from config.constants import (
    AI_ANALYSIS_DEPTH,
    AI_ANALYSIS_TIME_LIMIT_SECONDS,
    AI_ANALYSIS_TOP_MOVES,
    AI_REVIEW_DEPTH,
    AI_REVIEW_TIME_LIMIT_SECONDS,
    AI_DIFFICULTY_ADVANCED,
    AI_DIFFICULTY_BEGINNER,
    AI_DIFFICULTY_INTERMEDIATE,
    AI_DIFFICULTY_MASTER,
    AI_DIFFICULTY_SETTINGS,
    AI_ENGINE_MOCK,
    AI_ENGINE_STOCKFISH,
    CENTIPAWNS_PER_PAWN,
    ENGINE_MATE_CENTIPAWNS,
    EVAL_MATE,
    EVAL_ZERO,
    MOCK_TWO_PLY_REPLY_LIMIT,
)

DIFFICULTY_CONFIG_MAP = {item["key"]: item for item in AI_DIFFICULTY_SETTINGS}

CHECK_BONUS_SCORE = 35
CENTER_CONTROL_BONUS = 18
CHECKMATE_SCORE = 100000


class EngineUnavailableError(Exception):
    pass


class IChessEngineClient(ABC):
    @property
    @abstractmethod
    def engine_name(self) -> str:
        raise NotImplementedError

    @abstractmethod
    def is_available(self) -> bool:
        raise NotImplementedError

    @abstractmethod
    def choose_best_move(self, fen: str, difficulty: str) -> str:
        raise NotImplementedError

    @abstractmethod
    def analyze_position(self, fen: str, multipv: int = AI_ANALYSIS_TOP_MOVES) -> dict:
        raise NotImplementedError

    def analyze_positions_batch(self, fens: list[str]) -> list[dict]:
        return [self.analyze_position(fen, multipv=1) for fen in fens]


def _format_centipawns(centipawns: int) -> str:
    return f"{centipawns / CENTIPAWNS_PER_PAWN:+.2f}"


def _build_analysis_response(engine_name: str, best_moves: list[dict]) -> dict:
    return {
        "engine_name": engine_name,
        "evaluation": best_moves[0]["evaluation"] if best_moves else EVAL_ZERO,
        "best_moves": best_moves,
    }


def _score_to_eval_and_cp(score_obj) -> tuple[str, int]:
    if score_obj.is_mate():
        mate_in = score_obj.mate()
        eval_text = f"{EVAL_MATE} in {abs(mate_in)}" if mate_in else EVAL_MATE
        centipawns = ENGINE_MATE_CENTIPAWNS if (mate_in or 0) > 0 else -ENGINE_MATE_CENTIPAWNS
        return eval_text, centipawns
    centipawns = score_obj.score() or 0
    return _format_centipawns(centipawns), centipawns


def _extract_pv_move_entries(board: chess.Board, analysis_results) -> list[dict]:
    entries = analysis_results if isinstance(analysis_results, list) else [analysis_results]
    best_moves = []
    for entry in entries:
        pv_moves = entry.get("pv") or []
        if not pv_moves or pv_moves[0] not in board.legal_moves:
            continue
        first_move = pv_moves[0]
        eval_text, centipawns = _score_to_eval_and_cp(entry["score"].white())
        best_moves.append(
            {
                "uci": first_move.uci(),
                "san": board.san(first_move),
                "evaluation": eval_text,
                "centipawns": centipawns,
            }
        )
    return best_moves


def _evaluate_material_and_center(board: chess.Board, perspective_color: bool) -> int:
    if board.is_checkmate():
        return -CHECKMATE_SCORE if board.turn == perspective_color else CHECKMATE_SCORE
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = 0
    for square, piece in board.piece_map().items():
        piece_score = PIECE_VALUES[piece.piece_type]
        if square in CENTER_SQUARES:
            piece_score += CENTER_CONTROL_BONUS
        score += piece_score if piece.color == perspective_color else -piece_score

    if board.is_check():
        score += -CHECK_BONUS_SCORE if board.turn == perspective_color else CHECK_BONUS_SCORE
    return score


def _open_uci_engine(executable_path: str, timeout: float = 10.0) -> chess.engine.SimpleEngine:
    # Daphne/Twisted sets WindowsSelectorEventLoopPolicy globally on Windows,
    # which does not support subprocesses. Run the engine thread on a
    # ProactorEventLoop explicitly so Stockfish works without changing the
    # global event loop policy.
    if sys.platform != "win32":
        return chess.engine.SimpleEngine.popen_uci(executable_path, timeout=timeout)

    future: concurrent.futures.Future[chess.engine.SimpleEngine] = concurrent.futures.Future()

    async def background() -> None:
        transport, protocol = await chess.engine.UciProtocol.popen(executable_path)
        threading.current_thread().name = f"SimpleEngine (pid={transport.get_pid()})"
        simple_engine = chess.engine.SimpleEngine(transport, protocol, timeout=timeout)
        try:
            await asyncio.wait_for(protocol.initialize(), timeout)
            future.set_result(simple_engine)
            returncode = await protocol.returncode
            simple_engine.returncode.set_result(returncode)
        finally:
            simple_engine.close()
        await simple_engine.shutdown_event.wait()

    def run_loop() -> None:
        try:
            with asyncio.Runner(loop_factory=asyncio.ProactorEventLoop) as runner:
                runner.run(background())
            if not future.done():
                future.cancel()
        except Exception as exc:
            if not future.done():
                future.set_exception(exc)

    threading.Thread(
        target=run_loop,
        name=f"SimpleEngine (command={executable_path!r})",
        daemon=True,
    ).start()
    return future.result()


class StockfishEngineClient(IChessEngineClient):
    def __init__(self, executable_path: str | None = None):
        if executable_path is not None:
            self.executable_path = executable_path
            return
        configured_path = getattr(settings, "STOCKFISH_PATH", "").strip()
        self.executable_path = configured_path or (shutil.which("stockfish") or "")

    @property
    def engine_name(self) -> str:
        return AI_ENGINE_STOCKFISH

    def is_available(self) -> bool:
        return bool(
            self.executable_path
            and os.path.isfile(self.executable_path)
            and os.access(self.executable_path, os.X_OK)
        )

    def _ensure_available(self) -> None:
        if not self.is_available():
            raise EngineUnavailableError("Stockfish executable is not configured or accessible.")

    def choose_best_move(self, fen: str, difficulty: str) -> str:
        self._ensure_available()
        config = DIFFICULTY_CONFIG_MAP.get(
            difficulty,
            DIFFICULTY_CONFIG_MAP[AI_DIFFICULTY_INTERMEDIATE],
        )
        board = chess.Board(fen)
        if not any(board.legal_moves):
            raise EngineUnavailableError("No legal moves available for the current position.")

        try:
            with _open_uci_engine(self.executable_path) as engine:
                engine.configure({"Skill Level": config["skill_level"]})
                limit = chess.engine.Limit(
                    time=config["time_limit_seconds"],
                    depth=config["depth"],
                )
                result = engine.play(board, limit)
                if result.move is None or result.move not in board.legal_moves:
                    raise EngineUnavailableError("Stockfish returned an illegal or empty move.")
                return result.move.uci()
        except (
            chess.engine.EngineError,
            chess.engine.EngineTerminatedError,
            OSError,
            TimeoutError,
        ) as error:
            raise EngineUnavailableError(f"Stockfish engine failure: {error}")

    def analyze_position(self, fen: str, multipv: int = AI_ANALYSIS_TOP_MOVES) -> dict:
        self._ensure_available()
        board = chess.Board(fen)
        if not any(board.legal_moves):
            return _build_analysis_response(self.engine_name, [])

        try:
            with _open_uci_engine(self.executable_path) as engine:
                limit = chess.engine.Limit(
                    time=AI_ANALYSIS_TIME_LIMIT_SECONDS,
                    depth=AI_ANALYSIS_DEPTH,
                )
                analysis_results = engine.analyse(board, limit, multipv=multipv)
                return _build_analysis_response(
                    self.engine_name,
                    _extract_pv_move_entries(board, analysis_results),
                )
        except (
            chess.engine.EngineError,
            chess.engine.EngineTerminatedError,
            OSError,
            TimeoutError,
        ) as error:
            raise EngineUnavailableError(f"Stockfish analysis failure: {error}")

    def analyze_positions_batch(self, fens: list[str]) -> list[dict]:
        self._ensure_available()
        results = []
        try:
            with _open_uci_engine(self.executable_path) as engine:
                limit = chess.engine.Limit(
                    time=AI_REVIEW_TIME_LIMIT_SECONDS,
                    depth=AI_REVIEW_DEPTH,
                )
                for fen in fens:
                    board = chess.Board(fen)
                    if not any(board.legal_moves):
                        results.append(_build_analysis_response(self.engine_name, []))
                        continue
                    entry = engine.analyse(board, limit, multipv=1)
                    results.append(
                        _build_analysis_response(
                            self.engine_name,
                            _extract_pv_move_entries(board, entry),
                        )
                    )
            return results
        except (
            chess.engine.EngineError,
            chess.engine.EngineTerminatedError,
            OSError,
            TimeoutError,
        ) as error:
            raise EngineUnavailableError(f"Stockfish batch analysis failure: {error}")


class MockChessEngineClient(IChessEngineClient):
    @property
    def engine_name(self) -> str:
        return AI_ENGINE_MOCK

    def is_available(self) -> bool:
        return True

    def _score_one_ply(self, board: chess.Board, move: chess.Move, perspective_color: bool) -> int:
        board.push(move)
        score = _evaluate_material_and_center(board, perspective_color)
        board.pop()
        return score

    def _score_two_ply(self, board: chess.Board, move: chess.Move, perspective_color: bool) -> int:
        board.push(move)
        if board.is_checkmate():
            board.pop()
            return CHECKMATE_SCORE
        if board.is_stalemate() or board.is_insufficient_material():
            board.pop()
            return 0

        opponent_moves = list(board.legal_moves)
        worst_reply_score = CHECKMATE_SCORE
        for opponent_move in opponent_moves[:MOCK_TWO_PLY_REPLY_LIMIT]:
            board.push(opponent_move)
            reply_score = _evaluate_material_and_center(board, perspective_color)
            board.pop()
            if reply_score < worst_reply_score:
                worst_reply_score = reply_score
        board.pop()
        return worst_reply_score

    def choose_best_move(self, fen: str, difficulty: str) -> str:
        board = chess.Board(fen)
        legal_moves = sorted(board.legal_moves, key=lambda candidate: candidate.uci())
        if not legal_moves:
            raise EngineUnavailableError("No legal moves available for the current position.")

        if difficulty == AI_DIFFICULTY_BEGINNER:
            return legal_moves[0].uci()

        perspective_color = board.turn
        scorer = (
            self._score_two_ply
            if difficulty in (AI_DIFFICULTY_ADVANCED, AI_DIFFICULTY_MASTER)
            else self._score_one_ply
        )
        scored_moves = sorted(
            legal_moves,
            key=lambda candidate: (-scorer(board, candidate, perspective_color), candidate.uci()),
        )
        return scored_moves[0].uci()

    def analyze_position(self, fen: str, multipv: int = AI_ANALYSIS_TOP_MOVES) -> dict:
        board = chess.Board(fen)
        legal_moves = sorted(board.legal_moves, key=lambda candidate: candidate.uci())
        if not legal_moves:
            return _build_analysis_response(self.engine_name, [])

        scored = [(move, self._score_one_ply(board, move, chess.WHITE)) for move in legal_moves]
        reverse_sort = board.turn == chess.WHITE
        scored.sort(key=lambda item: (-item[1] if reverse_sort else item[1], item[0].uci()))

        best_moves = [
            {
                "uci": move.uci(),
                "san": board.san(move),
                "evaluation": _format_centipawns(score),
                "centipawns": score,
            }
            for move, score in scored[:multipv]
        ]
        return _build_analysis_response(self.engine_name, best_moves)


def build_chess_engine_client() -> IChessEngineClient:
    stockfish_client = StockfishEngineClient()
    if stockfish_client.is_available():
        return stockfish_client
    return MockChessEngineClient()


def choose_move_with_fallback(
    engine_client: IChessEngineClient,
    fen: str,
    difficulty: str,
) -> tuple[str, str]:
    try:
        return engine_client.choose_best_move(fen, difficulty), engine_client.engine_name
    except EngineUnavailableError:
        fallback_client = MockChessEngineClient()
        return fallback_client.choose_best_move(fen, difficulty), fallback_client.engine_name


def analyze_with_fallback(
    engine_client: IChessEngineClient,
    fen: str,
    multipv: int = AI_ANALYSIS_TOP_MOVES,
) -> dict:
    try:
        return engine_client.analyze_position(fen, multipv=multipv)
    except EngineUnavailableError:
        return MockChessEngineClient().analyze_position(fen, multipv=multipv)


def analyze_batch_with_fallback(
    engine_client: IChessEngineClient,
    fens: list[str],
) -> list[dict]:
    try:
        return engine_client.analyze_positions_batch(fens)
    except EngineUnavailableError:
        return MockChessEngineClient().analyze_positions_batch(fens)
