from datetime import date

import chess
from django.db.models import Max
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.games.engine import COLOR_BLACK, COLOR_WHITE
from config.constants import (
    PUZZLE_DAILY_BONUS_POINTS,
    PUZZLE_DAILY_GOAL,
    PUZZLE_HISTORY_LIMIT,
    PUZZLE_SOLVE_POINTS,
)

from .external_puzzles import ExternalPuzzleImporter
from .generators import DynamicPuzzleFactory
from .models import Puzzle, PuzzleAttempt, PuzzleRushRun
from .strategies import PuzzleCoach, PuzzleMoveValidator, get_puzzle_strategy


def ensure_puzzles_exist() -> None:
    if Puzzle.objects.exists():
        return
    imported = ExternalPuzzleImporter().import_unique_puzzles(count=30)
    if imported:
        return
    DynamicPuzzleFactory().generate_and_persist(count=20, include_games=True)


def _serialize_puzzle_public(
    puzzle: Puzzle,
    solved_by_me: bool,
    display_date: date,
    coach: PuzzleCoach,
) -> dict:
    board = chess.Board(puzzle.fen)
    turn_color = COLOR_WHITE if board.turn == chess.WHITE else COLOR_BLACK
    return {
        "id": puzzle.id,
        "title": puzzle.title,
        "fen": puzzle.fen,
        "turn": turn_color,
        "difficulty": puzzle.difficulty,
        "theme": puzzle.theme,
        "hint": puzzle.hint,
        "coach_intro": coach.build_intro(puzzle, turn_color),
        "required_move_count": len(puzzle.solution_uci),
        "legal_moves": [move.uci() for move in board.legal_moves],
        "puzzle_date": display_date.isoformat(),
        "solved_by_me": solved_by_me,
    }


def _compute_streak_metrics(user, today: date) -> dict:
    all_flags = list(
        PuzzleAttempt.objects.filter(player=user)
        .order_by("attempted_at", "id")
        .values_list("is_correct", flat=True)
    )
    best_streak = 0
    running = 0
    for is_correct in all_flags:
        if is_correct:
            running += 1
            if running > best_streak:
                best_streak = running
        else:
            running = 0
    current_streak = running

    daily_solved_today = (
        PuzzleAttempt.objects.filter(
            player=user,
            is_correct=True,
            attempted_at__date=today,
        )
        .values("puzzle_id")
        .distinct()
        .count()
    )
    solved_count = (
        PuzzleAttempt.objects.filter(player=user, is_correct=True)
        .values("puzzle_id")
        .distinct()
        .count()
    )
    bonus = PUZZLE_DAILY_BONUS_POINTS if daily_solved_today >= PUZZLE_DAILY_GOAL else 0
    return {
        "solved_count": solved_count,
        "current_streak": current_streak,
        "best_streak": best_streak,
        "daily_solved_today": min(daily_solved_today, PUZZLE_DAILY_GOAL),
        "daily_goal": PUZZLE_DAILY_GOAL,
        "daily_limit": PUZZLE_DAILY_GOAL,
        "daily_limit_reached": daily_solved_today >= PUZZLE_DAILY_GOAL,
        "daily_bonus_points": PUZZLE_DAILY_BONUS_POINTS,
        "total_points": solved_count * PUZZLE_SOLVE_POINTS + bonus,
    }


class PuzzleService:
    def __init__(
        self,
        move_validator: PuzzleMoveValidator | None = None,
        coach: PuzzleCoach | None = None,
        puzzle_factory: DynamicPuzzleFactory | None = None,
        external_importer: ExternalPuzzleImporter | None = None,
    ):
        self.coach = coach or PuzzleCoach()
        self.move_validator = move_validator or PuzzleMoveValidator(coach=self.coach)
        self.puzzle_factory = puzzle_factory or DynamicPuzzleFactory()
        self.external_importer = external_importer or ExternalPuzzleImporter()

    def generate_puzzles(
        self,
        *,
        user=None,
        count: int = 10,
        difficulty: str | None = None,
        theme: str | None = None,
        include_games: bool = True,
        use_external: bool = True,
    ) -> list[dict]:
        bounded_count = max(1, min(int(count), 30))
        created: list[Puzzle] = []
        if use_external:
            created.extend(
                self.external_importer.import_unique_puzzles(
                    count=bounded_count,
                    difficulty=difficulty,
                    theme=theme,
                )
            )
        remaining = bounded_count - len(created)
        if remaining > 0 and (not use_external or (not created and not Puzzle.objects.exists())):
            created.extend(
                self.puzzle_factory.generate_and_persist(
                    count=remaining,
                    difficulty=difficulty,
                    theme=theme,
                    include_games=include_games,
                )
            )
        today = timezone.now().date()
        return [
            _serialize_puzzle_public(
                item,
                solved_by_me=False,
                display_date=today,
                coach=self.coach,
            )
            for item in created
        ]

    def _get_solved_puzzle_ids(self, user, puzzle_ids: list[int]) -> set[int]:
        if not user or not user.is_authenticated or not puzzle_ids:
            return set()
        return set(
            PuzzleAttempt.objects.filter(
                player=user,
                is_correct=True,
                puzzle_id__in=puzzle_ids,
            ).values_list("puzzle_id", flat=True)
        )

    def get_daily_puzzle(self, user=None, target_date: date | None = None) -> dict:
        today = target_date or timezone.now().date()
        existing_daily = Puzzle.objects.filter(puzzle_date=today).first()
        if existing_daily is None:
            imported_daily = self.external_importer.import_unique_puzzles(count=1)
            if imported_daily:
                daily_candidate = imported_daily[0]
                if not Puzzle.objects.filter(puzzle_date=today).exists():
                    daily_candidate.puzzle_date = today
                    daily_candidate.save(update_fields=["puzzle_date"])
                existing_daily = daily_candidate
        if existing_daily is not None:
            puzzle = existing_daily
        else:
            ensure_puzzles_exist()
            strategy = get_puzzle_strategy("DAILY")
            puzzle = strategy.select(Puzzle.objects.all(), target_date=today)[0]
        solved_ids = self._get_solved_puzzle_ids(user, [puzzle.id])
        payload = _serialize_puzzle_public(
            puzzle,
            solved_by_me=puzzle.id in solved_ids,
            display_date=today,
            coach=self.coach,
        )
        if user and user.is_authenticated:
            metrics = _compute_streak_metrics(user, today)
            payload["daily_solved_today"] = metrics["daily_solved_today"]
            payload["daily_limit"] = metrics["daily_limit"]
            payload["daily_limit_reached"] = metrics["daily_limit_reached"]
        else:
            payload["daily_limit"] = PUZZLE_DAILY_GOAL
            payload["daily_limit_reached"] = False
        return payload

    def list_puzzles(
        self,
        *,
        user=None,
        difficulty: str | None = None,
        theme: str | None = None,
    ) -> list[dict]:
        ensure_puzzles_exist()
        today = timezone.now().date()
        strategy = get_puzzle_strategy("FILTERED")
        puzzles = list(
            reversed(
                strategy.select(
                    Puzzle.objects.all(),
                    target_date=today,
                    difficulty=difficulty,
                    theme=theme,
                )
            )
        )
        solved_ids = self._get_solved_puzzle_ids(user, [item.id for item in puzzles])
        return [
            _serialize_puzzle_public(
                item,
                solved_by_me=item.id in solved_ids,
                display_date=item.puzzle_date or today,
                coach=self.coach,
            )
            for item in puzzles
        ]

    def submit_attempt(
        self,
        *,
        puzzle_id: int,
        submitted_moves: list[str],
        user=None,
        is_daily: bool = False,
    ) -> dict:
        try:
            puzzle = Puzzle.objects.get(pk=puzzle_id)
        except Puzzle.DoesNotExist:
            raise NotFound("Puzzle not found.")

        if is_daily and user and user.is_authenticated:
            today = timezone.now().date()
            metrics = _compute_streak_metrics(user, today)
            if metrics["daily_limit_reached"]:
                return {
                    "puzzle_id": puzzle.id,
                    "status": "LIMIT_REACHED",
                    "correct": False,
                    "saved": False,
                    "message": (
                        f"Daily puzzle limit reached ({PUZZLE_DAILY_GOAL}/{PUZZLE_DAILY_GOAL} for today)."
                    ),
                    "coach_message": (
                        f"Daily limit reached ({PUZZLE_DAILY_GOAL}/{PUZZLE_DAILY_GOAL})! "
                        "Come back tomorrow, or switch to Puzzles / Puzzle Rush to keep training."
                    ),
                    "daily_limit": PUZZLE_DAILY_GOAL,
                    "daily_limit_reached": True,
                    "hint": puzzle.hint,
                }

        normalized_moves = [move.strip().lower() for move in submitted_moves if move.strip()]
        expected_solution = [move.strip().lower() for move in puzzle.solution_uci]
        outcome = self.move_validator.evaluate(
            fen=puzzle.fen,
            submitted_moves=normalized_moves,
            expected_solution=expected_solution,
            theme=puzzle.theme,
            hint=puzzle.hint,
        )

        if not outcome.is_valid_submission:
            return {
                "puzzle_id": puzzle.id,
                "status": outcome.status,
                "correct": False,
                "saved": False,
                "message": outcome.message,
                "coach_message": outcome.coach_message,
                "hint": puzzle.hint,
            }

        if outcome.status == "CONTINUE":
            return {
                "puzzle_id": puzzle.id,
                "status": "CONTINUE",
                "correct": False,
                "saved": False,
                "message": outcome.message,
                "coach_message": outcome.coach_message,
                "move_san": outcome.move_san,
                "opponent_best_move_uci": outcome.opponent_best_move_uci,
                "opponent_best_move_san": outcome.opponent_best_move_san,
                "next_fen": outcome.next_fen,
                "next_legal_moves": list(outcome.next_legal_moves),
                "next_turn": outcome.next_turn,
                "next_expected_index": outcome.next_expected_index,
                "hint": puzzle.hint,
            }

        is_saved = False
        if user and user.is_authenticated:
            PuzzleAttempt.objects.create(
                puzzle=puzzle,
                player=user,
                submitted_moves=normalized_moves,
                is_correct=outcome.is_correct,
            )
            is_saved = True

        response_payload = {
            "puzzle_id": puzzle.id,
            "status": outcome.status,
            "correct": outcome.is_correct,
            "saved": is_saved,
            "message": outcome.message,
            "coach_message": outcome.coach_message,
            "move_san": outcome.move_san,
            "opponent_best_move_uci": outcome.opponent_best_move_uci,
            "opponent_best_move_san": outcome.opponent_best_move_san,
            "points_earned": PUZZLE_SOLVE_POINTS if outcome.is_correct else 0,
            "hint": puzzle.hint,
        }
        if outcome.is_correct:
            response_payload["solution"] = expected_solution
        return response_payload

    def get_user_puzzle_history(self, user) -> dict:
        today = timezone.now().date()
        metrics = _compute_streak_metrics(user, today)
        attempts = list(
            PuzzleAttempt.objects.filter(player=user)
            .select_related("puzzle")
            .order_by("-attempted_at")[:PUZZLE_HISTORY_LIMIT]
        )
        return {
            **metrics,
            "attempts": [
                {
                    "id": attempt.id,
                    "puzzle_id": attempt.puzzle_id,
                    "puzzle_title": attempt.puzzle.title,
                    "difficulty": attempt.puzzle.difficulty,
                    "theme": attempt.puzzle.theme,
                    "submitted_moves": attempt.submitted_moves,
                    "is_correct": attempt.is_correct,
                    "attempted_at": attempt.attempted_at.isoformat(),
                }
                for attempt in attempts
            ],
        }

    def record_rush_run(self, *, user, mode: str, score: int, strikes: int) -> dict:
        PuzzleRushRun.objects.create(
            player=user,
            mode=mode,
            score=score,
            strikes=strikes,
        )
        return self.get_rush_summary(mode=mode, user=user)

    def get_rush_summary(self, *, mode: str = PuzzleRushRun.Mode.FIVE_MIN, user=None) -> dict:
        from apps.ratings.leaderboards import get_leaderboard_provider

        provider = get_leaderboard_provider("PUZZLE_RUSH")
        board_data = provider.get_leaderboard(mode=mode)
        normalized_mode = board_data["mode"]

        today = timezone.now().date()
        best_today = None
        top_score = None

        if user and user.is_authenticated:
            user_runs = PuzzleRushRun.objects.filter(mode=normalized_mode, player=user)
            top_score = user_runs.aggregate(val=Max("score"))["val"]
            best_today = user_runs.filter(played_at__date=today).aggregate(val=Max("score"))["val"]

        return {
            "mode": normalized_mode,
            "best_today": best_today,
            "top_score": top_score,
            "leaderboard": board_data["entries"],
        }
