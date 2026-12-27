import io
import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass

import chess
import chess.pgn

from .models import Puzzle

LICHESS_DAILY_URL = "https://lichess.org/api/puzzle/daily"
CHESSCOM_RANDOM_URL = "https://api.chess.com/pub/puzzle/random"
CHESSCOM_DAILY_URL = "https://api.chess.com/pub/puzzle"
HTTP_TIMEOUT_SECONDS = 6
HTTP_USER_AGENT = "ChessArenaApp/1.0 (+local-learning)"


@dataclass(frozen=True)
class ExternalPuzzleSpec:
    title: str
    fen: str
    solution_uci: tuple[str, ...]
    difficulty: str
    theme: str
    hint: str
    source: str


class IJsonHttpClient(ABC):
    @abstractmethod
    def get_json(self, url: str) -> dict | None:
        raise NotImplementedError


class UrllibJsonHttpClient(IJsonHttpClient):
    def __init__(
        self,
        *,
        timeout_seconds: int = HTTP_TIMEOUT_SECONDS,
        user_agent: str = HTTP_USER_AGENT,
    ):
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent

    def get_json(self, url: str) -> dict | None:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                if response.status != 200:
                    return None
                parsed = json.loads(response.read().decode("utf-8"))
                return parsed if isinstance(parsed, dict) else None
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError):
            return None


def _rating_to_difficulty(rating: int | None) -> str:
    if rating is None:
        return Puzzle.Difficulty.INTERMEDIATE
    if rating < 1300:
        return Puzzle.Difficulty.BEGINNER
    if rating < 1800:
        return Puzzle.Difficulty.INTERMEDIATE
    return Puzzle.Difficulty.ADVANCED


def _format_theme_label(raw_themes: list[str] | None) -> str:
    if not raw_themes:
        return "Tactics"
    primary = raw_themes[0]
    cleaned = "".join(f" {ch}" if ch.isupper() else ch for ch in primary).strip()
    return cleaned.title() if cleaned else "Tactics"


def _validate_solution_line(board: chess.Board, moves: list[chess.Move]) -> tuple[str, ...] | None:
    sandbox_board = board.copy()
    validated: list[str] = []
    for move in moves:
        if move not in sandbox_board.legal_moves:
            return None
        sandbox_board.push(move)
        validated.append(move.uci())
    return tuple(validated) if validated else None


def persist_unique_puzzle(
    *,
    title: str,
    fen: str,
    solution_uci: list[str],
    difficulty: str,
    theme: str,
    hint: str,
    existing_fens: set[str],
    existing_titles: set[str],
) -> Puzzle | None:
    if fen in existing_fens:
        return None
    unique_title = title
    if unique_title in existing_titles:
        suffix = 2
        while f"{title} #{suffix}" in existing_titles:
            suffix += 1
        unique_title = f"{title} #{suffix}"
    puzzle = Puzzle.objects.create(
        title=unique_title,
        fen=fen,
        solution_uci=solution_uci,
        difficulty=difficulty,
        theme=theme,
        hint=hint,
    )
    existing_fens.add(fen)
    existing_titles.add(unique_title)
    return puzzle


class ExternalPuzzleProvider(ABC):
    source_name: str = "EXTERNAL"

    def __init__(self, endpoint_url: str, http_client: IJsonHttpClient | None = None):
        self.endpoint_url = endpoint_url
        self.http_client = http_client or UrllibJsonHttpClient()

    @abstractmethod
    def parse_payload(self, payload: dict) -> ExternalPuzzleSpec | None:
        raise NotImplementedError

    def fetch_puzzle(self) -> ExternalPuzzleSpec | None:
        payload = self.http_client.get_json(self.endpoint_url)
        if not isinstance(payload, dict):
            return None
        try:
            return self.parse_payload(payload)
        except (KeyError, TypeError, ValueError):
            return None


class LichessDailyPuzzleProvider(ExternalPuzzleProvider):
    source_name = "LICHESS"

    def __init__(
        self,
        endpoint_url: str = LICHESS_DAILY_URL,
        http_client: IJsonHttpClient | None = None,
    ):
        super().__init__(endpoint_url, http_client=http_client)

    def parse_payload(self, payload: dict) -> ExternalPuzzleSpec | None:
        puzzle_data = payload.get("puzzle") or {}
        game_data = payload.get("game") or {}
        pgn_text = game_data.get("pgn") or ""
        solution_raw = puzzle_data.get("solution") or []
        initial_ply = puzzle_data.get("initialPly")
        if not pgn_text or not solution_raw or initial_ply is None:
            return None

        game = chess.pgn.read_game(io.StringIO(pgn_text))
        if game is None:
            return None

        moves = list(game.mainline_moves())
        if len(moves) < initial_ply:
            return None

        board = chess.Board()
        for move in moves[:initial_ply]:
            board.push(move)

        first_expected = chess.Move.from_uci(solution_raw[0])
        if first_expected not in board.legal_moves and len(moves) > initial_ply:
            board.push(moves[initial_ply])

        solution_moves = [chess.Move.from_uci(uci) for uci in solution_raw]
        validated_solution = _validate_solution_line(board, solution_moves)
        if validated_solution is None:
            return None

        theme = _format_theme_label(puzzle_data.get("themes"))
        difficulty = _rating_to_difficulty(puzzle_data.get("rating"))
        puzzle_id = puzzle_data.get("id", "Daily")
        side = "White" if board.turn == chess.WHITE else "Black"
        return ExternalPuzzleSpec(
            title=f"Lichess #{puzzle_id}",
            fen=board.fen(),
            solution_uci=validated_solution,
            difficulty=difficulty,
            theme=theme,
            hint=f"{side} to move — look for a {theme.lower()} motif (Rating {puzzle_data.get('rating', '?')}).",
            source=self.source_name,
        )


class ChessComRandomPuzzleProvider(ExternalPuzzleProvider):
    source_name = "CHESSCOM"

    def __init__(
        self,
        endpoint_url: str = CHESSCOM_RANDOM_URL,
        http_client: IJsonHttpClient | None = None,
    ):
        super().__init__(endpoint_url, http_client=http_client)

    def parse_payload(self, payload: dict) -> ExternalPuzzleSpec | None:
        fen = (payload.get("fen") or "").strip()
        pgn_text = (payload.get("pgn") or "").strip()
        title = (payload.get("title") or "Tactical Puzzle").strip()
        if not fen or not pgn_text:
            return None

        board = chess.Board(fen)
        game = chess.pgn.read_game(io.StringIO(pgn_text))
        if game is None:
            return None

        validated_solution = _validate_solution_line(board, list(game.mainline_moves()))
        if validated_solution is None:
            return None

        end_board = board.copy()
        for uci in validated_solution:
            end_board.push(chess.Move.from_uci(uci))

        ply_count = len(validated_solution)
        difficulty = (
            Puzzle.Difficulty.BEGINNER
            if ply_count <= 2
            else Puzzle.Difficulty.INTERMEDIATE
            if ply_count <= 5
            else Puzzle.Difficulty.ADVANCED
        )
        theme = "Mate in 1" if ply_count == 1 and end_board.is_checkmate() else "Tactics"
        side = "White" if board.turn == chess.WHITE else "Black"
        return ExternalPuzzleSpec(
            title=title[:115],
            fen=board.fen(),
            solution_uci=validated_solution,
            difficulty=difficulty,
            theme=theme,
            hint=f"{side} to move — calculate a forcing {ply_count}-ply sequence.",
            source=self.source_name,
        )


class ExternalPuzzleImporter:
    def __init__(
        self,
        providers: tuple[ExternalPuzzleProvider, ...] | None = None,
        repeat_provider: ExternalPuzzleProvider | None = None,
        http_client: IJsonHttpClient | None = None,
    ):
        shared_client = http_client or UrllibJsonHttpClient()
        self.providers = providers or (
            LichessDailyPuzzleProvider(http_client=shared_client),
            ChessComRandomPuzzleProvider(CHESSCOM_DAILY_URL, http_client=shared_client),
        )
        self.repeat_provider = repeat_provider or ChessComRandomPuzzleProvider(
            CHESSCOM_RANDOM_URL,
            http_client=shared_client,
        )

    def _try_save(
        self,
        spec: ExternalPuzzleSpec | None,
        existing_fens: set[str],
        existing_titles: set[str],
    ) -> Puzzle | None:
        if spec is None:
            return None
        return persist_unique_puzzle(
            title=spec.title,
            fen=spec.fen,
            solution_uci=list(spec.solution_uci),
            difficulty=spec.difficulty,
            theme=spec.theme,
            hint=spec.hint,
            existing_fens=existing_fens,
            existing_titles=existing_titles,
        )

    def import_unique_puzzles(self, *, count: int = 5) -> list[Puzzle]:
        existing_fens = set(Puzzle.objects.values_list("fen", flat=True))
        existing_titles = set(Puzzle.objects.values_list("title", flat=True))
        imported: list[Puzzle] = []
        attempts = 0
        max_attempts = max(count * 3, 6)

        for provider in self.providers:
            if len(imported) >= count:
                break
            attempts += 1
            saved = self._try_save(provider.fetch_puzzle(), existing_fens, existing_titles)
            if saved is not None:
                imported.append(saved)

        while len(imported) < count and attempts < max_attempts:
            attempts += 1
            saved = self._try_save(self.repeat_provider.fetch_puzzle(), existing_fens, existing_titles)
            if saved is not None:
                imported.append(saved)

        return imported
