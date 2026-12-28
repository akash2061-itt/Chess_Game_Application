import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

import chess

from .external_puzzles import persist_unique_puzzle
from .models import Puzzle


@dataclass(frozen=True)
class GeneratedPuzzleSpec:
    title: str
    fen: str
    solution_uci: str
    difficulty: str
    theme: str
    hint: str


def _transform_move_horizontal(move: chess.Move) -> chess.Move:
    return chess.Move(
        chess.square(7 - chess.square_file(move.from_square), chess.square_rank(move.from_square)),
        chess.square(7 - chess.square_file(move.to_square), chess.square_rank(move.to_square)),
        promotion=move.promotion,
    )


def _mirror_move(move: chess.Move) -> chess.Move:
    return chess.Move(
        chess.square_mirror(move.from_square),
        chess.square_mirror(move.to_square),
        promotion=move.promotion,
    )


def find_unique_mate_in_one(board: chess.Board) -> chess.Move | None:
    if not board.is_valid() or board.is_game_over():
        return None
    mating_moves = []
    for move in board.legal_moves:
        board.push(move)
        is_mate = board.is_checkmate()
        board.pop()
        if is_mate:
            mating_moves.append(move)
            if len(mating_moves) > 1:
                return None
    return mating_moves[0] if len(mating_moves) == 1 else None


def _finalize_spec(
    *,
    board: chess.Board,
    solution: chess.Move,
    title_prefix: str,
    difficulty: str,
    theme: str,
    hint: str,
    rng: random.Random,
) -> GeneratedPuzzleSpec | None:
    if rng.choice((False, True)):
        board = board.transform(chess.flip_horizontal)
        solution = _transform_move_horizontal(solution)
    if rng.choice((False, True)):
        board = board.mirror()
        solution = _mirror_move(solution)

    unique_mate = find_unique_mate_in_one(board)
    if unique_mate != solution:
        return None

    side_label = "White" if board.turn == chess.WHITE else "Black"
    target_square = chess.square_name(solution.to_square)
    return GeneratedPuzzleSpec(
        title=f"{title_prefix} ({side_label} · {target_square})",
        fen=board.fen(),
        solution_uci=solution.uci(),
        difficulty=difficulty,
        theme=theme,
        hint=hint,
    )


class PuzzleMotifGenerator(ABC):
    theme: str = "Mate in 1"
    difficulty: str = "BEGINNER"

    @abstractmethod
    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        raise NotImplementedError


class BackRankGenerator(PuzzleMotifGenerator):
    theme = "Back Rank Mate"
    difficulty = "BEGINNER"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        king_file = rng.choice((6, 7))
        pawn_files = (5, 6, 7) if king_file == 6 else (6, 7)
        rook_file = rng.choice([f for f in range(5) if f != king_file])
        rook_rank = rng.randint(0, 4)
        white_king_file = rng.choice((5, 6, 7))

        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.square(king_file, 7), chess.Piece(chess.KING, chess.BLACK))
        for pf in pawn_files:
            board.set_piece_at(chess.square(pf, 6), chess.Piece(chess.PAWN, chess.BLACK))
        board.set_piece_at(chess.square(rook_file, rook_rank), chess.Piece(chess.ROOK, chess.WHITE))
        board.set_piece_at(chess.square(white_king_file, 0), chess.Piece(chess.KING, chess.WHITE))
        for pf in (5, 6, 7):
            if board.piece_at(chess.square(pf, 1)) is None:
                board.set_piece_at(chess.square(pf, 1), chess.Piece(chess.PAWN, chess.WHITE))

        solution = chess.Move(chess.square(rook_file, rook_rank), chess.square(rook_file, 7))
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Back Rank Strike",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="The enemy king is trapped behind its own pawns — strike the back rank.",
            rng=rng,
        )


class TwoRookLadderGenerator(PuzzleMotifGenerator):
    theme = "Ladder Mate"
    difficulty = "BEGINNER"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        king_file = rng.randint(2, 5)
        cut_file = rng.choice((0, 7))
        mate_file = rng.choice([f for f in (0, 1, 6, 7) if f != cut_file and abs(f - king_file) >= 2])
        mate_rank = rng.randint(2, 5)
        white_king_file = rng.randint(0, 7)

        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.square(king_file, 7), chess.Piece(chess.KING, chess.BLACK))
        board.set_piece_at(chess.square(cut_file, 6), chess.Piece(chess.ROOK, chess.WHITE))
        board.set_piece_at(chess.square(mate_file, mate_rank), chess.Piece(chess.ROOK, chess.WHITE))
        board.set_piece_at(chess.square(white_king_file, 0), chess.Piece(chess.KING, chess.WHITE))

        solution = chess.Move(chess.square(mate_file, mate_rank), chess.square(mate_file, 7))
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Rook Ladder",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="One rook seals off the seventh rank — deliver mate with the other on the eighth.",
            rng=rng,
        )


class ArabianMateGenerator(PuzzleMotifGenerator):
    theme = "Arabian Mate"
    difficulty = "INTERMEDIATE"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        rook_file = rng.randint(0, 6)
        white_king_file = rng.randint(0, 6)
        white_king_rank = rng.randint(0, 2)

        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.H8, chess.Piece(chess.KING, chess.BLACK))
        board.set_piece_at(chess.F6, chess.Piece(chess.KNIGHT, chess.WHITE))
        board.set_piece_at(chess.square(rook_file, 6), chess.Piece(chess.ROOK, chess.WHITE))
        board.set_piece_at(
            chess.square(white_king_file, white_king_rank),
            chess.Piece(chess.KING, chess.WHITE),
        )

        solution = chess.Move(chess.square(rook_file, 6), chess.H7)
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Arabian Mate",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="Slide your rook beside the cornered king while your knight guards the escape.",
            rng=rng,
        )


class SmotheredCornerGenerator(PuzzleMotifGenerator):
    theme = "Smothered Mate"
    difficulty = "INTERMEDIATE"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        knight_starts = (chess.G5, chess.E5, chess.D6, chess.H6, chess.D8)
        knight_sq = rng.choice(knight_starts)
        white_king_file = rng.randint(0, 6)

        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.H8, chess.Piece(chess.KING, chess.BLACK))
        board.set_piece_at(chess.G8, chess.Piece(chess.ROOK, chess.BLACK))
        board.set_piece_at(chess.G7, chess.Piece(chess.PAWN, chess.BLACK))
        board.set_piece_at(chess.H7, chess.Piece(chess.PAWN, chess.BLACK))
        board.set_piece_at(knight_sq, chess.Piece(chess.KNIGHT, chess.WHITE))
        board.set_piece_at(chess.square(white_king_file, 0), chess.Piece(chess.KING, chess.WHITE))

        solution = chess.Move(knight_sq, chess.F7)
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Smothered Finish",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="A knight check leaves the cornered king completely boxed in by its own pieces.",
            rng=rng,
        )


class KingQueenBoxGenerator(PuzzleMotifGenerator):
    theme = "Mate in 1"
    difficulty = "BEGINNER"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        queen_file = rng.randint(0, 4)
        queen_rank = rng.randint(0, 5)
        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.H8, chess.Piece(chess.KING, chess.BLACK))
        board.set_piece_at(chess.G6, chess.Piece(chess.KING, chess.WHITE))
        board.set_piece_at(chess.square(queen_file, queen_rank), chess.Piece(chess.QUEEN, chess.WHITE))

        solution = chess.Move(chess.square(queen_file, queen_rank), chess.G7)
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Queen Corner Mate",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="Use your king to support the queen directly beside the enemy king.",
            rng=rng,
        )


class KingRookBoxGenerator(PuzzleMotifGenerator):
    theme = "Mate in 1"
    difficulty = "BEGINNER"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        black_file = rng.randint(2, 5)
        rook_file = rng.choice([f for f in range(8) if abs(f - black_file) >= 2])
        rook_rank = rng.randint(0, 5)
        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.square(black_file, 7), chess.Piece(chess.KING, chess.BLACK))
        board.set_piece_at(chess.square(black_file, 5), chess.Piece(chess.KING, chess.WHITE))
        board.set_piece_at(chess.square(rook_file, rook_rank), chess.Piece(chess.ROOK, chess.WHITE))

        solution = chess.Move(chess.square(rook_file, rook_rank), chess.square(rook_file, 7))
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Rook Opposition Mate",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="Your king holds opposition — swing the rook onto the edge rank for mate.",
            rng=rng,
        )


class LolliCornerGenerator(PuzzleMotifGenerator):
    theme = "Lolli Mate"
    difficulty = "ADVANCED"

    def build_candidate(self, rng: random.Random) -> GeneratedPuzzleSpec | None:
        queen_rank = rng.randint(2, 5)
        bishop_sq = rng.choice((chess.F6, chess.E5, chess.D4))

        board = chess.Board.empty()
        board.turn = chess.WHITE
        board.set_piece_at(chess.G8, chess.Piece(chess.KING, chess.BLACK))
        board.set_piece_at(chess.F8, chess.Piece(chess.ROOK, chess.BLACK))
        board.set_piece_at(chess.F7, chess.Piece(chess.PAWN, chess.BLACK))
        board.set_piece_at(chess.G6, chess.Piece(chess.PAWN, chess.BLACK))
        board.set_piece_at(chess.H7, chess.Piece(chess.PAWN, chess.BLACK))
        board.set_piece_at(bishop_sq, chess.Piece(chess.BISHOP, chess.WHITE))
        board.set_piece_at(chess.square(7, queen_rank), chess.Piece(chess.QUEEN, chess.WHITE))
        board.set_piece_at(chess.G1, chess.Piece(chess.KING, chess.WHITE))

        solution = chess.Move(chess.square(7, queen_rank), chess.G7)
        return _finalize_spec(
            board=board,
            solution=solution,
            title_prefix="Lolli Attack",
            difficulty=self.difficulty,
            theme=self.theme,
            hint="Your bishop slices straight to the corner — deliver mate on g7 with support.",
            rng=rng,
        )


class CompletedGamePuzzleMiner:
    def mine_from_completed_games(self, max_games: int = 12) -> list[GeneratedPuzzleSpec]:
        from apps.games.models import Game

        specs: list[GeneratedPuzzleSpec] = []
        recent_games = (
            Game.objects.filter(status=Game.Status.COMPLETED)
            .prefetch_related("moves")
            .order_by("-ended_at")[:max_games]
        )
        for game in recent_games:
            board = chess.Board()
            moves = list(game.moves.order_by("move_number"))
            for move_row in moves:
                unique_mate = find_unique_mate_in_one(board)
                if unique_mate is not None:
                    side_label = "White" if board.turn == chess.WHITE else "Black"
                    specs.append(
                        GeneratedPuzzleSpec(
                            title=f"Game Tactic #{str(game.id)[:4].upper()} ({side_label})",
                            fen=board.fen(),
                            solution_uci=unique_mate.uci(),
                            difficulty="INTERMEDIATE",
                            theme="Mate in 1",
                            hint="Spot the forced checkmate that occurred in a real match.",
                        )
                    )
                    break
                try:
                    board.push(chess.Move.from_uci(move_row.uci))
                except ValueError:
                    break
        return specs


DEFAULT_MOTIF_GENERATORS: tuple[PuzzleMotifGenerator, ...] = (
    BackRankGenerator(),
    TwoRookLadderGenerator(),
    ArabianMateGenerator(),
    SmotheredCornerGenerator(),
    KingQueenBoxGenerator(),
    KingRookBoxGenerator(),
    LolliCornerGenerator(),
)


class DynamicPuzzleFactory:
    def __init__(
        self,
        generators: tuple[PuzzleMotifGenerator, ...] | None = None,
        game_miner: CompletedGamePuzzleMiner | None = None,
    ):
        self.generators = generators or DEFAULT_MOTIF_GENERATORS
        self.game_miner = game_miner or CompletedGamePuzzleMiner()

    def _select_generators(
        self,
        difficulty: str | None = None,
        theme: str | None = None,
    ) -> list[PuzzleMotifGenerator]:
        matches = list(self.generators)
        if difficulty:
            target = difficulty.strip().upper()
            matches = [gen for gen in matches if gen.difficulty == target]
        if theme:
            query = theme.strip().lower()
            matches = [gen for gen in matches if query in gen.theme.lower()]
        return matches

    def generate_and_persist(
        self,
        *,
        count: int = 10,
        difficulty: str | None = None,
        theme: str | None = None,
        include_games: bool = True,
        seed: int | None = None,
    ) -> list[Puzzle]:
        rng = random.Random(seed)
        existing_fens = set(Puzzle.objects.values_list("fen", flat=True))
        existing_titles = set(Puzzle.objects.values_list("title", flat=True))
        created: list[Puzzle] = []

        if include_games and not difficulty and not theme:
            for spec in self.game_miner.mine_from_completed_games():
                if len(created) >= count:
                    break
                puzzle = persist_unique_puzzle(
                    title=spec.title,
                    fen=spec.fen,
                    solution_uci=[spec.solution_uci],
                    difficulty=spec.difficulty,
                    theme=spec.theme,
                    hint=spec.hint,
                    existing_fens=existing_fens,
                    existing_titles=existing_titles,
                )
                if puzzle is not None:
                    created.append(puzzle)

        active_generators = self._select_generators(difficulty=difficulty, theme=theme)
        if not active_generators:
            return created

        attempts = 0
        max_attempts = max(40, count * 25)
        while len(created) < count and attempts < max_attempts:
            attempts += 1
            generator = rng.choice(active_generators)
            spec = generator.build_candidate(rng)
            if spec is None:
                continue
            puzzle = persist_unique_puzzle(
                title=spec.title,
                fen=spec.fen,
                solution_uci=[spec.solution_uci],
                difficulty=spec.difficulty,
                theme=spec.theme,
                hint=spec.hint,
                existing_fens=existing_fens,
                existing_titles=existing_titles,
            )
            if puzzle is not None:
                created.append(puzzle)

        return created
