from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Notification
from .services import DatabaseNotificationService

User = get_user_model()
VALID_PASSWORD = "StrongPassword123!"


class NotificationAPITests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="notif_alice",
            email="notif_alice@example.com",
            password=VALID_PASSWORD,
        )
        self.bob = User.objects.create_user(
            username="notif_bob",
            email="notif_bob@example.com",
            password=VALID_PASSWORD,
        )
        self.service = DatabaseNotificationService()

    def test_list_and_mark_read_enforces_recipient_ownership(self):
        first = self.service.notify(
            recipient=self.alice,
            notification_type=Notification.Type.SYSTEM,
            title="Welcome",
            message="Hello Alice",
        )
        self.service.notify(
            recipient=self.alice,
            notification_type=Notification.Type.FRIEND_REQUEST,
            title="Friend Request",
            message="Bob sent a request",
        )

        self.client.force_authenticate(user=self.alice)
        list_response = self.client.get(reverse("notifications-list"))
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["unread_count"], 2)
        self.assertEqual(len(list_response.data["notifications"]), 2)

        self.client.force_authenticate(user=self.bob)
        forbidden_read = self.client.patch(
            reverse("notification-read", kwargs={"notification_id": first.id})
        )
        self.assertEqual(forbidden_read.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.alice)
        read_response = self.client.patch(
            reverse("notification-read", kwargs={"notification_id": first.id})
        )
        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertTrue(read_response.data["is_read"])

        read_all_response = self.client.post(reverse("notifications-read-all"))
        self.assertEqual(read_all_response.status_code, status.HTTP_200_OK)
        self.assertEqual(read_all_response.data["updated_count"], 1)

        final_list = self.client.get(reverse("notifications-list"))
        self.assertEqual(final_list.data["unread_count"], 0)
