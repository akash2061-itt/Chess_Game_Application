API_PREFIX = "api/"
ADMIN_PREFIX = "admin/"

PROVISIONAL_ELO_RATING = 1200

MIN_USERNAME_LENGTH = 3
MAX_USERNAME_LENGTH = 50
MIN_PASSWORD_LENGTH = 8
MAX_BIO_LENGTH = 500
MAX_COUNTRY_LENGTH = 64

MIN_REPORT_REASON_LENGTH = 3
MAX_REPORT_TEXT_LENGTH = 1000

BEARER_TOKEN_TYPE = "bearer"
EDITABLE_PROFILE_FIELDS = ("bio", "avatar_url", "country")

SUSPENDED_ACCOUNT_MESSAGE = "Account is suspended. Contact an administrator."

API_ROUTES = {
    "HEALTH": "health",
    "AUTH_REGISTER": "auth/register",
    "AUTH_LOGIN": "auth/login",
    "AUTH_LOGOUT": "auth/logout",
    "AUTH_CHANGE_PASSWORD": "auth/change-password",
    "USERS_ME": "users/me",
    "REPORT_CREATE": "reports",
    "REPORT_MINE": "reports/mine",
    "ADMIN_REPORTS": "admin/reports",
    "ADMIN_REPORT_REVIEW": "admin/reports/<int:report_id>",
    "ADMIN_USERS": "admin/users",
    "ADMIN_USER_SUSPEND": "admin/users/<int:user_id>/suspend",
    "ADMIN_USER_RESTORE": "admin/users/<int:user_id>/restore",
}

URL_NAMES = {
    "HEALTH": "health-check",
    "AUTH_REGISTER": "auth-register",
    "AUTH_LOGIN": "auth-login",
    "AUTH_LOGOUT": "auth-logout",
    "AUTH_CHANGE_PASSWORD": "auth-change-password",
    "USERS_ME": "users-me",
    "REPORT_CREATE": "report-create",
    "REPORT_MINE": "report-mine",
    "ADMIN_REPORTS": "admin-report-list",
    "ADMIN_REPORT_REVIEW": "admin-report-review",
    "ADMIN_USERS": "admin-user-list",
    "ADMIN_USER_SUSPEND": "admin-user-suspend",
    "ADMIN_USER_RESTORE": "admin-user-restore",
}
