from django.urls import path

from config.constants import API_ROUTES, URL_NAMES

from .views import (
    DailyPuzzleView,
    OpeningsLibraryView,
    PuzzleGenerateView,
    PuzzleHistoryView,
    PuzzleListView,
    PuzzleRushRunsView,
    PuzzleRushSummaryView,
    SubmitPuzzleAttemptView,
)

urlpatterns = [
    path(
        API_ROUTES["PUZZLES_LIST"],
        PuzzleListView.as_view(),
        name=URL_NAMES["PUZZLES_LIST"],
    ),
    path(
        API_ROUTES["PUZZLES_GENERATE"],
        PuzzleGenerateView.as_view(),
        name=URL_NAMES["PUZZLES_GENERATE"],
    ),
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
        API_ROUTES["PUZZLES_RUSH"],
        PuzzleRushSummaryView.as_view(),
        name=URL_NAMES["PUZZLES_RUSH"],
    ),
    path(
        API_ROUTES["PUZZLES_RUSH_RUNS"],
        PuzzleRushRunsView.as_view(),
        name=URL_NAMES["PUZZLES_RUSH_RUNS"],
    ),
    path(
        API_ROUTES["LEARNING_OPENINGS"],
        OpeningsLibraryView.as_view(),
        name=URL_NAMES["LEARNING_OPENINGS"],
    ),
]
