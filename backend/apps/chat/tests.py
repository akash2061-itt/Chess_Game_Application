from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.test import TransactionTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from apps.games.models import Game
from apps.games.services import GameService
from config.asgi import application

User = get_user_model()
VALID_PASSWORD = "StrongPassword123!"


class GameChatAPITests(APITestCase):
    def setUp(self):
        self.white = User.objects.create_user(
            username="chat_white",
            email="chat_white@example.com",
            password=VALID_PASSWORD,
        )
        self.black = User.objects.create_user(
            username="chat_black",
            email="chat_black@example.com",
            password=VALID_PASSWORD,
        )
        self.outsider = User.objects.create_user(
            username="chat_outsider",
            email="chat_outsider@example.com",
            password=VALID_PASSWORD,
        )
        game_service = GameService()
        self.game = game_service.create_game(
            creator=self.white,
            game_mode=Game.Mode.PRIVATE,
            initial_seconds=300,
            increment_seconds=0,
        )
        game_service.join_game_by_code(joining_user=self.black, room_code=self.game.room_code)

    def test_chat_messages_and_reactions_enforce_participant_isolation(self):
        self.client.force_authenticate(user=self.white)
        send_response = self.client.post(
            reverse("game-messages", kwargs={"game_id": self.game.id}),
            {"content": "Good luck!", "message_type": "TEXT"},
            format="json",
        )
        self.assertEqual(send_response.status_code, status.HTTP_201_CREATED)

        reaction_response = self.client.post(
            reverse("game-messages", kwargs={"game_id": self.game.id}),
            {"content": "GG", "message_type": "REACTION"},
            format="json",
        )
        self.assertEqual(reaction_response.status_code, status.HTTP_201_CREATED)

        invalid_reaction = self.client.post(
            reverse("game-messages", kwargs={"game_id": self.game.id}),
            {"content": "NOT_ALLOWED", "message_type": "REACTION"},
            format="json",
        )
        self.assertEqual(invalid_reaction.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.black)
        list_response = self.client.get(reverse("game-messages", kwargs={"game_id": self.game.id}))
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 2)

        self.client.force_authenticate(user=self.outsider)
        outsider_read = self.client.get(reverse("game-messages", kwargs={"game_id": self.game.id}))
        self.assertEqual(outsider_read.status_code, status.HTTP_403_FORBIDDEN)
        outsider_write = self.client.post(
            reverse("game-messages", kwargs={"game_id": self.game.id}),
            {"content": "Intruder"},
            format="json",
        )
        self.assertEqual(outsider_write.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.white)
        self.client.post(reverse("games-resign", kwargs={"game_id": self.game.id}))
        post_game_message = self.client.post(
            reverse("game-messages", kwargs={"game_id": self.game.id}),
            {"content": "After game"},
            format="json",
        )
        self.assertEqual(post_game_message.status_code, status.HTTP_400_BAD_REQUEST)


class GameChatWebSocketTests(TransactionTestCase):
    async def test_websocket_chat_broadcasts_between_participants(self):
        from asgiref.sync import sync_to_async

        def setup_game():
            white = User.objects.create_user(
                username="ws_chat_w",
                email="ws_chat_w@example.com",
                password=VALID_PASSWORD,
            )
            black = User.objects.create_user(
                username="ws_chat_b",
                email="ws_chat_b@example.com",
                password=VALID_PASSWORD,
            )
            service = GameService()
            game = service.create_game(
                creator=white,
                game_mode=Game.Mode.PRIVATE,
                initial_seconds=300,
                increment_seconds=0,
            )
            service.join_game_by_code(joining_user=black, room_code=game.room_code)
            return game, str(AccessToken.for_user(white)), str(AccessToken.for_user(black))

        game, white_token, black_token = await sync_to_async(setup_game)()

        white_ws = WebsocketCommunicator(
            application,
            f"/ws/games/{game.id}/?token={white_token}",
        )
        black_ws = WebsocketCommunicator(
            application,
            f"/ws/games/{game.id}/?token={black_token}",
        )

        self.assertTrue((await white_ws.connect())[0])
        await white_ws.receive_json_from()
        await white_ws.receive_json_from()

        self.assertTrue((await black_ws.connect())[0])
        await black_ws.receive_json_from()
        await black_ws.receive_json_from()
        await white_ws.receive_json_from()

        await white_ws.send_json_to(
            {"event": "game.chat", "data": {"content": "Nice move!", "message_type": "TEXT"}}
        )
        white_msg = await white_ws.receive_json_from()
        black_msg = await black_ws.receive_json_from()

        self.assertEqual(white_msg["event"], "game.chat")
        self.assertEqual(black_msg["event"], "game.chat")
        self.assertEqual(black_msg["data"]["content"], "Nice move!")
        self.assertEqual(black_msg["data"]["sender_username"], "ws_chat_w")

        await white_ws.disconnect()
        await black_ws.disconnect()
