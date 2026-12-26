from django.urls import path

from config.constants import API_ROUTES, URL_NAMES

from .views import NotificationListView, NotificationReadAllView, NotificationReadView

urlpatterns = [
    path(
        API_ROUTES["NOTIFICATIONS_LIST"],
        NotificationListView.as_view(),
        name=URL_NAMES["NOTIFICATIONS_LIST"],
    ),
    path(
        API_ROUTES["NOTIFICATION_READ"],
        NotificationReadView.as_view(),
        name=URL_NAMES["NOTIFICATION_READ"],
    ),
    path(
        API_ROUTES["NOTIFICATIONS_READ_ALL"],
        NotificationReadAllView.as_view(),
        name=URL_NAMES["NOTIFICATIONS_READ_ALL"],
    ),
]
