from django.urls import path

from config.constants import API_ROUTES, URL_NAMES

from .views import (
    DailyPuzzleView,
    OpeningsLibraryView,
    PuzzleHistoryView,
    SubmitPuzzleAttemptView,
)

urlpatterns = [
    path(
        API_ROUTES["PUZZLES_DAILY"],
        DailyPuzzleView.as_view(),
        name=URL_NAMES["PUZZLES_DAILY"],
    ),
    path(
        API_ROUTES["PUZZLES_ATTEMPT"],
        SubmitPuzzleAttemptView.as_view(),
        name=URL_NAMES["PUZZLES_ATTEMPT"],
    ),
    path(
        API_ROUTES["PUZZLES_HISTORY"],
        PuzzleHistoryView.as_view(),
        name=URL_NAMES["PUZZLES_HISTORY"],
    ),
    path(
        API_ROUTES["LEARNING_OPENINGS"],
        OpeningsLibraryView.as_view(),
        name=URL_NAMES["LEARNING_OPENINGS"],
    ),
]
