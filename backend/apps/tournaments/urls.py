from django.urls import path

from config.constants import API_ROUTES, URL_NAMES

from .views import (
    TournamentCurrentRoundView,
    TournamentDetailView,
    TournamentListCreateView,
    TournamentMessagesView,
    TournamentPairingResultView,
    TournamentRegisterView,
    TournamentStandingsView,
    TournamentStartView,
)

urlpatterns = [
    path(
        API_ROUTES["TOURNAMENTS_LIST_CREATE"],
        TournamentListCreateView.as_view(),
        name=URL_NAMES["TOURNAMENTS_LIST_CREATE"],
    ),
    path(
        API_ROUTES["TOURNAMENT_DETAIL"],
        TournamentDetailView.as_view(),
        name=URL_NAMES["TOURNAMENT_DETAIL"],
    ),
    path(
        API_ROUTES["TOURNAMENT_REGISTER"],
        TournamentRegisterView.as_view(),
        name=URL_NAMES["TOURNAMENT_REGISTER"],
    ),
    path(
        API_ROUTES["TOURNAMENT_START"],
        TournamentStartView.as_view(),
        name=URL_NAMES["TOURNAMENT_START"],
    ),
    path(
        API_ROUTES["TOURNAMENT_STANDINGS"],
        TournamentStandingsView.as_view(),
        name=URL_NAMES["TOURNAMENT_STANDINGS"],
    ),
    path(
        API_ROUTES["TOURNAMENT_CURRENT_ROUND"],
        TournamentCurrentRoundView.as_view(),
        name=URL_NAMES["TOURNAMENT_CURRENT_ROUND"],
    ),
    path(
        API_ROUTES["TOURNAMENT_PAIRING_RESULT"],
        TournamentPairingResultView.as_view(),
        name=URL_NAMES["TOURNAMENT_PAIRING_RESULT"],
    ),
    path(
        API_ROUTES["TOURNAMENT_MESSAGES"],
        TournamentMessagesView.as_view(),
        name=URL_NAMES["TOURNAMENT_MESSAGES"],
    ),
]
