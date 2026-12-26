from django.urls import path

from config.constants import API_ROUTES, URL_NAMES

from .views import GameMessagesView

urlpatterns = [
    path(
        API_ROUTES["GAME_MESSAGES"],
        GameMessagesView.as_view(),
        name=URL_NAMES["GAME_MESSAGES"],
    ),
]
