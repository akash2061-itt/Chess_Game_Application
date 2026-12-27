import re
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass

import chess

from .models import Opening

LICHESS_OPENINGS_BASE_URL = "https://raw.githubusercontent.com/lichess-org/chess-openings/master"
ECO_VOLUMES = ("a", "b", "c", "d", "e")
HTTP_TIMEOUT_SECONDS = 12
HTTP_USER_AGENT = "ChessArenaApp/1.0 (+local-learning)"
SOURCE_LICHESS_ECO = "LICHESS_ECO"
MAX_MOVES_KEY_LENGTH = 500


@dataclass(frozen=True)
class ExternalOpeningSpec:
    eco: str
    name: str
    pgn: str
    moves_key: str
    moves_uci: tuple[str, ...]
    moves_san: tuple[str, ...]
    fen: str
    ply_count: int
    family: str
    side: str
    level: str
    source: str = SOURCE_LICHESS_ECO


class ITextHttpClient(ABC):
    @abstractmethod
    def get_text(self, url: str) -> str | None:
        raise NotImplementedError


class UrllibTextHttpClient(ITextHttpClient):
    def __init__(
        self,
        *,
        timeout_seconds: int = HTTP_TIMEOUT_SECONDS,
        user_agent: str = HTTP_USER_AGENT,
    ):
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent

    def get_text(self, url: str) -> str | None:
        request = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.user_agent,
                "Accept": "text/plain",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                if response.status != 200:
                    return None
                return response.read().decode("utf-8")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, UnicodeDecodeError):
            return None


def classify_opening_family(moves_uci: tuple[str, ...] | list[str]) -> str:
    if not moves_uci:
        return "All"
    first_move = moves_uci[0]
    if first_move == "e2e4":
        return "1. e4"
    if first_move == "d2d4":
        return "1. d4"
    return "Flank"


def classify_opening_level(ply_count: int) -> str:
    if ply_count <= 4:
        return "Beginner"
    if ply_count <= 7:
        return "Intermediate"
    return "Advanced"


def classify_opening_side(name: str, ply_count: int) -> str:
    lowered = name.lower()
    if (
        "defense" in lowered
        or "defence" in lowered
        or "gambit accepted" in lowered
        or "gambit declined" in lowered
    ):
        return "BLACK"
    return "WHITE" if ply_count % 2 == 1 else "BLACK"


class OpeningDatasetProvider(ABC):
    source_name: str = SOURCE_LICHESS_ECO

    def __init__(self, http_client: ITextHttpClient | None = None):
        self.http_client = http_client or UrllibTextHttpClient()

    @abstractmethod
    def fetch_specs(self) -> list[ExternalOpeningSpec]:
        raise NotImplementedError


class LichessEcoTsvProvider(OpeningDatasetProvider):
    source_name = SOURCE_LICHESS_ECO

    def __init__(
        self,
        *,
        base_url: str = LICHESS_OPENINGS_BASE_URL,
        volumes: tuple[str, ...] = ECO_VOLUMES,
        http_client: ITextHttpClient | None = None,
    ):
        super().__init__(http_client=http_client)
        self.base_url = base_url.rstrip("/")
        self.volumes = volumes

    def parse_tsv(self, tsv_text: str) -> list[ExternalOpeningSpec]:
        specs: list[ExternalOpeningSpec] = []
        for raw_line in tsv_text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("eco\t"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                continue
            eco, name, pgn_text = parts[0].strip(), parts[1].strip(), parts[2].strip()
            if not eco or not name or not pgn_text:
                continue
            raw_tokens = re.sub(r"\d+\.+", " ", pgn_text).split()
            tokens = [tok for tok in raw_tokens if tok not in ("*", "1-0", "0-1", "1/2-1/2")]
            board = chess.Board()
            moves_uci: list[str] = []
            moves_san: list[str] = []
            valid = True
            for token in tokens:
                try:
                    move = board.parse_san(token)
                except ValueError:
                    valid = False
                    break
                if move not in board.legal_moves:
                    valid = False
                    break
                moves_san.append(board.san(move))
                moves_uci.append(move.uci())
                board.push(move)
            if not valid or not moves_uci:
                continue
            moves_key = " ".join(moves_uci)
            if len(moves_key) > MAX_MOVES_KEY_LENGTH:
                continue
            ply_count = len(moves_uci)
            specs.append(
                ExternalOpeningSpec(
                    eco=eco[:8],
                    name=name[:160],
                    pgn=pgn_text[:512],
                    moves_key=moves_key,
                    moves_uci=tuple(moves_uci),
                    moves_san=tuple(moves_san),
                    fen=board.fen(),
                    ply_count=ply_count,
                    family=classify_opening_family(moves_uci),
                    side=classify_opening_side(name, ply_count),
                    level=classify_opening_level(ply_count),
                    source=self.source_name,
                )
            )
        return specs

    def fetch_specs(self) -> list[ExternalOpeningSpec]:
        all_specs: list[ExternalOpeningSpec] = []
        for volume in self.volumes:
            tsv_text = self.http_client.get_text(f"{self.base_url}/{volume}.tsv")
            if tsv_text:
                all_specs.extend(self.parse_tsv(tsv_text))
        return all_specs


class ExternalOpeningsImporter:
    def __init__(
        self,
        provider: OpeningDatasetProvider | None = None,
        http_client: ITextHttpClient | None = None,
    ):
        self.provider = provider or LichessEcoTsvProvider(http_client=http_client)

    def sync_openings(self) -> dict:
        specs = self.provider.fetch_specs()
        existing_keys = set(Opening.objects.values_list("moves_key", flat=True))
        to_create: list[Opening] = []
        for spec in specs:
            if spec.moves_key in existing_keys:
                continue
            existing_keys.add(spec.moves_key)
            to_create.append(
                Opening(
                    eco=spec.eco,
                    name=spec.name,
                    pgn=spec.pgn,
                    moves_key=spec.moves_key,
                    moves_uci=list(spec.moves_uci),
                    moves_san=list(spec.moves_san),
                    fen=spec.fen,
                    ply_count=spec.ply_count,
                    family=spec.family,
                    side=spec.side,
                    level=spec.level,
                    source=spec.source,
                )
            )
        if to_create:
            Opening.objects.bulk_create(to_create, ignore_conflicts=True, batch_size=500)
        return {
            "imported": len(to_create),
            "total": Opening.objects.count(),
            "source": self.provider.source_name,
        }
