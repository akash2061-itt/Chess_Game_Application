from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Max, Q, Sum
from django.utils import timezone

from config.constants import (
    LEADERBOARD_DEFAULT_LIMIT,
    LEADERBOARD_MONTHLY_DAYS,
    LEADERBOARD_PERIOD_GLOBAL,
    LEADERBOARD_PERIOD_MONTHLY,
    LEADERBOARD_PERIOD_WEEKLY,
    LEADERBOARD_WEEKLY_DAYS,
    PUZZLE_RUSH_LEADERBOARD_LIMIT,
    RATING_FIELD_BY_CATEGORY,
)

User = get_user_model()


def normalize_rating_category(category: str | None) -> str | None:
    if not category:
        return None
    normalized = category.strip().upper()
    return normalized if normalized in RATING_FIELD_BY_CATEGORY else None


@dataclass(frozen=True)
class RankedEntry:
    rank: int
    payload: dict

    def to_dict(self) -> dict:
        return {"rank": self.rank, **self.payload}


class LeaderboardProvider(ABC):
    default_limit: int = LEADERBOARD_DEFAULT_LIMIT

    @abstractmethod
    def collect_entries(self, **filters) -> list[dict]:
        raise NotImplementedError

    def sort_entries(self, entries: list[dict]) -> list[dict]:
        return entries

    def build_metadata(self, **filters) -> dict:
        return {}

    def get_leaderboard(self, *, limit: int | None = None, **filters) -> dict:
        effective_limit = limit if limit is not None else self.default_limit
        entries = self.sort_entries(self.collect_entries(**filters))
        ranked = [
            RankedEntry(rank=index + 1, payload=entry).to_dict()
            for index, entry in enumerate(entries[:effective_limit])
        ]
        now = filters.get("current_time") or timezone.now()
        return {
            **self.build_metadata(**filters),
            "generated_at": now.isoformat(),
            "entries": ranked,
        }


def count_rating_record(
    user_id: int,
    since_time=None,
    category: str | None = None,
) -> dict:
    from .models import RatingHistory

    queryset = RatingHistory.objects.filter(player_id=user_id)
    if since_time is not None:
        queryset = queryset.filter(created_at__gte=since_time)
    if category is not None:
        queryset = queryset.filter(time_control_category=category)
    aggregated = queryset.aggregate(
        total=Count("id"),
        wins=Count("id", filter=Q(outcome=RatingHistory.Outcome.WIN)),
        losses=Count("id", filter=Q(outcome=RatingHistory.Outcome.LOSS)),
        draws=Count("id", filter=Q(outcome=RatingHistory.Outcome.DRAW)),
        period_delta=Sum("rating_delta"),
    )
    return {
        "total_games": aggregated["total"] or 0,
        "wins": aggregated["wins"] or 0,
        "losses": aggregated["losses"] or 0,
        "draws": aggregated["draws"] or 0,
        "period_delta": aggregated["period_delta"] or 0,
    }


class EloLeaderboardProvider(LeaderboardProvider):
    default_limit = LEADERBOARD_DEFAULT_LIMIT

    def _resolve_period(self, period: str | None, now):
        normalized_period = (period or LEADERBOARD_PERIOD_GLOBAL).strip().lower()
        if normalized_period == LEADERBOARD_PERIOD_WEEKLY:
            return normalized_period, now - timedelta(days=LEADERBOARD_WEEKLY_DAYS)
        if normalized_period == LEADERBOARD_PERIOD_MONTHLY:
            return normalized_period, now - timedelta(days=LEADERBOARD_MONTHLY_DAYS)
        return LEADERBOARD_PERIOD_GLOBAL, None

    def collect_entries(self, **filters) -> list[dict]:
        from .models import RatingHistory

        now = filters.get("current_time") or timezone.now()
        _, since_time = self._resolve_period(filters.get("period"), now)
        normalized_category = normalize_rating_category(filters.get("category"))

        eligible_users = User.objects.filter(status=User.Status.ACTIVE, is_active=True)
        if since_time is not None:
            history_filter = RatingHistory.objects.filter(created_at__gte=since_time)
            if normalized_category is not None:
                history_filter = history_filter.filter(time_control_category=normalized_category)
            eligible_user_ids = history_filter.values_list("player_id", flat=True).distinct()
            eligible_users = eligible_users.filter(id__in=eligible_user_ids)

        entries = []
        for player in eligible_users:
            stats = count_rating_record(
                player.id,
                since_time=since_time,
                category=normalized_category,
            )
            display_rating = (
                player.get_rating_for_category(normalized_category)
                if normalized_category
                else player.rating
            )
            entries.append(
                {
                    "player_id": player.id,
                    "username": player.username,
                    "rating": display_rating,
                    "ratings": player.get_ratings_map(),
                    "country": player.country,
                    "wins": stats["wins"],
                    "losses": stats["losses"],
                    "draws": stats["draws"],
                    "total_games": stats["total_games"],
                    "period_delta": stats["period_delta"],
                }
            )
        return entries

    def sort_entries(self, entries: list[dict]) -> list[dict]:
        return sorted(
            entries,
            key=lambda entry: (-entry["rating"], -entry["wins"], entry["player_id"]),
        )

    def build_metadata(self, **filters) -> dict:
        now = filters.get("current_time") or timezone.now()
        normalized_period, _ = self._resolve_period(filters.get("period"), now)
        return {
            "period": normalized_period,
            "category": normalize_rating_category(filters.get("category")),
        }


class PuzzleRushLeaderboardProvider(LeaderboardProvider):
    default_limit = PUZZLE_RUSH_LEADERBOARD_LIMIT

    def _normalize_mode(self, mode: str | None) -> str:
        from apps.learning.models import PuzzleRushRun

        normalized = (mode or PuzzleRushRun.Mode.FIVE_MIN).strip().upper()
        if normalized in PuzzleRushRun.Mode.values:
            return normalized
        return PuzzleRushRun.Mode.FIVE_MIN

    def collect_entries(self, **filters) -> list[dict]:
        from apps.learning.models import PuzzleRushRun

        normalized_mode = self._normalize_mode(filters.get("mode"))
        rows = (
            PuzzleRushRun.objects.filter(mode=normalized_mode)
            .values("player_id", "player__username")
            .annotate(best_score=Max("score"))
        )
        return [
            {
                "player_id": row["player_id"],
                "username": row["player__username"],
                "score": row["best_score"],
            }
            for row in rows
        ]

    def sort_entries(self, entries: list[dict]) -> list[dict]:
        return sorted(
            entries,
            key=lambda entry: (-entry["score"], entry["username"].lower(), entry["player_id"]),
        )

    def build_metadata(self, **filters) -> dict:
        return {"mode": self._normalize_mode(filters.get("mode"))}


LEADERBOARD_PROVIDERS: dict[str, LeaderboardProvider] = {
    "ELO": EloLeaderboardProvider(),
    "PUZZLE_RUSH": PuzzleRushLeaderboardProvider(),
}


def get_leaderboard_provider(kind: str) -> LeaderboardProvider:
    if kind not in LEADERBOARD_PROVIDERS:
        raise ValueError(f"Unknown leaderboard provider: {kind}")
    return LEADERBOARD_PROVIDERS[kind]
