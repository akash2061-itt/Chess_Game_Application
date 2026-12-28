from typing import Sequence

import chess

OPENING_ENTRIES = (
    {
        "eco": "A00",
        "name": "Starting Position",
        "moves": (),
        "summary": "Control the center, develop knights and bishops, and castle early.",
    },
    {
        "eco": "B00",
        "name": "King's Pawn Opening",
        "moves": ("e2e4",),
        "summary": "Claims central space and opens lines for the bishop and queen.",
    },
    {
        "eco": "C20",
        "name": "King's Pawn Game",
        "moves": ("e2e4", "e7e5"),
        "summary": "Classical symmetrical battle for the center.",
    },
    {
        "eco": "C40",
        "name": "King's Knight Opening",
        "moves": ("e2e4", "e7e5", "g1f3"),
        "summary": "Develops a knight toward the center and attacks e5.",
    },
    {
        "eco": "C42",
        "name": "Petrov's Defense",
        "moves": ("e2e4", "e7e5", "g1f3", "g8f6"),
        "summary": "Solid symmetrical counterattack against White's e4 pawn.",
    },
    {
        "eco": "C44",
        "name": "King's Pawn: Two Knights",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6"),
        "summary": "Both sides develop knights naturally before choosing bishop squares.",
    },
    {
        "eco": "C45",
        "name": "Scotch Game",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "d2d4"),
        "summary": "Immediate central pawn break challenging Black's e5 pawn.",
    },
    {
        "eco": "C50",
        "name": "Italian Game",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4"),
        "summary": "Targets the sensitive f7 square and prepares fast kingside castling.",
    },
    {
        "eco": "C53",
        "name": "Italian Game: Giuoco Piano",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "f8c5"),
        "summary": "Quiet game focusing on steady center buildup and piece coordination.",
    },
    {
        "eco": "C55",
        "name": "Italian Game: Two Knights Defense",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "f1c4", "g8f6"),
        "summary": "Active counterattack on e4 leading to sharp tactical play.",
    },
    {
        "eco": "C60",
        "name": "Ruy Lopez",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5"),
        "summary": "Pressures Black's knight defending e5 for lasting positional edge.",
    },
    {
        "eco": "C65",
        "name": "Ruy Lopez: Berlin Defense",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "g8f6"),
        "summary": "Ultra-solid defense aiming for an early queen trade or endgame.",
    },
    {
        "eco": "C70",
        "name": "Ruy Lopez: Morphy Defense",
        "moves": ("e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6"),
        "summary": "Tests the Spanish bishop immediately before completing development.",
    },
    {
        "eco": "B20",
        "name": "Sicilian Defense",
        "moves": ("e2e4", "c7c5"),
        "summary": "Asymmetrical fight for the d4 square and queenside counterplay.",
    },
    {
        "eco": "B22",
        "name": "Sicilian Defense: Alapin Variation",
        "moves": ("e2e4", "c7c5", "c2c3"),
        "summary": "Prepares d4 with a pawn to keep a strong central pawn duo.",
    },
    {
        "eco": "B23",
        "name": "Sicilian Defense: Closed Variation",
        "moves": ("e2e4", "c7c5", "b1c3"),
        "summary": "Avoids main open lines in favor of a gradual kingside attack.",
    },
    {
        "eco": "B30",
        "name": "Sicilian Defense: Open",
        "moves": ("e2e4", "c7c5", "g1f3"),
        "summary": "Prepares d2-d4 to open central files for active piece play.",
    },
    {
        "eco": "B50",
        "name": "Sicilian Defense: Classical Setup",
        "moves": ("e2e4", "c7c5", "g1f3", "d7d6"),
        "summary": "Controls e5 and keeps flexible options for Black's minor pieces.",
    },
    {
        "eco": "B54",
        "name": "Open Sicilian",
        "moves": ("e2e4", "c7c5", "g1f3", "d7d6", "d2d4"),
        "summary": "Opens the center immediately for sharp tactical battle.",
    },
    {
        "eco": "B90",
        "name": "Sicilian Defense: Najdorf",
        "moves": ("e2e4", "c7c5", "g1f3", "d7d6", "d2d4", "c5d4", "f3d4", "g8f6", "b1c3", "a7a6"),
        "summary": "Prevents Bb5 and prepares ...e5 or queenside expansion with ...b5.",
    },
    {
        "eco": "C00",
        "name": "French Defense",
        "moves": ("e2e4", "e7e6"),
        "summary": "Prepares a solid ...d5 challenge to White's e4 pawn.",
    },
    {
        "eco": "C02",
        "name": "French Defense: Advance Variation",
        "moves": ("e2e4", "e7e6", "d2d4", "d7d5", "e4e5"),
        "summary": "Gains kingside space while Black targets the d4 pawn chain.",
    },
    {
        "eco": "C15",
        "name": "French Defense: Winawer Variation",
        "moves": ("e2e4", "e7e6", "d2d4", "d7d5", "b1c3", "f8b4"),
        "summary": "Pins the c3 knight to create immediate imbalance.",
    },
    {
        "eco": "B10",
        "name": "Caro-Kann Defense",
        "moves": ("e2e4", "c7c6"),
        "summary": "Supports ...d5 without blocking the light-squared bishop.",
    },
    {
        "eco": "B12",
        "name": "Caro-Kann Defense: Advance",
        "moves": ("e2e4", "c7c6", "d2d4", "d7d5", "e4e5"),
        "summary": "Space advantage for White; Black develops the c8 bishop outside the chain.",
    },
    {
        "eco": "B01",
        "name": "Scandinavian Defense",
        "moves": ("e2e4", "d7d5"),
        "summary": "Immediate central pawn clash aiming to open lines quickly.",
    },
    {
        "eco": "A40",
        "name": "Queen's Pawn Opening",
        "moves": ("d2d4",),
        "summary": "Solid central claim with backed-up queen protection.",
    },
    {
        "eco": "D00",
        "name": "Queen's Pawn: Closed Game",
        "moves": ("d2d4", "d7d5"),
        "summary": "Balanced struggle for central dark squares.",
    },
    {
        "eco": "D02",
        "name": "London System",
        "moves": ("d2d4", "d7d5", "c1f4"),
        "summary": "Reliable pyramid pawn structure with active dark-squared bishop.",
    },
    {
        "eco": "D06",
        "name": "Queen's Gambit",
        "moves": ("d2d4", "d7d5", "c2c4"),
        "summary": "Offers a flank pawn to deflect Black's central d5 pawn.",
    },
    {
        "eco": "D10",
        "name": "Queen's Gambit: Slav Defense",
        "moves": ("d2d4", "d7d5", "c2c4", "c7c6"),
        "summary": "Supports d5 with a pawn while keeping the c8 bishop free.",
    },
    {
        "eco": "D20",
        "name": "Queen's Gambit Accepted",
        "moves": ("d2d4", "d7d5", "c2c4", "d5c4"),
        "summary": "Takes the c4 pawn and focuses on fast central piece activity.",
    },
    {
        "eco": "D30",
        "name": "Queen's Gambit Declined",
        "moves": ("d2d4", "d7d5", "c2c4", "e7e6"),
        "summary": "Solid classical defense reinforcing d5.",
    },
    {
        "eco": "A45",
        "name": "Indian Defense",
        "moves": ("d2d4", "g8f6"),
        "summary": "Flexible knight development controlling e4 and d5.",
    },
    {
        "eco": "E60",
        "name": "King's Indian Defense",
        "moves": ("d2d4", "g8f6", "c2c4", "g7g6", "b1c3", "f8g7"),
        "summary": "Hypermodern setup letting White build a center before striking back.",
    },
    {
        "eco": "E20",
        "name": "Nimzo-Indian Defense",
        "moves": ("d2d4", "g8f6", "c2c4", "e7e6", "b1c3", "f8b4"),
        "summary": "Pins the c3 knight to fight for control of e4.",
    },
    {
        "eco": "A10",
        "name": "English Opening",
        "moves": ("c2c4",),
        "summary": "Flank opening fighting for d5 from the side.",
    },
    {
        "eco": "A20",
        "name": "English Opening: Reversed Sicilian",
        "moves": ("c2c4", "e7e5"),
        "summary": "White plays a Sicilian structure with an extra tempo.",
    },
    {
        "eco": "A04",
        "name": "Reti Opening",
        "moves": ("g1f3",),
        "summary": "Flexible hypermodern opening controlling e5 and d4.",
    },
)

OPENINGS_BY_MOVES = {entry["moves"]: entry for entry in OPENING_ENTRIES}


def _replay_board(move_history_uci: Sequence[str]) -> chess.Board:
    board = chess.Board()
    for uci_move in move_history_uci:
        parsed_move = chess.Move.from_uci(uci_move.strip().lower())
        if parsed_move not in board.legal_moves:
            break
        board.push(parsed_move)
    return board


def is_book_move(move_history_uci_before: Sequence[str], candidate_uci: str) -> bool:
    normalized = tuple(move.strip().lower() for move in move_history_uci_before)
    next_sequence = (*normalized, candidate_uci.strip().lower())
    return next_sequence in OPENINGS_BY_MOVES


def identify_opening(move_history_uci: Sequence[str]) -> dict:
    normalized = tuple(move.strip().lower() for move in move_history_uci)
    matched_entry = OPENINGS_BY_MOVES[()]
    for prefix_length in range(len(normalized), 0, -1):
        prefix = normalized[:prefix_length]
        if prefix in OPENINGS_BY_MOVES:
            matched_entry = OPENINGS_BY_MOVES[prefix]
            break

    is_exact_book_position = normalized in OPENINGS_BY_MOVES
    board = _replay_board(normalized)
    book_moves = []
    seen_next_uci = set()

    for entry in OPENING_ENTRIES:
        entry_moves = entry["moves"]
        if len(entry_moves) != len(normalized) + 1:
            continue
        if entry_moves[: len(normalized)] != normalized:
            continue
        next_uci = entry_moves[-1]
        if next_uci in seen_next_uci:
            continue
        try:
            parsed_move = chess.Move.from_uci(next_uci)
        except ValueError:
            continue
        if parsed_move not in board.legal_moves:
            continue
        seen_next_uci.add(next_uci)
        book_moves.append(
            {
                "uci": next_uci,
                "san": board.san(parsed_move),
                "opening_name": entry["name"],
                "eco": entry["eco"],
            }
        )

    return {
        "eco": matched_entry["eco"],
        "name": matched_entry["name"],
        "summary": matched_entry["summary"],
        "is_book_position": is_exact_book_position,
        "book_moves": book_moves,
    }


def list_openings_library() -> list[dict]:
    return [
        {
            "eco": entry["eco"],
            "name": entry["name"],
            "summary": entry["summary"],
            "moves": list(entry["moves"]),
        }
        for entry in OPENING_ENTRIES
        if len(entry["moves"]) > 0
    ]
