from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max, Min, Q
from rest_framework.exceptions import NotFound

from apps.games.models import Game
from config.constants import (
    LEADERBOARD_DEFAULT_LIMIT,
    LEADERBOARD_PERIOD_GLOBAL,
    PERCENTAGE_SCALE,
    PUBLIC_RATING_HISTORY_LIMIT,
    RECENT_RATING_HISTORY_LIMIT,
    TIME_CONTROL_CATEGORIES,
)

from .calculator import IRatingCalculator, StandardEloCalculator, actual_scores_for_result
from .leaderboards import count_rating_record, get_leaderboard_provider, normalize_rating_category
from .models import RatingHistory

User = get_user_model()


def _serialize_history_entry(entry: RatingHistory) -> dict:
    return {
        "game_id": str(entry.game_id),
        "time_control_category": entry.time_control_category,
        "opponent_id": entry.opponent_id,
        "opponent_username": entry.opponent.username if entry.opponent else "Unknown",
        "old_rating": entry.old_rating,
        "new_rating": entry.new_rating,
        "rating_delta": entry.rating_delta,
        "outcome": entry.outcome,
        "created_at": entry.created_at.isoformat(),
    }


def _compute_completed_game_stats(user, category: str | None = None) -> dict:
    completed_games = Game.objects.filter(
        Q(white_player=user) | Q(black_player=user),
        status=Game.Status.COMPLETED,
    )
    if category is not None:
        completed_games = completed_games.filter(time_control_category=category)
    total_games = completed_games.count()
    wins = completed_games.filter(winner=user).count()
    draws = completed_games.filter(result=Game.Result.DRAW).count()
    losses = total_games - wins - draws
    win_rate = round((wins / total_games) * PERCENTAGE_SCALE, 1) if total_games > 0 else 0.0
    return {
        "total_games": total_games,
        "wins": wins,
        "losses": losses,
        "draws": draws,
        "win_rate": win_rate,
    }


def _resolve_rating_bounds(history_queryset, current_rating: int) -> tuple[int, int]:
    bounds = history_queryset.aggregate(
        peak_rating=Max("new_rating"),
        lowest_rating=Min("new_rating"),
    )
    peak_rating = max(current_rating, bounds["peak_rating"] or current_rating)
    lowest_rating = min(current_rating, bounds["lowest_rating"] or current_rating)
    return peak_rating, lowest_rating


def _history_queryset_for_player(player, category: str | None):
    queryset = RatingHistory.objects.filter(player=player).select_related("opponent")
    if category:
        queryset = queryset.filter(time_control_category=category)
    return queryset


class RatingService:
    def __init__(self, calculator: IRatingCalculator | None = None):
        self.calculator = calculator or StandardEloCalculator()

    @transaction.atomic
    def apply_game_result(self, game: Game) -> bool:
        if (
            not game.is_rated
            or game.ratings_applied
            or game.status != Game.Status.COMPLETED
            or game.result == Game.Result.ONGOING
            or game.white_player_id is None
            or game.black_player_id is None
        ):
            return False

        claimed_rows = Game.objects.filter(
            pk=game.pk,
            is_rated=True,
            ratings_applied=False,
            status=Game.Status.COMPLETED,
        ).update(ratings_applied=True)

        if claimed_rows != 1:
            return False

        category = game.time_control_category
        white_player = User.objects.get(pk=game.white_player_id)
        black_player = User.objects.get(pk=game.black_player_id)

        white_old_rating = white_player.get_rating_for_category(category)
        black_old_rating = black_player.get_rating_for_category(category)

        white_score, white_outcome, black_outcome = actual_scores_for_result(game.result)
        elo_update = self.calculator.calculate_pair(
            white_old_rating,
            black_old_rating,
            white_score,
        )

        white_fields = white_player.set_rating_for_category(category, elo_update.white_new_rating)
        black_fields = black_player.set_rating_for_category(category, elo_update.black_new_rating)
        white_player.save(update_fields=white_fields)
        black_player.save(update_fields=black_fields)

        RatingHistory.objects.bulk_create(
            [
                RatingHistory(
                    game=game,
                    player=white_player,
                    opponent=black_player,
                    time_control_category=category,
                    old_rating=elo_update.white_old_rating,
                    new_rating=elo_update.white_new_rating,
                    rating_delta=elo_update.white_delta,
                    outcome=white_outcome,
                ),
                RatingHistory(
                    game=game,
                    player=black_player,
                    opponent=white_player,
                    time_control_category=category,
                    old_rating=elo_update.black_old_rating,
                    new_rating=elo_update.black_new_rating,
                    rating_delta=elo_update.black_delta,
                    outcome=black_outcome,
                ),
            ]
        )
        return True

    def _build_category_statistics(self, user, category: str) -> dict:
        current_rating = user.get_rating_for_category(category)
        history_queryset = _history_queryset_for_player(user, category)
        peak_rating, lowest_rating = _resolve_rating_bounds(history_queryset, current_rating)
        return {
            "current_rating": current_rating,
            "peak_rating": peak_rating,
            "lowest_rating": lowest_rating,
            **_compute_completed_game_stats(user, category=category),
        }

    def get_player_statistics(self, user, category: str | None = None) -> dict:
        normalized_category = normalize_rating_category(category)
        current_rating = (
            user.get_rating_for_category(normalized_category)
            if normalized_category
            else user.rating
        )
        history_queryset = _history_queryset_for_player(user, normalized_category)
        peak_rating, lowest_rating = _resolve_rating_bounds(history_queryset, current_rating)
        recent_entries = [
            _serialize_history_entry(entry)
            for entry in history_queryset[:RECENT_RATING_HISTORY_LIMIT]
        ]
        completed_stats = _compute_completed_game_stats(user, category=normalized_category)
        overall_stats = (
            _compute_completed_game_stats(user, category=None)
            if normalized_category
            else completed_stats
        )
        from apps.social.models import Friendship
        from .achievements import build_player_achievements

        friend_count = Friendship.objects.filter(
            Q(requester=user) | Q(addressee=user),
            status=Friendship.Status.ACCEPTED,
        ).count()
        overall_peak, _ = _resolve_rating_bounds(
            _history_queryset_for_player(user, None),
            user.rating,
        )
        achievements = build_player_achievements(
            total_games=overall_stats["total_games"],
            wins=overall_stats["wins"],
            peak_rating=overall_peak,
            friend_count=friend_count,
            trophy_count=user.trophies.count(),
        )
        return {
            "user_id": user.id,
            "username": user.username,
            "category": normalized_category,
            "current_rating": current_rating,
            "ratings": user.get_ratings_map(),
            "by_category": {
                item: self._build_category_statistics(user, item)
                for item in TIME_CONTROL_CATEGORIES
            },
            "peak_rating": peak_rating,
            "lowest_rating": lowest_rating,
            **completed_stats,
            "achievements": achievements,
            "recent_history": recent_entries,
        }

    def get_player_rating(self, player_id: int, category: str | None = None) -> dict:
        try:
            player = User.objects.get(pk=player_id, status=User.Status.ACTIVE, is_active=True)
        except User.DoesNotExist:
            raise NotFound("Player not found.")

        normalized_category = normalize_rating_category(category)
        active_rating = (
            player.get_rating_for_category(normalized_category)
            if normalized_category
            else player.rating
        )
        rated_stats = count_rating_record(player.id, category=normalized_category)
        history_queryset = _history_queryset_for_player(player, normalized_category)
        recent_entries = [
            _serialize_history_entry(entry)
            for entry in history_queryset[:PUBLIC_RATING_HISTORY_LIMIT]
        ]
        return {
            "player_id": player.id,
            "username": player.username,
            "category": normalized_category,
            "rating": active_rating,
            "ratings": player.get_ratings_map(),
            "country": player.country,
            "total_rated_games": rated_stats["total_games"],
            "wins": rated_stats["wins"],
            "losses": rated_stats["losses"],
            "draws": rated_stats["draws"],
            "recent_history": recent_entries,
        }

    def get_leaderboard(
        self,
        period: str = LEADERBOARD_PERIOD_GLOBAL,
        category: str | None = None,
        limit: int = LEADERBOARD_DEFAULT_LIMIT,
        current_time=None,
    ) -> dict:
        provider = get_leaderboard_provider("ELO")
        return provider.get_leaderboard(
            period=period,
            category=category,
            limit=limit,
            current_time=current_time,
        )
