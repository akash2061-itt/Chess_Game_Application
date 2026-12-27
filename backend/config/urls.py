from django.contrib import admin
from django.urls import include, path

from .constants import ADMIN_PREFIX, API_PREFIX

urlpatterns = [
    path(ADMIN_PREFIX, admin.site.urls),
    path(API_PREFIX, include("apps.accounts.urls")),
    path(API_PREFIX, include("apps.moderation.urls")),
    path(API_PREFIX, include("apps.games.urls")),
    path(API_PREFIX, include("apps.ratings.urls")),
    path(API_PREFIX, include("apps.matchmaking.urls")),
    path(API_PREFIX, include("apps.ai.urls")),
    path(API_PREFIX, include("apps.learning.urls")),
    path(API_PREFIX, include("apps.notifications.urls")),
    path(API_PREFIX, include("apps.social.urls")),
    path(API_PREFIX, include("apps.chat.urls")),
    path(API_PREFIX, include("apps.tournaments.urls")),
]
