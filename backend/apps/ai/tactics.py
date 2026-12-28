import chess

from config.constants import (
    AI_MOVE_BEST,
    AI_MOVE_BRILLIANT,
    AI_MOVE_GOOD,
    AI_MOVE_GREAT,
    AI_MOVE_INACCURACY,
    AI_MOVE_MISTAKE,
    EVAL_MATE,
)

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100,
}

PIECE_NAMES = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
    chess.KING: "king",
}

CENTRAL_SQUARES = {
    chess.C4,
    chess.D4,
    chess.E4,
    chess.F4,
    chess.C5,
    chess.D5,
    chess.E5,
    chess.F5,
}
CENTRAL_FILE_INDICES = {2, 3, 4, 5}
OPENING_FULLMOVE_LIMIT = 10
ENDGAME_PIECE_THRESHOLD = 10
BACK_RANK_WHITE = 0
BACK_RANK_BLACK = 7


def _parse_legal_move(board: chess.Board, move_uci: str | None) -> chess.Move | None:
    if not move_uci:
        return None
    try:
        parsed_move = chess.Move.from_uci(move_uci)
    except ValueError:
        return None
    return parsed_move if parsed_move in board.legal_moves else None


def _board_after_move(board: chess.Board, move: chess.Move) -> chess.Board:
    next_board = board.copy()
    next_board.push(move)
    return next_board


def _captured_piece_type(board: chess.Board, move: chess.Move) -> int | None:
    if not board.is_capture(move):
        return None
    if board.is_en_passant(move):
        return chess.PAWN
    captured_piece = board.piece_at(move.to_square)
    return captured_piece.piece_type if captured_piece else chess.PAWN


def _lowest_attacker_value(board: chess.Board, attacker_color: bool, square: int) -> int | None:
    attackers = board.attackers(attacker_color, square)
    if not attackers:
        return None
    return min(
        PIECE_VALUES[board.piece_at(attacker_square).piece_type]
        for attacker_square in attackers
        if board.piece_at(attacker_square)
    )


def _is_square_vulnerable(board: chess.Board, square: int, owner_color: bool) -> bool:
    piece = board.piece_at(square)
    if not piece or piece.piece_type == chess.KING:
        return False
    opponent_color = not owner_color
    lowest_attacker_value = _lowest_attacker_value(board, opponent_color, square)
    if lowest_attacker_value is None:
        return False
    if not board.attackers(owner_color, square):
        return True
    return lowest_attacker_value < PIECE_VALUES[piece.piece_type]


def _find_highest_value_piece(
    board: chess.Board,
    target_color: bool,
    predicate,
) -> tuple[str, str] | None:
    candidates = [
        (PIECE_VALUES[piece.piece_type], square, PIECE_NAMES[piece.piece_type])
        for square, piece in board.piece_map().items()
        if piece.color == target_color
        and piece.piece_type not in (chess.PAWN, chess.KING)
        and predicate(square)
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    _, square, piece_name = candidates[0]
    return piece_name, chess.square_name(square)


def _find_most_vulnerable_piece(board: chess.Board, owner_color: bool) -> tuple[str, str] | None:
    return _find_highest_value_piece(
        board,
        owner_color,
        lambda square: _is_square_vulnerable(board, square, owner_color),
    )


def _find_undefended_target(board: chess.Board, player_color: bool) -> tuple[str, str] | None:
    opponent_color = not player_color
    return _find_highest_value_piece(
        board,
        opponent_color,
        lambda square: bool(board.attackers(player_color, square))
        and not board.attackers(opponent_color, square),
    )


def _find_fork_targets(board: chess.Board, attacker_square: int, mover_color: bool) -> list[str]:
    mover_piece = board.piece_at(attacker_square)
    if not mover_piece or mover_piece.piece_type == chess.KING:
        return []
    opponent_color = not mover_color
    mover_value = PIECE_VALUES[mover_piece.piece_type]
    targets = []
    for attacked_square in board.attacks(attacker_square):
        target_piece = board.piece_at(attacked_square)
        if not target_piece or target_piece.color != opponent_color or target_piece.piece_type == chess.PAWN:
            continue
        is_higher_or_royal = (
            target_piece.piece_type == chess.KING or PIECE_VALUES[target_piece.piece_type] > mover_value
        )
        is_undefended = not board.attackers(opponent_color, attacked_square)
        if is_higher_or_royal or is_undefended:
            targets.append((PIECE_VALUES[target_piece.piece_type], PIECE_NAMES[target_piece.piece_type]))
    targets.sort(key=lambda item: item[0], reverse=True)
    return [piece_name for _, piece_name in targets[:2]]


def _find_passed_pawn_square(board: chess.Board, side_color: bool) -> str | None:
    opponent_color = not side_color
    for pawn_square in board.pieces(chess.PAWN, side_color):
        pawn_file = chess.square_file(pawn_square)
        pawn_rank = chess.square_rank(pawn_square)
        is_blocked = any(
            abs(chess.square_file(opponent_square) - pawn_file) <= 1
            and (
                (side_color == chess.WHITE and chess.square_rank(opponent_square) > pawn_rank)
                or (side_color == chess.BLACK and chess.square_rank(opponent_square) < pawn_rank)
            )
            for opponent_square in board.pieces(chess.PAWN, opponent_color)
        )
        if not is_blocked:
            return chess.square_name(pawn_square)
    return None


def _find_attacked_undefended_pawn(board: chess.Board, owner_color: bool) -> str | None:
    opponent_color = not owner_color
    candidates = [
        (
            1 if (pawn_square in CENTRAL_SQUARES or chess.square_file(pawn_square) in CENTRAL_FILE_INDICES) else 0,
            pawn_square,
        )
        for pawn_square in board.pieces(chess.PAWN, owner_color)
        if board.attackers(opponent_color, pawn_square) and not board.attackers(owner_color, pawn_square)
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return chess.square_name(candidates[0][1])


def _describe_recommended_alternative(
    board_before_move: chess.Board,
    recommended_move_uci: str,
    recommended_move_notation: str,
    recommended_move_evaluation: str,
) -> str:
    recommended_move = _parse_legal_move(board_before_move, recommended_move_uci)
    if not recommended_move:
        return f"Playing {recommended_move_notation} was stronger."

    moved_piece = board_before_move.piece_at(recommended_move.from_square)
    captured_type = _captured_piece_type(board_before_move, recommended_move)
    board_after_recommended = _board_after_move(board_before_move, recommended_move)

    if board_after_recommended.is_checkmate() or recommended_move_evaluation.startswith(EVAL_MATE):
        return f"You missed a decisive attack — {recommended_move_notation} leads toward checkmate."
    if recommended_move.promotion:
        return f"{recommended_move_notation} promotes your pawn into a {PIECE_NAMES[recommended_move.promotion]}."
    if captured_type is not None:
        return f"You could have won a {PIECE_NAMES[captured_type]} with {recommended_move_notation}."
    if board_before_move.is_castling(recommended_move):
        return f"Castling with {recommended_move_notation} would tuck your king safely away."
    if moved_piece and _is_square_vulnerable(board_before_move, recommended_move.from_square, board_before_move.turn):
        return f"{recommended_move_notation} moves your {PIECE_NAMES[moved_piece.piece_type]} out of danger."
    if board_after_recommended.is_check():
        return f"{recommended_move_notation} delivers a forcing check and takes the initiative."
    if moved_piece and moved_piece.piece_type in (chess.KNIGHT, chess.BISHOP):
        return f"{recommended_move_notation} develops your {PIECE_NAMES[moved_piece.piece_type]} to a more active square."
    if recommended_move.to_square in CENTRAL_SQUARES:
        return f"{recommended_move_notation} fights for control of the center."
    return f"{recommended_move_notation} keeps much better coordination."


def _describe_opponent_reply_threat(
    board_after_move: chess.Board,
    player_color: bool,
    moved_piece_type: int | None,
    destination_square: int,
    opponent_reply_uci: str | None,
    opponent_reply_notation: str | None,
    opponent_reply_evaluation: str | None,
) -> str | None:
    if opponent_reply_evaluation and opponent_reply_evaluation.startswith(EVAL_MATE):
        if opponent_reply_notation:
            return f"It allows a mating attack starting with {opponent_reply_notation}."
        return "It leaves your king exposed to a forced checkmate."

    if moved_piece_type and moved_piece_type != chess.KING:
        if _is_square_vulnerable(board_after_move, destination_square, player_color):
            return (
                f"This leaves your {PIECE_NAMES[moved_piece_type]} vulnerable on "
                f"{chess.square_name(destination_square)}."
            )

    opponent_reply_move = _parse_legal_move(board_after_move, opponent_reply_uci)
    if opponent_reply_move and opponent_reply_notation:
        captured_type = _captured_piece_type(board_after_move, opponent_reply_move)
        if captured_type is not None:
            return (
                f"It leaves your {PIECE_NAMES[captured_type]} on "
                f"{chess.square_name(opponent_reply_move.to_square)} open to {opponent_reply_notation}."
            )

    vulnerable_piece = _find_most_vulnerable_piece(board_after_move, player_color)
    if vulnerable_piece:
        piece_name, square_name = vulnerable_piece
        return f"Your {piece_name} on {square_name} is left undefended."
    return None


def _format_best_move_comment(
    board_before_move: chess.Board,
    board_after_move: chess.Board,
    played_move: chess.Move,
    played_move_notation: str,
    moved_piece_type: int | None,
    captured_type: int | None,
    fork_targets: list[str],
) -> str:
    if board_after_move.is_checkmate():
        return f"{played_move_notation} is checkmate! Clinical finish."
    if len(fork_targets) >= 2:
        return f"{played_move_notation} forks the {fork_targets[0]} and {fork_targets[1]} — brilliant tactic!"
    if played_move.promotion:
        return f"{played_move_notation} promotes into a {PIECE_NAMES[played_move.promotion]} — decisive!"
    if board_before_move.is_castling(played_move):
        return f"{played_move_notation} castles your king to safety and connects your rooks."
    is_check = board_after_move.is_check()
    if captured_type is not None and is_check:
        return f"{played_move_notation} wins a {PIECE_NAMES[captured_type]} with check!"
    if captured_type is not None:
        return f"{played_move_notation} is the top move, winning a {PIECE_NAMES[captured_type]}."
    if is_check:
        return f"{played_move_notation} delivers a strong check and seizes the initiative."
    if moved_piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(played_move.from_square) in (
        BACK_RANK_WHITE,
        BACK_RANK_BLACK,
    ):
        return f"{played_move_notation} develops your {PIECE_NAMES[moved_piece_type]} to an active square."
    if played_move.to_square in CENTRAL_SQUARES:
        return f"{played_move_notation} is top-notch — claiming strong central control."
    return f"{played_move_notation} is the strongest move in this position!"


def upgrade_best_move_classification(
    *,
    position_fen_before_move: str,
    played_move_uci: str,
    position_fen_after_move: str,
    player_score_after: int,
) -> str:
    board_before_move = chess.Board(position_fen_before_move)
    board_after_move = chess.Board(position_fen_after_move)
    if board_after_move.is_checkmate():
        return AI_MOVE_BEST

    played_move = _parse_legal_move(board_before_move, played_move_uci)
    if not played_move:
        return AI_MOVE_BEST

    player_color = board_before_move.turn
    moved_piece = board_before_move.piece_at(played_move.from_square)
    captured_type = _captured_piece_type(board_before_move, played_move)
    is_valuable_piece = bool(
        moved_piece and moved_piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
    )
    if (
        is_valuable_piece
        and player_score_after >= 0
        and _is_square_vulnerable(board_after_move, played_move.to_square, player_color)
    ):
        return AI_MOVE_BRILLIANT

    fork_targets = _find_fork_targets(board_after_move, played_move.to_square, player_color)
    if (
        played_move.promotion
        or len(fork_targets) >= 2
        or (captured_type is not None and PIECE_VALUES[captured_type] >= PIECE_VALUES[chess.ROOK])
    ):
        return AI_MOVE_GREAT

    return AI_MOVE_BEST


def build_dynamic_move_comment(
    *,
    move_classification: str,
    position_fen_before_move: str,
    played_move_uci: str,
    played_move_notation: str,
    position_fen_after_move: str,
    recommended_move_uci: str,
    recommended_move_notation: str,
    recommended_move_evaluation: str,
    opponent_reply_uci: str | None = None,
    opponent_reply_notation: str | None = None,
    opponent_reply_evaluation: str | None = None,
) -> str:
    board_before_move = chess.Board(position_fen_before_move)
    board_after_move = chess.Board(position_fen_after_move)
    played_move = chess.Move.from_uci(played_move_uci)
    player_color = board_before_move.turn
    moved_piece = board_before_move.piece_at(played_move.from_square)
    moved_piece_type = moved_piece.piece_type if moved_piece else None
    captured_type = _captured_piece_type(board_before_move, played_move)
    fork_targets = _find_fork_targets(board_after_move, played_move.to_square, player_color)

    if move_classification == AI_MOVE_BRILLIANT:
        piece_label = PIECE_NAMES[moved_piece_type] if moved_piece_type else "piece"
        return f"{played_move_notation} is a brilliant sacrifice — offering your {piece_label} for a winning attack!"

    if move_classification == AI_MOVE_GREAT:
        if len(fork_targets) >= 2:
            return f"{played_move_notation} is a great move, forking the {fork_targets[0]} and {fork_targets[1]}!"
        if played_move.promotion:
            return f"{played_move_notation} is a great move, promoting into a {PIECE_NAMES[played_move.promotion]}!"
        if captured_type is not None:
            return f"{played_move_notation} is a great tactical find, winning a {PIECE_NAMES[captured_type]}!"
        return f"{played_move_notation} is a great move that seizes a decisive advantage!"

    if move_classification == AI_MOVE_BEST:
        return _format_best_move_comment(
            board_before_move,
            board_after_move,
            played_move,
            played_move_notation,
            moved_piece_type,
            captured_type,
            fork_targets,
        )

    alternative_explanation = _describe_recommended_alternative(
        board_before_move,
        recommended_move_uci,
        recommended_move_notation,
        recommended_move_evaluation,
    )
    if move_classification == AI_MOVE_GOOD:
        if len(fork_targets) >= 2:
            return (
                f"{played_move_notation} attacks both the {fork_targets[0]} and "
                f"{fork_targets[1]}. {recommended_move_notation} was slightly sharper."
            )
        if board_before_move.is_castling(played_move):
            return f"{played_move_notation} keeps your king safe. {recommended_move_notation} was an even sharper alternative."
        prefix = f"{played_move_notation} trades cleanly." if captured_type is not None else f"{played_move_notation} is solid."
        return f"{prefix} {alternative_explanation}"

    threat_explanation = _describe_opponent_reply_threat(
        board_after_move=board_after_move,
        player_color=player_color,
        moved_piece_type=moved_piece_type,
        destination_square=played_move.to_square,
        opponent_reply_uci=opponent_reply_uci,
        opponent_reply_notation=opponent_reply_notation,
        opponent_reply_evaluation=opponent_reply_evaluation,
    )

    if move_classification == AI_MOVE_INACCURACY:
        return f"{played_move_notation} is a slight inaccuracy. {threat_explanation or alternative_explanation}"
    if move_classification == AI_MOVE_MISTAKE:
        if threat_explanation:
            return f"{played_move_notation} is a mistake — {threat_explanation[0].lower()}{threat_explanation[1:]} {alternative_explanation}"
        return f"{played_move_notation} is a mistake that gives away edge. {alternative_explanation}"
    if threat_explanation:
        return f"{played_move_notation} is a blunder! {threat_explanation} {alternative_explanation}"
    return f"{played_move_notation} is a serious blunder! {alternative_explanation}"


def _build_tip_from_suggested_move(board: chess.Board, suggested_next_move_uci: str | None) -> str | None:
    suggested_move = _parse_legal_move(board, suggested_next_move_uci)
    if not suggested_move:
        return None
    moved_piece = board.piece_at(suggested_move.from_square)
    if not moved_piece:
        return None

    source_square = chess.square_name(suggested_move.from_square)
    target_square = chess.square_name(suggested_move.to_square)

    if board.is_capture(suggested_move):
        captured_type = _captured_piece_type(board, suggested_move)
        if captured_type is not None:
            return f"Check the tension around {target_square} — there is a chance to win a {PIECE_NAMES[captured_type]}."
    if board.is_castling(suggested_move):
        return "Your king is ready to castle — look for a safe moment to connect your rooks."

    board_after_suggested = _board_after_move(board, suggested_move)
    if board_after_suggested.is_check():
        return f"Watch for forcing checks around {target_square} to keep your opponent under pressure."
    if moved_piece.piece_type == chess.KNIGHT:
        return f"Look to activate your knight from {source_square} so it controls key central squares."
    if moved_piece.piece_type == chess.BISHOP:
        return f"Bringing your bishop from {source_square} onto an active diagonal will strengthen your setup."
    if moved_piece.piece_type == chess.PAWN and suggested_move.to_square in CENTRAL_SQUARES:
        return f"Pushing your {source_square[0]}-pawn toward {target_square} helps claim space and open lines for your pieces."
    if moved_piece.piece_type in (chess.ROOK, chess.QUEEN):
        return f"Consider repositioning your {PIECE_NAMES[moved_piece.piece_type]} on {source_square} onto a more active file or square."
    return None


def build_dynamic_strategy_tip(
    board_after_opponent_move: chess.Board,
    is_player_white: bool,
    suggested_next_move_uci: str | None = None,
) -> str:
    if board_after_opponent_move.is_game_over():
        return "Review the game moves to spot key tactical turning points."
    if board_after_opponent_move.is_check():
        return "Your king is in check — block the threat, capture the attacker, or step safely away."

    vulnerable_piece = _find_most_vulnerable_piece(board_after_opponent_move, is_player_white)
    if vulnerable_piece:
        piece_name, square_name = vulnerable_piece
        return f"Watch your {piece_name} on {square_name} — defend it or move it to safety."

    attacked_pawn_square = _find_attacked_undefended_pawn(board_after_opponent_move, is_player_white)
    if attacked_pawn_square:
        return f"Your pawn on {attacked_pawn_square} is under attack and undefended — decide whether to defend, capture, or advance."

    undefended_target = _find_undefended_target(board_after_opponent_move, is_player_white)
    if undefended_target:
        piece_name, square_name = undefended_target
        return f"Notice the undefended {piece_name} on {square_name} — look for a way to win or pressure it."

    suggested_tip = _build_tip_from_suggested_move(board_after_opponent_move, suggested_next_move_uci)
    if suggested_tip:
        return suggested_tip

    if len(board_after_opponent_move.piece_map()) <= ENDGAME_PIECE_THRESHOLD:
        passed_pawn_square = _find_passed_pawn_square(board_after_opponent_move, is_player_white)
        if passed_pawn_square:
            return f"Advance and support your passed pawn on {passed_pawn_square} to create winning pressure."
        return "In the endgame, bring your king toward the center to activate it."

    if board_after_opponent_move.fullmove_number <= OPENING_FULLMOVE_LIMIT:
        back_rank = BACK_RANK_WHITE if is_player_white else BACK_RANK_BLACK
        for piece_type in (chess.KNIGHT, chess.BISHOP):
            for piece_square in sorted(board_after_opponent_move.pieces(piece_type, is_player_white)):
                if chess.square_rank(piece_square) == back_rank:
                    return f"Your {PIECE_NAMES[piece_type]} on {chess.square_name(piece_square)} is still on the back rank — look to bring it into the game."
        if board_after_opponent_move.has_castling_rights(is_player_white):
            return "Consider castling soon to protect your king and bring a rook into play."
        return "Fight for central squares and keep your pieces working together."

    return "Scan checks, captures, and undefended pieces before choosing your next move."
