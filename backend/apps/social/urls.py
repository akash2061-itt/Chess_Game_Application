from django.urls import path

from config.constants import API_ROUTES, URL_NAMES

from .views import (
    BlockPlayerView,
    CreateGameInvitationView,
    FriendsListView,
    GameInvitationsListView,
    PlayerSearchView,
    PublicPlayerProfileView,
    RemoveFriendView,
    RespondFriendRequestView,
    RespondGameInvitationView,
    SendFriendRequestView,
)

urlpatterns = [
    path(
        API_ROUTES["PLAYERS_SEARCH"],
        PlayerSearchView.as_view(),
        name=URL_NAMES["PLAYERS_SEARCH"],
    ),
    path(
        API_ROUTES["PLAYER_PROFILE"],
        PublicPlayerProfileView.as_view(),
        name=URL_NAMES["PLAYER_PROFILE"],
    ),
    path(
        API_ROUTES["FRIENDS_LIST"],
        FriendsListView.as_view(),
        name=URL_NAMES["FRIENDS_LIST"],
    ),
    path(
        API_ROUTES["FRIEND_REQUESTS"],
        SendFriendRequestView.as_view(),
        name=URL_NAMES["FRIEND_REQUESTS"],
    ),
    path(
        API_ROUTES["FRIEND_REQUEST_DETAIL"],
        RespondFriendRequestView.as_view(),
        name=URL_NAMES["FRIEND_REQUEST_DETAIL"],
    ),
    path(
        API_ROUTES["FRIEND_REMOVE"],
        RemoveFriendView.as_view(),
        name=URL_NAMES["FRIEND_REMOVE"],
    ),
    path(
        API_ROUTES["PLAYER_BLOCK"],
        BlockPlayerView.as_view(),
        name=URL_NAMES["PLAYER_BLOCK"],
    ),
    path(
        API_ROUTES["INVITATIONS_LIST"],
        GameInvitationsListView.as_view(),
        name=URL_NAMES["INVITATIONS_LIST"],
    ),
    path(
        API_ROUTES["GAME_INVITATIONS_CREATE"],
        CreateGameInvitationView.as_view(),
        name=URL_NAMES["GAME_INVITATIONS_CREATE"],
    ),
    path(
        API_ROUTES["INVITATION_DETAIL"],
        RespondGameInvitationView.as_view(),
        name=URL_NAMES["INVITATION_DETAIL"],
    ),
]
