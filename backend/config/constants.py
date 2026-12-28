API_PREFIX = "api/"
ADMIN_PREFIX = "admin/"

DEFAULT_API_PAGE_SIZE = 20
ACCESS_TOKEN_LIFETIME_HOURS = 2
REFRESH_TOKEN_LIFETIME_DAYS = 7

PROVISIONAL_ELO_RATING = 1200
ELO_K_FACTOR = 32
ELO_SCALE_FACTOR = 400
ELO_SCORE_WIN = 1.0
ELO_SCORE_DRAW = 0.5
ELO_SCORE_LOSS = 0.0
PERCENTAGE_SCALE = 100

MATCHMAKING_INITIAL_RANGE = 200
MATCHMAKING_WIDEN_STEP = 100
MATCHMAKING_WIDEN_INTERVAL_SECONDS = 30
MATCHMAKING_MAX_RANGE = 400
MATCHMAKING_AI_FALLBACK_SECONDS = 90
QUEUE_STATUS_IDLE = "IDLE"

AI_DIFFICULTY_BEGINNER = "BEGINNER"
AI_DIFFICULTY_INTERMEDIATE = "INTERMEDIATE"
AI_DIFFICULTY_ADVANCED = "ADVANCED"
AI_DIFFICULTY_MASTER = "MASTER"
AI_GUEST_ALLOWED_DIFFICULTIES = (AI_DIFFICULTY_BEGINNER, AI_DIFFICULTY_INTERMEDIATE)
AI_DIFFICULTY_SETTINGS = (
    {
        "key": AI_DIFFICULTY_BEGINNER,
        "label": "800 Elo",
        "elo_rating": 800,
        "guest_allowed": True,
        "skill_level": 1,
        "depth": 4,
        "time_limit_seconds": 0.1,
    },
    {
        "key": AI_DIFFICULTY_INTERMEDIATE,
        "label": "1400 Elo",
        "elo_rating": 1400,
        "guest_allowed": True,
        "skill_level": 7,
        "depth": 8,
        "time_limit_seconds": 0.25,
    },
    {
        "key": AI_DIFFICULTY_ADVANCED,
        "label": "2000 Elo",
        "elo_rating": 2000,
        "guest_allowed": False,
        "skill_level": 14,
        "depth": 12,
        "time_limit_seconds": 0.4,
    },
    {
        "key": AI_DIFFICULTY_MASTER,
        "label": "2600 Elo",
        "elo_rating": 2600,
        "guest_allowed": False,
        "skill_level": 20,
        "depth": 16,
        "time_limit_seconds": 0.6,
    },
)
AI_GUEST_GAME_ID = "guest"
AI_ENGINE_STOCKFISH = "STOCKFISH"
AI_ENGINE_MOCK = "MOCK"
AI_OPPONENT_DISPLAY_NAME = "Computer AI"
AI_ANALYSIS_TOP_MOVES = 3
AI_ANALYSIS_TIME_LIMIT_SECONDS = 0.35
AI_ANALYSIS_DEPTH = 12
AI_REVIEW_TIME_LIMIT_SECONDS = 0.08
AI_REVIEW_DEPTH = 10
AI_COACH_DISPLAY_NAME = "AI Coach"
AI_DEFAULT_ELO_RATING = 1400
AI_COACH_ANALYSIS_MULTIPV = 1
AI_COACH_BEST_MAX_CP_LOSS = 15
AI_COACH_GOOD_MAX_CP_LOSS = 50
AI_COACH_INACCURACY_MAX_CP_LOSS = 120
AI_COACH_MISTAKE_MAX_CP_LOSS = 250

AI_MOVE_INFO = "INFO"
AI_MOVE_BOOK = "BOOK"
AI_MOVE_BRILLIANT = "BRILLIANT"
AI_MOVE_GREAT = "GREAT"
AI_MOVE_BEST = "BEST"
AI_MOVE_GOOD = "GOOD"
AI_MOVE_INACCURACY = "INACCURACY"
AI_MOVE_MISTAKE = "MISTAKE"
AI_MOVE_BLUNDER = "BLUNDER"

ENGINE_MATE_CENTIPAWNS = 10000
CENTIPAWNS_PER_PAWN = 100
MOCK_TWO_PLY_REPLY_LIMIT = 20
EVAL_ZERO = "0.00"
EVAL_MATE = "Mate"
RESULT_WHITE_WIN_TEXT = "1-0"
RESULT_BLACK_WIN_TEXT = "0-1"

UCI_MIN_LENGTH = 4
UCI_MAX_LENGTH = 5
SQUARE_NAME_LENGTH = 2
PROMOTION_CHAR_LENGTH = 1
MAX_FEN_LENGTH = 128
PGN_DATE_FORMAT = "%Y.%m.%d"

PUZZLE_HISTORY_LIMIT = 20
PUZZLE_DAILY_GOAL = 3
PUZZLE_SOLVE_POINTS = 40
PUZZLE_DAILY_BONUS_POINTS = 60
PUZZLE_RUSH_LEADERBOARD_LIMIT = 15
PUZZLE_INVALID_FORMAT_MESSAGE = "Invalid move format. Use UCI notation such as e1e8."
PUZZLE_ILLEGAL_MOVE_MESSAGE = "That move is not legal in this puzzle position."
PUZZLE_CORRECT_MESSAGE = "Correct! Well played."
PUZZLE_RETRY_MESSAGE = "Not the best move — try again!"

LEADERBOARD_PERIOD_GLOBAL = "global"
LEADERBOARD_PERIOD_WEEKLY = "weekly"
LEADERBOARD_PERIOD_MONTHLY = "monthly"
LEADERBOARD_WEEKLY_DAYS = 7
LEADERBOARD_MONTHLY_DAYS = 30
LEADERBOARD_DEFAULT_LIMIT = 50
RECENT_RATING_HISTORY_LIMIT = 20
PUBLIC_RATING_HISTORY_LIMIT = 10

TIME_CONTROL_BULLET = "BULLET"
TIME_CONTROL_BLITZ = "BLITZ"
TIME_CONTROL_RAPID = "RAPID"
TIME_CONTROL_CLASSICAL = "CLASSICAL"

TIME_CONTROL_CATEGORIES = (
    TIME_CONTROL_BULLET,
    TIME_CONTROL_BLITZ,
    TIME_CONTROL_RAPID,
    TIME_CONTROL_CLASSICAL,
)

TIME_CONTROL_CHOICES = (
    (TIME_CONTROL_BULLET, "Bullet"),
    (TIME_CONTROL_BLITZ, "Blitz"),
    (TIME_CONTROL_RAPID, "Rapid"),
    (TIME_CONTROL_CLASSICAL, "Classical"),
)

RATING_FIELD_BY_CATEGORY = {
    TIME_CONTROL_BULLET: "rating_bullet",
    TIME_CONTROL_BLITZ: "rating_blitz",
    TIME_CONTROL_RAPID: "rating_rapid",
    TIME_CONTROL_CLASSICAL: "rating_classical",
}

MIN_USERNAME_LENGTH = 3
MAX_USERNAME_LENGTH = 50
MIN_PASSWORD_LENGTH = 8
PASSWORD_RESET_TIMEOUT_SECONDS = 3600
MAX_BIO_LENGTH = 500
MAX_COUNTRY_LENGTH = 64

PASSWORD_RESET_REQUEST_MESSAGE = (
    "If an account with that email exists, a password reset link has been sent."
)
PASSWORD_RESET_CONFIRM_MESSAGE = "Password has been reset successfully. You can now log in."
PASSWORD_RESET_INVALID_LINK_MESSAGE = "This password reset link is invalid or has expired."

MIN_REPORT_REASON_LENGTH = 3
MAX_REPORT_TEXT_LENGTH = 1000

BEARER_TOKEN_TYPE = "bearer"
EDITABLE_PROFILE_FIELDS = ("bio", "avatar_url", "country")

SUSPENDED_ACCOUNT_MESSAGE = "Account is suspended. Contact an administrator."

ROOM_CODE_LENGTH = 8
ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
MAX_ROOM_CODE_GENERATION_ATTEMPTS = 10

MIN_INITIAL_SECONDS = 30
MAX_INITIAL_SECONDS = 7200
MIN_INCREMENT_SECONDS = 0
MAX_INCREMENT_SECONDS = 120
DEFAULT_INITIAL_SECONDS = 600
DEFAULT_INCREMENT_SECONDS = 0
MILLISECONDS_PER_SECOND = 1000
ESTIMATED_MOVES_FOR_TIME_CONTROL = 40
BULLET_MAX_ESTIMATED_SECONDS = 179
BLITZ_MAX_ESTIMATED_SECONDS = 599
RAPID_MAX_ESTIMATED_SECONDS = 1799

DEFAULT_RECONNECT_TIMEOUT_SECONDS = 60
WAITING_ROOM_TIMEOUT_MINUTES = 15
ACTIVE_AI_GAME_TIMEOUT_MINUTES = 60
MAX_WEBSOCKET_MESSAGE_BYTES = 4096

WS_CLOSE_UNAUTHORIZED = 4401
WS_CLOSE_FORBIDDEN = 4403
WS_CLOSE_NOT_FOUND = 4404

GAME_GROUP_PREFIX = "game_"
WS_GAMES_ROUTE = r"^ws/games/(?P<game_id>[0-9a-f-]+)/$"

TIME_CONTROL_PRESETS = (
    {"category": "BULLET", "label": "1 + 0", "initial_seconds": 60, "increment_seconds": 0},
    {"category": "BULLET", "label": "2 + 1", "initial_seconds": 120, "increment_seconds": 1},
    {"category": "BLITZ", "label": "3 + 0", "initial_seconds": 180, "increment_seconds": 0},
    {"category": "BLITZ", "label": "3 + 2", "initial_seconds": 180, "increment_seconds": 2},
    {"category": "BLITZ", "label": "5 + 0", "initial_seconds": 300, "increment_seconds": 0},
    {"category": "BLITZ", "label": "5 + 3", "initial_seconds": 300, "increment_seconds": 3},
    {"category": "RAPID", "label": "10 + 0", "initial_seconds": 600, "increment_seconds": 0},
    {"category": "RAPID", "label": "10 + 5", "initial_seconds": 600, "increment_seconds": 5},
    {"category": "RAPID", "label": "15 + 10", "initial_seconds": 900, "increment_seconds": 10},
    {"category": "CLASSICAL", "label": "30 + 0", "initial_seconds": 1800, "increment_seconds": 0},
    {"category": "CLASSICAL", "label": "30 + 20", "initial_seconds": 1800, "increment_seconds": 20},
)

WS_INBOUND_EVENTS = {
    "JOIN": "game.join",
    "MOVE": "game.move",
    "RESIGN": "game.resign",
    "DRAW": "game.draw",
    "CLOCK": "game.clock",
    "RECONNECT": "game.reconnect",
    "CHAT": "game.chat",
}

WS_OUTBOUND_EVENTS = {
    "STATE": "game.state",
    "CLOCK": "game.clock",
    "ERROR": "game.error",
    "PLAYER_STATUS": "game.player_status",
    "CHAT": "game.chat",
}

PLAYER_SEARCH_LIMIT = 25
NOTIFICATION_LIST_LIMIT = 30
CHAT_MESSAGE_HISTORY_LIMIT = 100
MAX_CHAT_MESSAGE_LENGTH = 500
QUICK_CHAT_REACTIONS = ("👏", "🤝", "🔥", "😮", "GG", "GLHF")

TOURNAMENT_MIN_PLAYERS = 2
TOURNAMENT_DEFAULT_MAX_PLAYERS = 16
TOURNAMENT_MAX_PLAYERS_LIMIT = 128
TOURNAMENT_DEFAULT_ROUNDS = 3
TOURNAMENT_MAX_ROUNDS_LIMIT = 20
TOURNAMENT_DEFAULT_DURATION_MINUTES = 30
TOURNAMENT_WIN_POINTS = "1.0"
TOURNAMENT_DRAW_POINTS = "0.5"
TOURNAMENT_LOSS_POINTS = "0.0"

API_ROUTES = {
    "HEALTH": "health",
    "AUTH_REGISTER": "auth/register",
    "AUTH_LOGIN": "auth/login",
    "AUTH_LOGOUT": "auth/logout",
    "AUTH_CHANGE_PASSWORD": "auth/change-password",
    "AUTH_PASSWORD_RESET": "auth/password-reset",
    "AUTH_PASSWORD_RESET_CONFIRM": "auth/password-reset/confirm",
    "USERS_ME": "users/me",
    "USERS_ME_GAMES": "users/me/games",
    "USERS_ME_FAVORITE_GAMES": "users/me/games/favorites",
    "USERS_ME_STATISTICS": "users/me/statistics",
    "LEADERBOARD": "leaderboard",
    "PLAYER_RATING": "players/<int:player_id>/rating",
    "REPORT_CREATE": "reports",
    "REPORT_MINE": "reports/mine",
    "ADMIN_REPORTS": "admin/reports",
    "ADMIN_REPORT_REVIEW": "admin/reports/<int:report_id>",
    "ADMIN_USERS": "admin/users",
    "ADMIN_USER_SUSPEND": "admin/users/<int:user_id>/suspend",
    "ADMIN_USER_RESTORE": "admin/users/<int:user_id>/restore",
    "GAMES_LIST_CREATE": "games",
    "GAMES_JOIN": "games/join",
    "GAMES_ACTIVE": "games/active",
    "GAMES_TIME_CONTROLS": "games/time-controls",
    "GAMES_DETAIL": "games/<uuid:game_id>",
    "GAMES_RECORD": "games/<uuid:game_id>/record",
    "GAMES_FAVORITE": "games/<uuid:game_id>/favorite",
    "GAMES_EXPORT_PGN": "games/<uuid:game_id>/export/pgn",
    "GAMES_RESIGN": "games/<uuid:game_id>/resign",
    "GAMES_DRAW": "games/<uuid:game_id>/draw",
    "GAMES_TIMEOUT": "games/<uuid:game_id>/timeout",
    "MATCHMAKING_QUEUE": "matchmaking/queue",
    "AI_DIFFICULTIES": "ai/difficulties",
    "AI_ANALYZE": "ai/analyze",
    "AI_GAMES_CREATE": "ai/games",
    "AI_GAMES_GUEST_MOVE": "ai/games/guest/move",
    "AI_GAMES_DETAIL": "ai/games/<uuid:game_id>",
    "AI_GAMES_MOVE": "ai/games/<uuid:game_id>/move",
    "AI_GAMES_RESIGN": "ai/games/<uuid:game_id>/resign",
    "GAMES_REVIEW": "games/<uuid:game_id>/review",
    "PUZZLES_LIST": "puzzles",
    "PUZZLES_GENERATE": "puzzles/generate",
    "PUZZLES_DAILY": "puzzles/daily",
    "PUZZLES_ATTEMPT": "puzzles/<int:puzzle_id>/attempts",
    "PUZZLES_HISTORY": "puzzles/history",
    "PUZZLES_RUSH": "puzzles/rush",
    "PUZZLES_RUSH_RUNS": "puzzles/rush/runs",
    "PUZZLES_BATTLE_QUEUE": "puzzles/battle/queue",
    "PUZZLES_BATTLE_DETAIL": "puzzles/battle/<uuid:battle_id>",
    "PUZZLES_BATTLE_MOVE": "puzzles/battle/<uuid:battle_id>/move",
    "PUZZLES_BATTLE_RESIGN": "puzzles/battle/<uuid:battle_id>/resign",
    "LEARNING_OPENINGS": "learning/openings",
    "LEARNING_OPENING_DETAIL": "learning/openings/<str:opening_id>",
    "LEARNING_OPENINGS_SYNC": "learning/openings/sync",
    "PLAYERS_SEARCH": "players",
    "PLAYER_PROFILE": "players/<int:player_id>/profile",
    "FRIENDS_LIST": "friends",
    "FRIEND_REQUESTS": "friends/requests",
    "FRIEND_REQUEST_DETAIL": "friends/requests/<int:request_id>",
    "FRIEND_REMOVE": "friends/<int:friend_id>",
    "PLAYER_BLOCK": "friends/<int:player_id>/block",
    "INVITATIONS_LIST": "invitations",
    "GAME_INVITATIONS_CREATE": "games/<uuid:game_id>/invitations",
    "INVITATION_DETAIL": "invitations/<int:invitation_id>",
    "GAME_MESSAGES": "games/<uuid:game_id>/messages",
    "NOTIFICATIONS_LIST": "notifications",
    "NOTIFICATION_READ": "notifications/<int:notification_id>/read",
    "NOTIFICATIONS_READ_ALL": "notifications/read-all",
    "TOURNAMENTS_LIST_CREATE": "tournaments",
    "TOURNAMENT_DETAIL": "tournaments/<int:tournament_id>",
    "TOURNAMENT_REGISTER": "tournaments/<int:tournament_id>/register",
    "TOURNAMENT_START": "tournaments/<int:tournament_id>/start",
    "TOURNAMENT_STANDINGS": "tournaments/<int:tournament_id>/standings",
    "TOURNAMENT_CURRENT_ROUND": "tournaments/<int:tournament_id>/rounds/current",
    "TOURNAMENT_PAIRING_RESULT": "tournaments/<int:tournament_id>/pairings/<int:pairing_id>/result",
    "TOURNAMENT_MESSAGES": "tournaments/<int:tournament_id>/messages",
}

URL_NAMES = {
    "HEALTH": "health-check",
    "AUTH_REGISTER": "auth-register",
    "AUTH_LOGIN": "auth-login",
    "AUTH_LOGOUT": "auth-logout",
    "AUTH_CHANGE_PASSWORD": "auth-change-password",
    "AUTH_PASSWORD_RESET": "auth-password-reset",
    "AUTH_PASSWORD_RESET_CONFIRM": "auth-password-reset-confirm",
    "USERS_ME": "users-me",
    "USERS_ME_GAMES": "users-me-games",
    "USERS_ME_FAVORITE_GAMES": "users-me-favorite-games",
    "USERS_ME_STATISTICS": "users-me-statistics",
    "LEADERBOARD": "leaderboard",
    "PLAYER_RATING": "player-rating",
    "REPORT_CREATE": "report-create",
    "REPORT_MINE": "report-mine",
    "ADMIN_REPORTS": "admin-report-list",
    "ADMIN_REPORT_REVIEW": "admin-report-review",
    "ADMIN_USERS": "admin-user-list",
    "ADMIN_USER_SUSPEND": "admin-user-suspend",
    "ADMIN_USER_RESTORE": "admin-user-restore",
    "GAMES_LIST_CREATE": "games-create",
    "GAMES_JOIN": "games-join",
    "GAMES_ACTIVE": "games-active",
    "GAMES_TIME_CONTROLS": "games-time-controls",
    "GAMES_DETAIL": "games-detail",
    "GAMES_RECORD": "games-record",
    "GAMES_FAVORITE": "games-favorite",
    "GAMES_EXPORT_PGN": "games-export-pgn",
    "GAMES_RESIGN": "games-resign",
    "GAMES_DRAW": "games-draw",
    "GAMES_TIMEOUT": "games-timeout",
    "MATCHMAKING_QUEUE": "matchmaking-queue",
    "AI_DIFFICULTIES": "ai-difficulties",
    "AI_ANALYZE": "ai-analyze",
    "AI_GAMES_CREATE": "ai-games-create",
    "AI_GAMES_GUEST_MOVE": "ai-games-guest-move",
    "AI_GAMES_DETAIL": "ai-games-detail",
    "AI_GAMES_MOVE": "ai-games-move",
    "AI_GAMES_RESIGN": "ai-games-resign",
    "GAMES_REVIEW": "games-review",
    "PUZZLES_LIST": "puzzles-list",
    "PUZZLES_GENERATE": "puzzles-generate",
    "PUZZLES_DAILY": "puzzles-daily",
    "PUZZLES_ATTEMPT": "puzzles-attempt",
    "PUZZLES_HISTORY": "puzzles-history",
    "PUZZLES_RUSH": "puzzles-rush",
    "PUZZLES_RUSH_RUNS": "puzzles-rush-runs",
    "PUZZLES_BATTLE_QUEUE": "puzzles-battle-queue",
    "PUZZLES_BATTLE_DETAIL": "puzzles-battle-detail",
    "PUZZLES_BATTLE_MOVE": "puzzles-battle-move",
    "PUZZLES_BATTLE_RESIGN": "puzzles-battle-resign",
    "LEARNING_OPENINGS": "learning-openings",
    "LEARNING_OPENING_DETAIL": "learning-opening-detail",
    "LEARNING_OPENINGS_SYNC": "learning-openings-sync",
    "PLAYERS_SEARCH": "players-search",
    "PLAYER_PROFILE": "player-profile",
    "FRIENDS_LIST": "friends-list",
    "FRIEND_REQUESTS": "friend-requests-create",
    "FRIEND_REQUEST_DETAIL": "friend-request-detail",
    "FRIEND_REMOVE": "friend-remove",
    "PLAYER_BLOCK": "player-block",
    "INVITATIONS_LIST": "invitations-list",
    "GAME_INVITATIONS_CREATE": "game-invitations-create",
    "INVITATION_DETAIL": "invitation-detail",
    "GAME_MESSAGES": "game-messages",
    "NOTIFICATIONS_LIST": "notifications-list",
    "NOTIFICATION_READ": "notification-read",
    "NOTIFICATIONS_READ_ALL": "notifications-read-all",
    "TOURNAMENTS_LIST_CREATE": "tournaments-list-create",
    "TOURNAMENT_DETAIL": "tournament-detail",
    "TOURNAMENT_REGISTER": "tournament-register",
    "TOURNAMENT_START": "tournament-start",
    "TOURNAMENT_STANDINGS": "tournament-standings",
    "TOURNAMENT_CURRENT_ROUND": "tournament-current-round",
    "TOURNAMENT_PAIRING_RESULT": "tournament-pairing-result",
    "TOURNAMENT_MESSAGES": "tournament-messages",
}
