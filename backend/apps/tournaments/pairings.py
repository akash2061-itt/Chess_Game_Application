import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class PairingEntry:
    board_number: int
    white_player_id: int
    black_player_id: int | None
    is_bye: bool = False


@dataclass(frozen=True)
class StandingCandidate:
    player_id: int
    score: Decimal
    seed_rating: int
    bye_count: int = 0


def _pair_key(player_a_id: int, player_b_id: int) -> tuple[int, int]:
    return (player_a_id, player_b_id) if player_a_id < player_b_id else (player_b_id, player_a_id)


def _select_bye_player(candidates: list[StandingCandidate]) -> StandingCandidate:
    return min(
        candidates,
        key=lambda item: (item.bye_count, item.score, item.seed_rating, item.player_id),
    )


def _assign_colors(
    first_player_id: int,
    second_player_id: int,
    round_number: int,
    board_number: int,
) -> tuple[int, int]:
    if (round_number + board_number) % 2 == 0:
        return first_player_id, second_player_id
    return second_player_id, first_player_id


def randomize_candidates(candidates: list[StandingCandidate], seed: str) -> list[StandingCandidate]:
    rng = random.Random(seed)
    return [
        StandingCandidate(
            player_id=item.player_id,
            score=item.score,
            seed_rating=rng.randint(1, 10000),
            bye_count=item.bye_count,
        )
        for item in candidates
    ]


def _pair_by_score_avoiding_rematches(
    candidates: list[StandingCandidate],
    previous_pairs: set[tuple[int, int]],
    round_number: int,
) -> list[PairingEntry]:
    ordered = sorted(
        candidates,
        key=lambda item: (-item.score, -item.seed_rating, item.player_id),
    )
    pairings: list[PairingEntry] = []
    remaining = list(ordered)
    bye_candidate: StandingCandidate | None = None

    if len(remaining) % 2 == 1:
        bye_candidate = _select_bye_player(remaining)
        remaining = [item for item in remaining if item.player_id != bye_candidate.player_id]

    board_number = 1
    while remaining:
        current = remaining.pop(0)
        opponent_index = next(
            (
                index
                for index, option in enumerate(remaining)
                if _pair_key(current.player_id, option.player_id) not in previous_pairs
            ),
            0,
        )
        opponent = remaining.pop(opponent_index)
        white_id, black_id = _assign_colors(
            current.player_id,
            opponent.player_id,
            round_number,
            board_number,
        )
        pairings.append(
            PairingEntry(
                board_number=board_number,
                white_player_id=white_id,
                black_player_id=black_id,
            )
        )
        board_number += 1

    if bye_candidate is not None:
        pairings.append(
            PairingEntry(
                board_number=board_number,
                white_player_id=bye_candidate.player_id,
                black_player_id=None,
                is_bye=True,
            )
        )
    return pairings


class PairingStrategy(ABC):
    active_only: bool = False

    def resolve_total_rounds(self, participant_count: int, requested_rounds: int) -> int:
        return requested_rounds

    @abstractmethod
    def generate_pairings(
        self,
        candidates: list[StandingCandidate],
        previous_pairs: set[tuple[int, int]],
        round_number: int,
        *,
        is_random: bool = False,
        seed: str = "",
    ) -> list[PairingEntry]:
        raise NotImplementedError


class SwissPairingStrategy(PairingStrategy):
    def resolve_total_rounds(self, participant_count: int, requested_rounds: int) -> int:
        return max(1, min(requested_rounds, participant_count - 1))

    def generate_pairings(
        self,
        candidates: list[StandingCandidate],
        previous_pairs: set[tuple[int, int]],
        round_number: int,
        *,
        is_random: bool = False,
        seed: str = "",
    ) -> list[PairingEntry]:
        prepared = randomize_candidates(candidates, seed) if is_random else candidates
        return _pair_by_score_avoiding_rematches(prepared, previous_pairs, round_number)


class ArenaPairingStrategy(PairingStrategy):
    def generate_pairings(
        self,
        candidates: list[StandingCandidate],
        previous_pairs: set[tuple[int, int]],
        round_number: int,
        *,
        is_random: bool = False,
        seed: str = "",
    ) -> list[PairingEntry]:
        prepared = randomize_candidates(candidates, seed) if is_random else candidates
        return _pair_by_score_avoiding_rematches(prepared, previous_pairs, round_number)


class RoundRobinPairingStrategy(PairingStrategy):
    def resolve_total_rounds(self, participant_count: int, requested_rounds: int) -> int:
        return participant_count - 1 if participant_count % 2 == 0 else participant_count

    def generate_pairings(
        self,
        candidates: list[StandingCandidate],
        previous_pairs: set[tuple[int, int]],
        round_number: int,
        *,
        is_random: bool = False,
        seed: str = "",
    ) -> list[PairingEntry]:
        player_ids = [candidate.player_id for candidate in candidates]
        if is_random:
            random.Random(seed).shuffle(player_ids)
        schedule = generate_round_robin_schedule(player_ids)
        if round_number <= len(schedule):
            return schedule[round_number - 1]
        return []


class KnockoutPairingStrategy(PairingStrategy):
    active_only = True

    def resolve_total_rounds(self, participant_count: int, requested_rounds: int) -> int:
        return max(1, math.ceil(math.log2(participant_count)))

    def generate_pairings(
        self,
        candidates: list[StandingCandidate],
        previous_pairs: set[tuple[int, int]],
        round_number: int,
        *,
        is_random: bool = False,
        seed: str = "",
    ) -> list[PairingEntry]:
        prepared = randomize_candidates(candidates, seed) if is_random else candidates
        return generate_knockout_pairings(prepared, round_number)


PAIRING_STRATEGIES: dict[str, PairingStrategy] = {
    "SWISS": SwissPairingStrategy(),
    "ARENA": ArenaPairingStrategy(),
    "ROUND_ROBIN": RoundRobinPairingStrategy(),
    "KNOCKOUT": KnockoutPairingStrategy(),
}


def get_pairing_strategy(format_key: str) -> PairingStrategy:
    return PAIRING_STRATEGIES.get(format_key, PAIRING_STRATEGIES["SWISS"])


def generate_swiss_pairings(
    candidates: list[StandingCandidate],
    previous_pairs: set[tuple[int, int]],
    round_number: int,
) -> list[PairingEntry]:
    return PAIRING_STRATEGIES["SWISS"].generate_pairings(candidates, previous_pairs, round_number)


def generate_arena_pairings(
    candidates: list[StandingCandidate],
    previous_pairs: set[tuple[int, int]],
    round_number: int,
) -> list[PairingEntry]:
    return PAIRING_STRATEGIES["ARENA"].generate_pairings(candidates, previous_pairs, round_number)


def generate_round_robin_schedule(player_ids: list[int]) -> list[list[PairingEntry]]:
    ordered_ids: list[int | None] = sorted(player_ids)
    if len(ordered_ids) < 2:
        return []
    if len(ordered_ids) % 2 == 1:
        ordered_ids.append(None)

    player_count = len(ordered_ids)
    round_count = player_count - 1
    half = player_count // 2
    rotation = list(ordered_ids)
    schedule: list[list[PairingEntry]] = []

    for round_index in range(round_count):
        round_number = round_index + 1
        round_pairings: list[PairingEntry] = []
        board_number = 1
        for slot in range(half):
            first = rotation[slot]
            second = rotation[player_count - 1 - slot]
            if first is None and second is None:
                continue
            if first is None or second is None:
                bye_player = second if first is None else first
                round_pairings.append(
                    PairingEntry(
                        board_number=board_number,
                        white_player_id=bye_player,
                        black_player_id=None,
                        is_bye=True,
                    )
                )
            else:
                white_id, black_id = _assign_colors(first, second, round_number, board_number)
                round_pairings.append(
                    PairingEntry(
                        board_number=board_number,
                        white_player_id=white_id,
                        black_player_id=black_id,
                    )
                )
            board_number += 1
        schedule.append(round_pairings)
        rotation = [rotation[0], rotation[-1], *rotation[1:-1]]

    return schedule


def generate_knockout_pairings(
    candidates: list[StandingCandidate],
    round_number: int,
) -> list[PairingEntry]:
    ordered = sorted(candidates, key=lambda item: (-item.seed_rating, item.player_id))
    pairings: list[PairingEntry] = []
    board_number = 1

    if round_number == 1:
        left_index = 0
        right_index = len(ordered) - 1
        while left_index < right_index:
            first = ordered[left_index]
            second = ordered[right_index]
            white_id, black_id = _assign_colors(
                first.player_id,
                second.player_id,
                round_number,
                board_number,
            )
            pairings.append(
                PairingEntry(
                    board_number=board_number,
                    white_player_id=white_id,
                    black_player_id=black_id,
                )
            )
            left_index += 1
            right_index -= 1
            board_number += 1
        if left_index == right_index:
            pairings.append(
                PairingEntry(
                    board_number=board_number,
                    white_player_id=ordered[left_index].player_id,
                    black_player_id=None,
                    is_bye=True,
                )
            )
        return pairings

    index = 0
    while index + 1 < len(ordered):
        white_id, black_id = _assign_colors(
            ordered[index].player_id,
            ordered[index + 1].player_id,
            round_number,
            board_number,
        )
        pairings.append(
            PairingEntry(
                board_number=board_number,
                white_player_id=white_id,
                black_player_id=black_id,
            )
        )
        index += 2
        board_number += 1

    if index < len(ordered):
        pairings.append(
            PairingEntry(
                board_number=board_number,
                white_player_id=ordered[index].player_id,
                black_player_id=None,
                is_bye=True,
            )
        )
    return pairings
