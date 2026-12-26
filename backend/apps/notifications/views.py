from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsActivePlayer

from .services import DatabaseNotificationService

notification_service = DatabaseNotificationService()


class NotificationListView(APIView):
    permission_classes = [IsActivePlayer]

    def get(self, request):
        payload = notification_service.list_for_user(request.user)
        return Response(payload, status=status.HTTP_200_OK)


class NotificationReadView(APIView):
    permission_classes = [IsActivePlayer]

    def patch(self, request, notification_id: int):
        payload = notification_service.mark_read(request.user, notification_id)
        return Response(payload, status=status.HTTP_200_OK)


class NotificationReadAllView(APIView):
    permission_classes = [IsActivePlayer]

    def post(self, request):
        updated_count = notification_service.mark_all_read(request.user)
        return Response({"updated_count": updated_count}, status=status.HTTP_200_OK)
