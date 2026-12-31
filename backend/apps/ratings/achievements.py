ACHIEVEMENT_DEFINITIONS = (
    ("first_game", "♟", "First Match", "Play 1 game", "#81b64c", "total_games", 1),
    ("first_win", "⚡", "First Victory", "Win 1 game", "#5c8bb0", "wins", 1),
    ("ten_games", "🧩", "Regular Player", "Play 10 games", "#e6912c", "total_games", 10),
    ("rating_1250", "📈", "Rising Elo", "Reach 1250 rating", "#1baca6", "peak_rating", 1250),
    ("social", "🤝", "Friendly Rival", "Add 1 friend", "#f0c15c", "friend_count", 1),
    ("trophy", "🏆", "Champion", "Win an e-trophy", "#d8a25e", "trophy_count", 1),
)


def build_player_achievements(
    *,
    total_games: int,
    wins: int,
    peak_rating: int,
    friend_count: int,
    trophy_count: int,
) -> list[dict]:
    metrics = {
        "total_games": total_games,
        "wins": wins,
        "peak_rating": peak_rating,
        "friend_count": friend_count,
        "trophy_count": trophy_count,
    }
    return [
        {
            "key": key,
            "icon": icon,
            "title": title,
            "detail": detail,
            "color": color,
            "unlocked": metrics[metric_key] >= threshold,
        }
        for key, icon, title, detail, color, metric_key, threshold in ACHIEVEMENT_DEFINITIONS
    ]
