from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.games.models import Game
from apps.games.services import GameService
from apps.notifications.models import Notification

from .models import Friendship, GameInvitation

User = get_user_model()
VALID_PASSWORD = "StrongPassword123!"


class SocialAndInvitationAPITests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="social_alice",
            email="social_alice@example.com",
            password=VALID_PASSWORD,
            rating=1300,
        )
        self.bob = User.objects.create_user(
            username="social_bob",
            email="social_bob@example.com",
            password=VALID_PASSWORD,
            rating=1250,
        )
        self.carol = User.objects.create_user(
            username="social_carol",
            email="social_carol@example.com",
            password=VALID_PASSWORD,
            rating=1400,
        )
        self.game_service = GameService()

    def test_friend_request_rules_search_accept_remove_and_block(self):
        self.client.force_authenticate(user=self.alice)

        self_request = self.client.post(
            reverse("friend-requests-create"),
            {"addressee_id": self.alice.id},
            format="json",
        )
        self.assertEqual(self_request.status_code, status.HTTP_400_BAD_REQUEST)

        create_response = self.client.post(
            reverse("friend-requests-create"),
            {"addressee_id": self.bob.id},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        request_id = create_response.data["id"]

        duplicate_response = self.client.post(
            reverse("friend-requests-create"),
            {"addressee_id": self.bob.id},
            format="json",
        )
        self.assertEqual(duplicate_response.status_code, status.HTTP_400_BAD_REQUEST)

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.bob,
                notification_type=Notification.Type.FRIEND_REQUEST,
            ).exists()
        )

        search_response = self.client.get(reverse("players-search"), {"query": "social_bob"})
        self.assertEqual(search_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(search_response.data), 1)
        self.assertEqual(search_response.data[0]["relationship_status"], "PENDING_SENT")

        self.client.force_authenticate(user=self.bob)
        accept_response = self.client.patch(
            reverse("friend-request-detail", kwargs={"request_id": request_id}),
            {"action": "accept"},
            format="json",
        )
        self.assertEqual(accept_response.status_code, status.HTTP_200_OK)
        self.assertEqual(accept_response.data["status"], Friendship.Status.ACCEPTED)

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.alice,
                notification_type=Notification.Type.FRIEND_ACCEPTED,
            ).exists()
        )

        self.client.force_authenticate(user=self.alice)
        friends_response = self.client.get(reverse("friends-list"))
        self.assertEqual(len(friends_response.data["friends"]), 1)

        remove_response = self.client.delete(
            reverse("friend-remove", kwargs={"friend_id": self.bob.id})
        )
        self.assertEqual(remove_response.status_code, status.HTTP_204_NO_CONTENT)

        block_response = self.client.post(
            reverse("player-block", kwargs={"player_id": self.bob.id})
        )
        self.assertEqual(block_response.status_code, status.HTTP_200_OK)
        self.assertEqual(block_response.data["status"], Friendship.Status.BLOCKED)

        self.client.force_authenticate(user=self.bob)
        blocked_request = self.client.post(
            reverse("friend-requests-create"),
            {"addressee_id": self.alice.id},
            format="json",
        )
        self.assertEqual(blocked_request.status_code, status.HTTP_403_FORBIDDEN)

    def test_game_invitation_flow_and_public_profile_hides_email(self):
        game = self.game_service.create_game(
            creator=self.alice,
            game_mode=Game.Mode.PRIVATE,
            initial_seconds=300,
            increment_seconds=0,
            is_rated=True,
        )
        self.assertTrue(game.is_rated)

        self.client.force_authenticate(user=self.alice)
        invite_response = self.client.post(
            reverse("game-invitations-create", kwargs={"game_id": game.id}),
            {"recipient_id": self.bob.id},
            format="json",
        )
        self.assertEqual(invite_response.status_code, status.HTTP_201_CREATED)
        invitation_id = invite_response.data["id"]

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.bob,
                notification_type=Notification.Type.GAME_INVITATION,
            ).exists()
        )

        self.client.force_authenticate(user=self.bob)
        with patch("apps.social.services.broadcast_game_state") as mock_broadcast:
            accept_response = self.client.patch(
                reverse("invitation-detail", kwargs={"invitation_id": invitation_id}),
                {"action": "accept"},
                format="json",
            )
        self.assertEqual(accept_response.status_code, status.HTTP_200_OK)
        self.assertEqual(accept_response.data["status"], GameInvitation.Status.ACCEPTED)
        mock_broadcast.assert_called_once()
        broadcast_game_id, broadcast_payload = mock_broadcast.call_args.args
        self.assertEqual(broadcast_game_id, str(game.id))
        self.assertEqual(broadcast_payload["status"], Game.Status.ACTIVE)

        game.refresh_from_db()
        self.assertEqual(game.status, Game.Status.ACTIVE)
        self.assertEqual(game.black_player_id, self.bob.id)

        profile_response = self.client.get(
            reverse("player-profile", kwargs={"player_id": self.alice.id})
        )
        self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_response.data["username"], "social_alice")
        self.assertNotIn("email", profile_response.data)
        self.assertIn("head_to_head", profile_response.data)
        self.assertIn("recent_games", profile_response.data)
        self.assertIn("rating_history", profile_response.data)
        self.assertIn("friends_count", profile_response.data)
        self.assertIn("puzzle_streak", profile_response.data)
