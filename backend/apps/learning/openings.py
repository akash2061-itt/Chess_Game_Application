from typing import Sequence

import chess
from django.db.models import Q, Sum
from rest_framework.exceptions import NotFound

from config.chess_constants import CENTER_SQUARES, PIECE_NAMES as PIECE_LABELS

from .external_openings import (
    ExternalOpeningsImporter,
    classify_opening_family,
    classify_opening_level,
    classify_opening_side,
)
from .models import Opening

DEFAULT_OPENINGS_PAGE_SIZE = 24
MAX_OPENINGS_PAGE_SIZE = 100

STARTING_POSITION = {
    "eco": "A00",
    "name": "Starting Position",
    "summary": "Control the center, develop knights and bishops, and castle early.",
}

FALLBACK_OPENINGS = (
    ("B00", "King's Pawn Opening", ("e2e4",)),
    ("C20", "King's Pawn Game", ("e2e4", "e7e5")),
    ("C44", "King's Pawn: Two Knights", ("e2e4", "e7e5", "g1f3", "b8c6")),
    ("C50", "Italian Game", ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4")),
    ("C60", "Ruy Lopez", ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5")),
    ("B20", "Sicilian Defense", ("e2e4", "c7c5")),
    ("C00", "French Defense", ("e2e4", "e7e6")),
    ("B10", "Caro-Kann Defense", ("e2e4", "c7c6")),
    ("A40", "Queen's Pawn Opening", ("d2d4",)),
    ("D06", "Queen's Gambit", ("d2d4", "d7d5", "c2c4")),
)

OPENING_ENTRIES = tuple(
    {"eco": eco, "name": name, "moves": moves}
    for eco, name, moves in FALLBACK_OPENINGS
)


def _replay_board(move_history_uci: Sequence[str]) -> chess.Board:
    board = chess.Board()
    for uci_move in move_history_uci:
        try:
            parsed_move = chess.Move.from_uci(uci_move.strip().lower())
        except ValueError:
            break
        if parsed_move not in board.legal_moves:
            break
        board.push(parsed_move)
    return board


def _build_dynamic_summary(name: str, family: str, side: str, ply_count: int) -> str:
    return f"{family} opening line ({ply_count} plies) studied primarily for {side.title()}: {name}."


def _build_coach_note_for_move(
    board_before: chess.Board,
    move: chess.Move,
    san: str,
    *,
    is_final_step: bool,
    opening_name: str,
    opening_summary: str,
) -> str:
    side = "White" if board_before.turn == chess.WHITE else "Black"
    piece = board_before.piece_at(move.from_square)
    piece_label = PIECE_LABELS.get(piece.piece_type, "piece") if piece else "piece"
    is_capture = board_before.is_capture(move)

    board_after = board_before.copy()
    board_after.push(move)

    reasons: list[str] = []
    if board_before.is_castling(move):
        reasons.append(f"{side} castles to tuck the king away safely and activate the rook.")
    elif is_capture:
        captured = board_before.piece_at(move.to_square)
        captured_label = PIECE_LABELS.get(captured.piece_type, "pawn") if captured else "pawn"
        reasons.append(
            f"{side} plays {san}, capturing the {captured_label} to reshape the center and open lines."
        )
    elif piece and piece.piece_type == chess.PAWN:
        if move.to_square in CENTER_SQUARES:
            reasons.append(
                f"{side} stakes a direct claim in the center with {san} and opens diagonals for piece development."
            )
        elif chess.square_file(move.to_square) in (1, 6) and chess.square_rank(move.to_square) in (2, 5):
            reasons.append(
                f"{side} prepares a fianchetto with {san} so the bishop can slice across the long diagonal."
            )
        else:
            reasons.append(
                f"{side} plays {san} to support central pawn tension and control key squares."
            )
    elif piece and piece.piece_type in (chess.KNIGHT, chess.BISHOP):
        attacked_enemies = [
            sq
            for sq in board_after.attacks(move.to_square)
            if (target := board_after.piece_at(sq)) is not None and target.color != board_before.turn
        ]
        if move.to_square in (chess.F7, chess.C4, chess.B5, chess.F2, chess.C5, chess.B4):
            reasons.append(
                f"{side} develops the {piece_label} actively with {san}, pressuring sensitive opening squares."
            )
        elif attacked_enemies:
            reasons.append(
                f"{side} develops the {piece_label} with {san}, bringing a new piece into play while creating threats."
            )
        else:
            reasons.append(
                f"{side} develops the {piece_label} toward the center with {san} to speed up castling."
            )
    else:
        reasons.append(f"{side} plays {san}, improving {piece_label} coordination.")

    if board_after.is_check():
        reasons.append("This gives check and forces an immediate reply.")

    center_controlled = sum(
        1 for sq in CENTER_SQUARES if board_after.is_attacked_by(board_before.turn, sq)
    )
    if center_controlled >= 2 and not is_final_step:
        reasons.append(f"{side} now eyes {center_controlled} of the 4 key central squares.")

    if is_final_step:
        reasons.append(f"This reaches {opening_name}: {opening_summary}")

    return " ".join(reasons)


def _build_move_steps(
    moves_uci: Sequence[str],
    *,
    opening_name: str,
    opening_summary: str,
) -> list[dict]:
    board = chess.Board()
    steps: list[dict] = []
    total = len(moves_uci)
    for index, uci_move in enumerate(moves_uci):
        parsed_move = chess.Move.from_uci(uci_move)
        san = board.san(parsed_move)
        color = "WHITE" if board.turn == chess.WHITE else "BLACK"
        move_number = board.fullmove_number
        coach_note = _build_coach_note_for_move(
            board,
            parsed_move,
            san,
            is_final_step=index == total - 1,
            opening_name=opening_name,
            opening_summary=opening_summary,
        )
        board.push(parsed_move)
        steps.append(
            {
                "ply": index + 1,
                "move_number": move_number,
                "color": color,
                "uci": uci_move,
                "san": san,
                "fen_after": board.fen(),
                "coach_note": coach_note,
            }
        )
    return steps


def _fallback_records() -> list[dict]:
    records: list[dict] = []
    for index, (eco, name, moves) in enumerate(FALLBACK_OPENINGS, start=1):
        board = chess.Board()
        moves_san = []
        for uci in moves:
            parsed = chess.Move.from_uci(uci)
            moves_san.append(board.san(parsed))
            board.push(parsed)
        family = classify_opening_family(moves)
        side = classify_opening_side(name, len(moves))
        level = classify_opening_level(len(moves))
        records.append(
            {
                "id": -index,
                "eco": eco,
                "name": name,
                "moves_key": " ".join(moves),
                "moves": list(moves),
                "moves_san": moves_san,
                "fen": board.fen(),
                "ply_count": len(moves),
                "family": family,
                "side": side,
                "level": level,
                "source": "FALLBACK",
                "summary": _build_dynamic_summary(name, family, side, len(moves)),
            }
        )
    return records


def _serialize_opening_model(opening: Opening) -> dict:
    return {
        "id": opening.id,
        "eco": opening.eco,
        "name": opening.name,
        "moves_key": opening.moves_key,
        "moves": opening.moves_uci,
        "moves_san": opening.moves_san,
        "fen": opening.fen,
        "ply_count": opening.ply_count,
        "family": opening.family,
        "side": opening.side,
        "level": opening.level,
        "source": opening.source,
        "summary": _build_dynamic_summary(
            opening.name,
            opening.family,
            opening.side,
            opening.ply_count,
        ),
    }


def ensure_openings_loaded() -> bool:
    if Opening.objects.exists():
        return True
    result = ExternalOpeningsImporter().sync_openings()
    return result["total"] > 0


def sync_openings_from_external() -> dict:
    return ExternalOpeningsImporter().sync_openings()


def _find_child_moves_db(normalized: tuple[str, ...]) -> list[dict]:
    board = _replay_board(normalized)
    target_ply = len(normalized) + 1
    queryset = Opening.objects.filter(ply_count=target_ply)
    if normalized:
        prefix_key = " ".join(normalized) + " "
        queryset = queryset.filter(moves_key__startswith=prefix_key)
    continuations: list[dict] = []
    seen = set()
    for candidate in queryset.order_by("eco", "name")[:40]:
        next_uci = candidate.moves_uci[-1] if candidate.moves_uci else ""
        if not next_uci or next_uci in seen:
            continue
        try:
            parsed = chess.Move.from_uci(next_uci)
        except ValueError:
            continue
        if parsed not in board.legal_moves:
            continue
        seen.add(next_uci)
        continuations.append(
            {
                "id": candidate.id,
                "uci": next_uci,
                "san": board.san(parsed),
                "opening_name": candidate.name,
                "eco": candidate.eco,
            }
        )
    return continuations


def _find_child_moves_fallback(normalized: tuple[str, ...]) -> list[dict]:
    board = _replay_board(normalized)
    continuations: list[dict] = []
    seen = set()
    for entry in _fallback_records():
        entry_moves = tuple(entry["moves"])
        if len(entry_moves) != len(normalized) + 1:
            continue
        if entry_moves[: len(normalized)] != normalized:
            continue
        next_uci = entry_moves[-1]
        if next_uci in seen:
            continue
        parsed = chess.Move.from_uci(next_uci)
        if parsed not in board.legal_moves:
            continue
        seen.add(next_uci)
        continuations.append(
            {
                "id": entry["id"],
                "uci": next_uci,
                "san": board.san(parsed),
                "opening_name": entry["name"],
                "eco": entry["eco"],
            }
        )
    return continuations


def is_book_move(move_history_uci_before: Sequence[str], candidate_uci: str) -> bool:
    normalized = tuple(move.strip().lower() for move in move_history_uci_before)
    next_key = " ".join((*normalized, candidate_uci.strip().lower()))
    if Opening.objects.exists():
        return Opening.objects.filter(moves_key=next_key).exists()
    return any(entry["moves_key"] == next_key for entry in _fallback_records())


def identify_opening(move_history_uci: Sequence[str]) -> dict:
    normalized = tuple(move.strip().lower() for move in move_history_uci)
    if Opening.objects.exists():
        prefix_keys = [" ".join(normalized[:length]) for length in range(len(normalized), 0, -1)]
        matches = {
            item.moves_key: item
            for item in Opening.objects.filter(moves_key__in=prefix_keys)
        }
        matched = None
        for key in prefix_keys:
            if key in matches:
                matched = matches[key]
                break
        exact_key = " ".join(normalized)
        is_exact = bool(normalized) and exact_key in matches
        book_moves = _find_child_moves_db(normalized)
        if matched is not None:
            return {
                "eco": matched.eco,
                "name": matched.name,
                "summary": _build_dynamic_summary(
                    matched.name,
                    matched.family,
                    matched.side,
                    matched.ply_count,
                ),
                "is_book_position": is_exact,
                "book_moves": book_moves,
            }
        return {
            **STARTING_POSITION,
            "is_book_position": len(normalized) == 0,
            "book_moves": book_moves,
        }

    records_by_key = {entry["moves_key"]: entry for entry in _fallback_records()}
    matched_entry = None
    for length in range(len(normalized), 0, -1):
        key = " ".join(normalized[:length])
        if key in records_by_key:
            matched_entry = records_by_key[key]
            break
    is_exact = len(normalized) == 0 or (" ".join(normalized) in records_by_key)
    base = matched_entry or STARTING_POSITION
    return {
        "eco": base["eco"],
        "name": base["name"],
        "summary": base["summary"],
        "is_book_position": is_exact,
        "book_moves": _find_child_moves_fallback(normalized),
    }


def _enrich_opening_detail(record: dict, *, use_db: bool) -> dict:
    moves_tuple = tuple(record["moves"])
    steps = _build_move_steps(
        moves_tuple,
        opening_name=record["name"],
        opening_summary=record["summary"],
    )
    child_moves = (
        _find_child_moves_db(moves_tuple)
        if use_db
        else _find_child_moves_fallback(moves_tuple)
    )
    return {
        **record,
        "move_steps": steps,
        "child_moves": child_moves,
        "coach_intro": (
            f"{record['name']} ({record['eco']}) is a {record['level'].lower()} "
            f"{record['family']} line typically studied for {record['side'].title()}. "
            f"{record['summary']}"
        ),
        "is_book_position": True,
    }


def get_opening_detail(opening_id: int) -> dict:
    if opening_id < 0:
        for entry in _fallback_records():
            if entry["id"] == opening_id:
                return _enrich_opening_detail(entry, use_db=False)
        raise NotFound("Opening not found.")
    try:
        opening = Opening.objects.get(pk=opening_id)
    except Opening.DoesNotExist:
        raise NotFound("Opening not found.")
    return _enrich_opening_detail(_serialize_opening_model(opening), use_db=True)


def list_openings_library(
    *,
    query: str = "",
    side: str = "",
    level: str = "",
    family: str = "",
    limit: int = DEFAULT_OPENINGS_PAGE_SIZE,
    offset: int = 0,
) -> dict:
    bounded_limit = max(1, min(int(limit), MAX_OPENINGS_PAGE_SIZE))
    bounded_offset = max(0, int(offset))

    if ensure_openings_loaded():
        base_qs = Opening.objects.all()
        total_archive_count = base_qs.count()
        total_book_plies = base_qs.aggregate(total=Sum("ply_count"))["total"] or 0
        filtered = base_qs
        normalized_side = side.strip().upper()
        if normalized_side in ("WHITE", "BLACK"):
            filtered = filtered.filter(side=normalized_side)
        if level.strip() and level.strip().upper() != "ALL":
            filtered = filtered.filter(level__iexact=level.strip())
        if family.strip() and family.strip().upper() != "ALL":
            filtered = filtered.filter(family__iexact=family.strip())
        cleaned_query = query.strip()
        if cleaned_query:
            filtered = filtered.filter(
                Q(name__icontains=cleaned_query)
                | Q(eco__icontains=cleaned_query)
                | Q(pgn__icontains=cleaned_query)
            )
        matching_count = filtered.count()
        page_items = [
            _serialize_opening_model(item)
            for item in filtered[bounded_offset : bounded_offset + bounded_limit]
        ]
        return {
            "openings": page_items,
            "total_count": matching_count,
            "archive_count": total_archive_count,
            "total_book_plies": total_book_plies,
            "limit": bounded_limit,
            "offset": bounded_offset,
            "has_more": bounded_offset + len(page_items) < matching_count,
            "source": "LICHESS_ECO",
        }

    records = _fallback_records()
    total_archive_count = len(records)
    total_book_plies = sum(item["ply_count"] for item in records)
    filtered_list = records
    if side.strip().upper() in ("WHITE", "BLACK"):
        filtered_list = [item for item in filtered_list if item["side"] == side.strip().upper()]
    if level.strip() and level.strip().upper() != "ALL":
        filtered_list = [item for item in filtered_list if item["level"].lower() == level.strip().lower()]
    if family.strip() and family.strip().upper() != "ALL":
        filtered_list = [item for item in filtered_list if item["family"].lower() == family.strip().lower()]
    cleaned_query = query.strip().lower()
    if cleaned_query:
        filtered_list = [
            item
            for item in filtered_list
            if cleaned_query in item["name"].lower()
            or cleaned_query in item["eco"].lower()
            or cleaned_query in " ".join(item["moves_san"]).lower()
        ]
    page_items = filtered_list[bounded_offset : bounded_offset + bounded_limit]
    return {
        "openings": page_items,
        "total_count": len(filtered_list),
        "archive_count": total_archive_count,
        "total_book_plies": total_book_plies,
        "limit": bounded_limit,
        "offset": bounded_offset,
        "has_more": bounded_offset + len(page_items) < len(filtered_list),
        "source": "FALLBACK",
    }
