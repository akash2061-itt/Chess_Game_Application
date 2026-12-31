import random
from datetime import datetime, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from .models import Puzzle, PuzzleBattle
from .services import _serialize_puzzle_public, ensure_puzzles_exist
from .strategies import PuzzleCoach, PuzzleMoveValidator

PUZZLE_BATTLE_DURATION_SECONDS = 180
PUZZLE_BATTLE_MAX_STRIKES = 3
PUZZLE_BATTLE_QUEUE_SIZE = 20
PUZZLE_BATTLE_WAITING_TIMEOUT_MINUTES = 10


def _serialize_player_slot(player, score: int, strikes: int, index: int, finished: bool) -> dict | None:
    if player is None:
        return None
    return {
        "id": player.id,
        "username": player.username,
        "rating": player.rating,
        "score": score,
        "strikes": strikes,
        "index": index,
        "finished": finished,
    }


def _compute_seconds_remaining(battle: PuzzleBattle, now: datetime) -> int:
    if battle.status != PuzzleBattle.Status.ACTIVE or battle.started_at is None:
        return battle.duration_seconds
    elapsed = int((now - battle.started_at).total_seconds())
    return max(0, battle.duration_seconds - elapsed)


class PuzzleBattleService:
    def __init__(
        self,
        move_validator: PuzzleMoveValidator | None = None,
        coach: PuzzleCoach | None = None,
    ):
        self.coach = coach or PuzzleCoach()
        self.move_validator = move_validator or PuzzleMoveValidator(coach=self.coach)

    def _cleanup_stale_waiting_battles(self, now: datetime) -> None:
        cutoff = now - timedelta(minutes=PUZZLE_BATTLE_WAITING_TIMEOUT_MINUTES)
        PuzzleBattle.objects.filter(
            status=PuzzleBattle.Status.WAITING,
            created_at__lt=cutoff,
        ).delete()

    def _get_battle_or_raise(self, battle_id) -> PuzzleBattle:
        try:
            return PuzzleBattle.objects.select_related(
                "player_one",
                "player_two",
                "winner",
            ).get(pk=battle_id)
        except PuzzleBattle.DoesNotExist:
            raise NotFound("Puzzle battle not found.")

    def _assert_participant(self, battle: PuzzleBattle, user_id: int) -> None:
        if not battle.is_participant(user_id):
            raise PermissionDenied("You are not a participant in this puzzle battle.")

    def _pick_shared_puzzle_ids(self) -> list[int]:
        ensure_puzzles_exist()
        all_ids = list(Puzzle.objects.values_list("id", flat=True))
        random.shuffle(all_ids)
        return all_ids[:PUZZLE_BATTLE_QUEUE_SIZE]

    def _finish_battle_by_score(
        self,
        battle: PuzzleBattle,
        *,
        reason: str,
        now: datetime,
    ) -> None:
        battle.status = PuzzleBattle.Status.COMPLETED
        battle.ended_at = now
        battle.p1_finished = True
        battle.p2_finished = True
        if battle.p1_score > battle.p2_score:
            battle.winner = battle.player_one
            battle.result_reason = reason
        elif battle.p2_score > battle.p1_score:
            battle.winner = battle.player_two
            battle.result_reason = reason
        elif battle.p1_strikes < battle.p2_strikes:
            battle.winner = battle.player_one
            battle.result_reason = PuzzleBattle.ResultReason.STRIKES
        elif battle.p2_strikes < battle.p1_strikes:
            battle.winner = battle.player_two
            battle.result_reason = PuzzleBattle.ResultReason.STRIKES
        else:
            battle.winner = None
            battle.result_reason = PuzzleBattle.ResultReason.DRAW

    def _evaluate_completion(self, battle: PuzzleBattle, now: datetime) -> bool:
        if battle.status != PuzzleBattle.Status.ACTIVE:
            return False

        seconds_left = _compute_seconds_remaining(battle, now)
        if seconds_left <= 0:
            self._finish_battle_by_score(
                battle,
                reason=PuzzleBattle.ResultReason.TIMEOUT,
                now=now,
            )
            return True

        if battle.p1_finished and battle.p2_finished:
            self._finish_battle_by_score(
                battle,
                reason=PuzzleBattle.ResultReason.STRIKES,
                now=now,
            )
            return True

        if battle.p1_finished and battle.p2_score > battle.p1_score:
            battle.status = PuzzleBattle.Status.COMPLETED
            battle.winner = battle.player_two
            battle.result_reason = PuzzleBattle.ResultReason.STRIKES
            battle.ended_at = now
            return True

        if battle.p2_finished and battle.p1_score > battle.p2_score:
            battle.status = PuzzleBattle.Status.COMPLETED
            battle.winner = battle.player_one
            battle.result_reason = PuzzleBattle.ResultReason.STRIKES
            battle.ended_at = now
            return True

        return False

    def _reconcile_battle(self, battle: PuzzleBattle, now: datetime) -> PuzzleBattle:
        if battle.status == PuzzleBattle.Status.ACTIVE and self._evaluate_completion(battle, now):
            battle.save(
                update_fields=[
                    "status",
                    "winner",
                    "result_reason",
                    "p1_finished",
                    "p2_finished",
                    "ended_at",
                    "updated_at",
                ]
            )
        return battle

    def serialize_battle(
        self,
        battle: PuzzleBattle,
        user,
        *,
        now: datetime | None = None,
    ) -> dict:
        current_time = now or timezone.now()
        is_p1 = user.id == battle.player_one_id
        p1_data = _serialize_player_slot(
            battle.player_one,
            battle.p1_score,
            battle.p1_strikes,
            battle.p1_index,
            battle.p1_finished,
        )
        p2_data = _serialize_player_slot(
            battle.player_two,
            battle.p2_score,
            battle.p2_strikes,
            battle.p2_index,
            battle.p2_finished,
        )
        you = p1_data if is_p1 else p2_data
        opponent = p2_data if is_p1 else p1_data

        current_puzzle = None
        if (
            battle.status == PuzzleBattle.Status.ACTIVE
            and you is not None
            and not you["finished"]
            and you["index"] < len(battle.puzzle_ids)
        ):
            puzzle_obj = Puzzle.objects.filter(pk=battle.puzzle_ids[you["index"]]).first()
            if puzzle_obj is not None:
                current_puzzle = _serialize_puzzle_public(
                    puzzle_obj,
                    solved_by_me=False,
                    display_date=current_time.date(),
                    coach=self.coach,
                )

        if battle.status == PuzzleBattle.Status.COMPLETED:
            if battle.winner_id is None:
                outcome = "DRAW"
            elif battle.winner_id == user.id:
                outcome = "WIN"
            else:
                outcome = "LOSS"
        else:
            outcome = "ONGOING"

        return {
            "id": str(battle.id),
            "status": battle.status,
            "outcome": outcome,
            "winner_id": battle.winner_id,
            "result_reason": battle.result_reason,
            "duration_seconds": battle.duration_seconds,
            "max_strikes": battle.max_strikes,
            "total_puzzles": len(battle.puzzle_ids),
            "seconds_remaining": _compute_seconds_remaining(battle, current_time),
            "you": you,
            "opponent": opponent,
            "current_puzzle": current_puzzle,
            "started_at": battle.started_at.isoformat() if battle.started_at else None,
            "ended_at": battle.ended_at.isoformat() if battle.ended_at else None,
        }

    def join_queue(self, user, *, now: datetime | None = None) -> dict:
        current_time = now or timezone.now()
        self._cleanup_stale_waiting_battles(current_time)

        with transaction.atomic():
            existing = (
                PuzzleBattle.objects.select_for_update()
                .select_related("player_one", "player_two", "winner")
                .filter(
                    Q(player_one=user) | Q(player_two=user),
                    status__in=(PuzzleBattle.Status.WAITING, PuzzleBattle.Status.ACTIVE),
                )
                .order_by("-updated_at")
                .first()
            )
            if existing is not None:
                existing = self._reconcile_battle(existing, current_time)
                if existing.status in (PuzzleBattle.Status.WAITING, PuzzleBattle.Status.ACTIVE):
                    return self.serialize_battle(existing, user, now=current_time)

            waiting_opponent = (
                PuzzleBattle.objects.select_for_update()
                .select_related("player_one", "player_two", "winner")
                .filter(status=PuzzleBattle.Status.WAITING, player_two__isnull=True)
                .exclude(player_one=user)
                .order_by("created_at")
                .first()
            )
            if waiting_opponent is not None:
                waiting_opponent.player_two = user
                waiting_opponent.status = PuzzleBattle.Status.ACTIVE
                waiting_opponent.started_at = current_time
                waiting_opponent.save(
                    update_fields=["player_two", "status", "started_at", "updated_at"]
                )
                return self.serialize_battle(waiting_opponent, user, now=current_time)

            puzzle_ids = self._pick_shared_puzzle_ids()
            created = PuzzleBattle.objects.create(
                player_one=user,
                status=PuzzleBattle.Status.WAITING,
                puzzle_ids=puzzle_ids,
                duration_seconds=PUZZLE_BATTLE_DURATION_SECONDS,
                max_strikes=PUZZLE_BATTLE_MAX_STRIKES,
            )
            return self.serialize_battle(created, user, now=current_time)

    def leave_queue(self, user) -> int:
        deleted_count, _ = PuzzleBattle.objects.filter(
            player_one=user,
            status=PuzzleBattle.Status.WAITING,
        ).delete()
        return deleted_count

    def get_battle_state(self, battle_id, user, *, now: datetime | None = None) -> dict:
        current_time = now or timezone.now()
        battle = self._get_battle_or_raise(battle_id)
        self._assert_participant(battle, user.id)
        battle = self._reconcile_battle(battle, current_time)
        return self.serialize_battle(battle, user, now=current_time)

    def submit_move(
        self,
        *,
        battle_id,
        user,
        submitted_moves: list[str],
        now: datetime | None = None,
    ) -> dict:
        current_time = now or timezone.now()
        with transaction.atomic():
            try:
                battle = (
                    PuzzleBattle.objects.select_for_update()
                    .select_related("player_one", "player_two", "winner")
                    .get(pk=battle_id)
                )
            except PuzzleBattle.DoesNotExist:
                raise NotFound("Puzzle battle not found.")

            self._assert_participant(battle, user.id)
            battle = self._reconcile_battle(battle, current_time)
            if battle.status != PuzzleBattle.Status.ACTIVE:
                raise ValidationError("This puzzle battle is no longer active.")

            is_p1 = user.id == battle.player_one_id
            current_index = battle.p1_index if is_p1 else battle.p2_index
            is_finished = battle.p1_finished if is_p1 else battle.p2_finished
            if is_finished or current_index >= len(battle.puzzle_ids):
                raise ValidationError("You have already finished this battle.")

            puzzle = Puzzle.objects.get(pk=battle.puzzle_ids[current_index])
            normalized_moves = [move.strip().lower() for move in submitted_moves if move.strip()]
            expected_solution = [move.strip().lower() for move in puzzle.solution_uci]
            outcome = self.move_validator.evaluate(
                fen=puzzle.fen,
                submitted_moves=normalized_moves,
                expected_solution=expected_solution,
                theme=puzzle.theme,
                hint=puzzle.hint,
            )

            attempt_payload = {
                "puzzle_id": puzzle.id,
                "status": outcome.status,
                "correct": outcome.is_correct,
                "message": outcome.message,
                "coach_message": outcome.coach_message,
                "move_san": outcome.move_san,
                "opponent_best_move_uci": outcome.opponent_best_move_uci,
                "opponent_best_move_san": outcome.opponent_best_move_san,
                "next_fen": outcome.next_fen,
                "next_legal_moves": list(outcome.next_legal_moves),
                "next_turn": outcome.next_turn,
                "hint": puzzle.hint,
            }

            if not outcome.is_valid_submission or outcome.status == "CONTINUE":
                return {
                    "attempt": attempt_payload,
                    "battle": self.serialize_battle(battle, user, now=current_time),
                }

            next_index = current_index + 1
            if is_p1:
                battle.p1_index = next_index
                if outcome.is_correct:
                    battle.p1_score += 1
                else:
                    battle.p1_strikes += 1
                if battle.p1_strikes >= battle.max_strikes or next_index >= len(battle.puzzle_ids):
                    battle.p1_finished = True
            else:
                battle.p2_index = next_index
                if outcome.is_correct:
                    battle.p2_score += 1
                else:
                    battle.p2_strikes += 1
                if battle.p2_strikes >= battle.max_strikes or next_index >= len(battle.puzzle_ids):
                    battle.p2_finished = True

            self._evaluate_completion(battle, current_time)
            battle.save()
            return {
                "attempt": attempt_payload,
                "battle": self.serialize_battle(battle, user, now=current_time),
            }

    def resign_battle(self, *, battle_id, user, now: datetime | None = None) -> dict:
        current_time = now or timezone.now()
        with transaction.atomic():
            try:
                battle = (
                    PuzzleBattle.objects.select_for_update()
                    .select_related("player_one", "player_two", "winner")
                    .get(pk=battle_id)
                )
            except PuzzleBattle.DoesNotExist:
                raise NotFound("Puzzle battle not found.")

            self._assert_participant(battle, user.id)
            if battle.status == PuzzleBattle.Status.WAITING:
                battle.status = PuzzleBattle.Status.CANCELLED
                battle.ended_at = current_time
                battle.save(update_fields=["status", "ended_at", "updated_at"])
                return self.serialize_battle(battle, user, now=current_time)

            if battle.status == PuzzleBattle.Status.ACTIVE:
                battle.status = PuzzleBattle.Status.COMPLETED
                battle.winner = (
                    battle.player_two if user.id == battle.player_one_id else battle.player_one
                )
                battle.result_reason = PuzzleBattle.ResultReason.FORFEIT
                battle.p1_finished = True
                battle.p2_finished = True
                battle.ended_at = current_time
                battle.save()
            return self.serialize_battle(battle, user, now=current_time)
