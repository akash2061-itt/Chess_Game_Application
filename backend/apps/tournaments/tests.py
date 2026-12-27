from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Tournament, TournamentPairing
from .pairings import (
    StandingCandidate,
    generate_arena_pairings,
    generate_knockout_pairings,
    generate_round_robin_schedule,
    generate_swiss_pairings,
)

User = get_user_model()
VALID_PASSWORD = "StrongPassword123!"


class TournamentPairingGeneratorTests(TestCase):
    def test_round_robin_pairs_every_player_once(self):
        schedule = generate_round_robin_schedule([1, 2, 3, 4])
        self.assertEqual(len(schedule), 3)
        seen_pairs = set()
        for round_pairings in schedule:
            self.assertEqual(len(round_pairings), 2)
            for pairing in round_pairings:
                pair = tuple(sorted((pairing.white_player_id, pairing.black_player_id)))
                self.assertNotIn(pair, seen_pairs)
                seen_pairs.add(pair)
        self.assertEqual(len(seen_pairs), 6)

    def test_knockout_seeds_top_vs_bottom_and_handles_odd_bye(self):
        candidates = [
            StandingCandidate(player_id=1, score=Decimal("0.0"), seed_rating=1500),
            StandingCandidate(player_id=2, score=Decimal("0.0"), seed_rating=1300),
            StandingCandidate(player_id=3, score=Decimal("0.0"), seed_rating=1100),
        ]
        pairings = generate_knockout_pairings(candidates, round_number=1)
        self.assertEqual(len(pairings), 2)
        self.assertTrue(any(item.is_bye and item.white_player_id == 2 for item in pairings))

    def test_swiss_and_arena_avoid_previous_rematches(self):
        candidates = [
            StandingCandidate(player_id=1, score=Decimal("1.0"), seed_rating=1400),
            StandingCandidate(player_id=2, score=Decimal("1.0"), seed_rating=1350),
            StandingCandidate(player_id=3, score=Decimal("0.0"), seed_rating=1300),
            StandingCandidate(player_id=4, score=Decimal("0.0"), seed_rating=1250),
        ]
        previous_pairs = {(1, 2), (3, 4)}
        swiss = generate_swiss_pairings(candidates, previous_pairs, round_number=2)
        arena = generate_arena_pairings(candidates, previous_pairs, round_number=2)
        for batch in (swiss, arena):
            self.assertEqual(len(batch), 2)
            for pairing in batch:
                self.assertNotIn(
                    tuple(sorted((pairing.white_player_id, pairing.black_player_id))),
                    previous_pairs,
                )


class SwissTournamentEndToEndTests(APITestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="tourn_admin",
            email="tourn_admin@example.com",
            password=VALID_PASSWORD,
            role=User.Role.ADMIN,
        )
        self.players = [
            User.objects.create_user(
                username=f"swiss_p{index}",
                email=f"swiss_p{index}@example.com",
                password=VALID_PASSWORD,
                rating=1500 - index * 50,
            )
            for index in range(1, 5)
        ]

    def test_four_player_swiss_tournament_goal_g6(self):
        self.client.force_authenticate(user=self.players[0])
        create_response = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Spring Swiss Open",
                "format": "SWISS",
                "rules": "Touch-move applies. Respect your opponents.",
                "trophy_name": "Spring Crown",
                "trophy_icon": "👑",
                "total_rounds": 3,
                "max_players": 4,
                "starts_at": (timezone.now() + timedelta(minutes=10)).isoformat(),
                "time_control": {"initial_seconds": 300, "increment_seconds": 0},
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        tournament_id = create_response.data["id"]
        self.assertEqual(create_response.data["trophy_name"], "Spring Crown")
        self.assertEqual(create_response.data["trophy_icon"], "👑")
        self.assertIn("Respect your opponents", create_response.data["rules"])

        for player in self.players:
            self.client.force_authenticate(user=player)
            register_response = self.client.post(
                reverse("tournament-register", kwargs={"tournament_id": tournament_id})
            )
            self.assertEqual(register_response.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.players[0])
        duplicate_register = self.client.post(
            reverse("tournament-register", kwargs={"tournament_id": tournament_id})
        )
        self.assertEqual(duplicate_register.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.players[1])
        forbidden_start = self.client.post(
            reverse("tournament-start", kwargs={"tournament_id": tournament_id})
        )
        self.assertEqual(forbidden_start.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.players[0])
        start_response = self.client.post(
            reverse("tournament-start", kwargs={"tournament_id": tournament_id})
        )
        self.assertEqual(start_response.status_code, status.HTTP_200_OK)
        self.assertEqual(start_response.data["status"], Tournament.Status.ACTIVE)
        self.assertEqual(start_response.data["current_round"], 1)

        for round_number in range(1, 4):
            round_response = self.client.get(
                reverse("tournament-current-round", kwargs={"tournament_id": tournament_id})
            )
            self.assertEqual(round_response.status_code, status.HTTP_200_OK)
            self.assertEqual(round_response.data["current_round"], round_number)
            pairings = round_response.data["pairings"]
            self.assertEqual(len(pairings), 2)

            for index, pairing in enumerate(pairings):
                result_value = (
                    TournamentPairing.Result.WHITE_WIN
                    if index == 0
                    else TournamentPairing.Result.DRAW
                )
                result_response = self.client.post(
                    reverse(
                        "tournament-pairing-result",
                        kwargs={"tournament_id": tournament_id, "pairing_id": pairing["id"]},
                    ),
                    {"result": result_value},
                    format="json",
                )
                self.assertEqual(result_response.status_code, status.HTTP_200_OK)

        standings_response = self.client.get(
            reverse("tournament-standings", kwargs={"tournament_id": tournament_id})
        )
        self.assertEqual(standings_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(standings_response.data), 4)
        total_score = sum(entry["score"] for entry in standings_response.data)
        self.assertEqual(total_score, 6.0)

        detail_response = self.client.get(
            reverse("tournament-detail", kwargs={"tournament_id": tournament_id})
        )
        self.assertEqual(detail_response.data["status"], Tournament.Status.COMPLETED)
        self.assertIsNotNone(detail_response.data["winner"])
        self.assertEqual(len(detail_response.data["all_pairings"]), 6)
        self.assertEqual(len(detail_response.data["rounds"]), 3)
        first_pairing = detail_response.data["all_pairings"][0]
        self.assertEqual(first_pairing["winner_player_id"], first_pairing["white_player"]["id"])
        self.assertEqual(first_pairing["loser_player_id"], first_pairing["black_player"]["id"])
        winner_id = detail_response.data["winner"]["id"]

        profile_response = self.client.get(
            reverse("player-profile", kwargs={"player_id": winner_id})
        )
        self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(profile_response.data["trophies"]), 1)
        self.assertEqual(profile_response.data["trophies"][0]["trophy_name"], "Spring Crown")
        self.assertEqual(profile_response.data["trophies"][0]["trophy_icon"], "👑")

    def test_single_player_and_zero_player_tournaments_cancel_without_trophy(self):
        self.client.force_authenticate(user=self.players[0])
        past_create = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Past Event",
                "format": "ARENA",
                "starts_at": (timezone.now() - timedelta(minutes=10)).isoformat(),
                "time_control": {"initial_seconds": 180, "increment_seconds": 0},
            },
            format="json",
        )
        self.assertEqual(past_create.status_code, status.HTTP_400_BAD_REQUEST)

        solo_create = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Solo Cup",
                "format": "ARENA",
                "trophy_name": "Solo Trophy",
                "duration_minutes": 15,
                "starts_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                "time_control": {"initial_seconds": 180, "increment_seconds": 0},
            },
            format="json",
        )
        self.assertEqual(solo_create.status_code, status.HTTP_201_CREATED)
        solo_id = solo_create.data["id"]

        reg_response = self.client.post(
            reverse("tournament-register", kwargs={"tournament_id": solo_id})
        )
        self.assertEqual(reg_response.status_code, status.HTTP_200_OK)

        blocked_start = self.client.post(
            reverse("tournament-start", kwargs={"tournament_id": solo_id})
        )
        self.assertEqual(blocked_start.status_code, status.HTTP_400_BAD_REQUEST)

        Tournament.objects.filter(pk=solo_id).update(
            starts_at=timezone.now() - timedelta(minutes=30),
            duration_minutes=10,
        )
        expired_detail = self.client.get(
            reverse("tournament-detail", kwargs={"tournament_id": solo_id})
        )
        self.assertEqual(expired_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(expired_detail.data["status"], Tournament.Status.CANCELLED)
        self.assertIsNone(expired_detail.data["winner"])

        late_join = self.client.post(
            reverse("tournament-register", kwargs={"tournament_id": solo_id})
        )
        self.assertEqual(late_join.status_code, status.HTTP_400_BAD_REQUEST)

        started_window_create = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Already Started Window",
                "format": "KNOCKOUT",
                "duration_minutes": 60,
                "starts_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                "time_control": {"initial_seconds": 180, "increment_seconds": 2},
            },
            format="json",
        )
        started_window_id = started_window_create.data["id"]
        Tournament.objects.filter(pk=started_window_id).update(
            starts_at=timezone.now() - timedelta(minutes=2),
            duration_minutes=60,
        )
        self.client.force_authenticate(user=self.players[1])
        join_after_start_time = self.client.post(
            reverse("tournament-register", kwargs={"tournament_id": started_window_id})
        )
        self.assertEqual(join_after_start_time.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=self.players[0])

        closed_chat = self.client.post(
            reverse("tournament-messages", kwargs={"tournament_id": solo_id}),
            {"content": "Hello?"},
            format="json",
        )
        self.assertEqual(closed_chat.status_code, status.HTTP_400_BAD_REQUEST)

        profile = self.client.get(
            reverse("player-profile", kwargs={"player_id": self.players[0].id})
        )
        self.assertEqual(len(profile.data["trophies"]), 0)

        empty_create = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Empty Open",
                "format": "SWISS",
                "duration_minutes": 10,
                "starts_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                "time_control": {"initial_seconds": 300, "increment_seconds": 0},
            },
            format="json",
        )
        empty_id = empty_create.data["id"]
        Tournament.objects.filter(pk=empty_id).update(
            starts_at=timezone.now() - timedelta(minutes=25),
            duration_minutes=10,
        )
        empty_detail = self.client.get(
            reverse("tournament-detail", kwargs={"tournament_id": empty_id})
        )
        self.assertEqual(empty_detail.data["status"], Tournament.Status.CANCELLED)
        self.assertIsNone(empty_detail.data["winner"])

    def test_full_capacity_rated_result_and_active_expiry(self):
        from apps.games.models import Game

        self.client.force_authenticate(user=self.players[0])
        create_res = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Blitz Duel",
                "format": "SWISS",
                "is_rated": True,
                "max_players": 2,
                "total_rounds": 5,
                "duration_minutes": 20,
                "starts_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                "time_control": {"initial_seconds": 180, "increment_seconds": 0},
            },
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        tourn_id = create_res.data["id"]

        for player in self.players[:2]:
            self.client.force_authenticate(user=player)
            res = self.client.post(
                reverse("tournament-register", kwargs={"tournament_id": tourn_id})
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.players[2])
        full_res = self.client.post(
            reverse("tournament-register", kwargs={"tournament_id": tourn_id})
        )
        self.assertEqual(full_res.status_code, status.HTTP_400_BAD_REQUEST)

        self.client.force_authenticate(user=self.players[0])
        start_res = self.client.post(
            reverse("tournament-start", kwargs={"tournament_id": tourn_id})
        )
        self.assertEqual(start_res.status_code, status.HTTP_200_OK)
        self.assertEqual(start_res.data["total_rounds"], 1)

        pairing = start_res.data["current_pairings"][0]
        old_white = User.objects.get(pk=pairing["white_player"]["id"]).rating_blitz
        old_black = User.objects.get(pk=pairing["black_player"]["id"]).rating_blitz

        result_res = self.client.post(
            reverse(
                "tournament-pairing-result",
                kwargs={"tournament_id": tourn_id, "pairing_id": pairing["id"]},
            ),
            {"result": TournamentPairing.Result.WHITE_WIN},
            format="json",
        )
        self.assertEqual(result_res.status_code, status.HTTP_200_OK)
        self.assertEqual(result_res.data["status"], Tournament.Status.COMPLETED)

        new_white = User.objects.get(pk=pairing["white_player"]["id"]).rating_blitz
        new_black = User.objects.get(pk=pairing["black_player"]["id"]).rating_blitz
        self.assertGreater(new_white, old_white)
        self.assertLess(new_black, old_black)

        stale_create = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Expired Unplayed",
                "format": "ARENA",
                "duration_minutes": 10,
                "starts_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                "time_control": {"initial_seconds": 180, "increment_seconds": 0},
            },
            format="json",
        )
        stale_id = stale_create.data["id"]
        for player in self.players[:2]:
            self.client.force_authenticate(user=player)
            self.client.post(reverse("tournament-register", kwargs={"tournament_id": stale_id}))
        self.client.force_authenticate(user=self.players[0])
        started_stale = self.client.post(
            reverse("tournament-start", kwargs={"tournament_id": stale_id})
        )
        linked_game_id = started_stale.data["current_pairings"][0]["game_id"]
        Tournament.objects.filter(pk=stale_id).update(
            starts_at=timezone.now() - timedelta(minutes=25),
            duration_minutes=10,
        )
        expired_active = self.client.get(
            reverse("tournament-detail", kwargs={"tournament_id": stale_id})
        )
        self.assertEqual(expired_active.data["status"], Tournament.Status.CANCELLED)
        self.assertIsNone(expired_active.data["winner"])
        self.assertEqual(Game.objects.get(pk=linked_game_id).status, Game.Status.CANCELLED)

    def test_tournament_game_clock_waits_for_first_move(self):
        from apps.games.models import Game
        from apps.games.services import GameService

        self.client.force_authenticate(user=self.players[0])
        create_res = self.client.post(
            reverse("tournaments-list-create"),
            {
                "name": "Clock Wait Cup",
                "format": "KNOCKOUT",
                "max_players": 2,
                "duration_minutes": 60,
                "starts_at": (timezone.now() + timedelta(minutes=5)).isoformat(),
                "time_control": {"initial_seconds": 180, "increment_seconds": 2},
            },
            format="json",
        )
        tourn_id = create_res.data["id"]
        for player in self.players[:2]:
            self.client.force_authenticate(user=player)
            self.client.post(reverse("tournament-register", kwargs={"tournament_id": tourn_id}))
        self.client.force_authenticate(user=self.players[0])
        start_res = self.client.post(
            reverse("tournament-start", kwargs={"tournament_id": tourn_id})
        )
        game_id = start_res.data["current_pairings"][0]["game_id"]
        game = Game.objects.get(pk=game_id)
        self.assertIsNone(game.turn_started_at)

        game_service = GameService()
        later_time = timezone.now() + timedelta(minutes=5)
        checked_game, did_timeout = game_service.check_game_timeouts(
            game.id,
            current_time=later_time,
        )
        self.assertFalse(did_timeout)
        self.assertEqual(checked_game.status, Game.Status.ACTIVE)
        self.assertEqual(checked_game.white_time_remaining_ms, 180000)

        white_user = User.objects.get(pk=checked_game.white_player_id)
        moved_game = game_service.make_move(
            game_id=checked_game.id,
            user=white_user,
            uci_move="e2e4",
            current_time=later_time,
        )
        self.assertIsNotNone(moved_game.turn_started_at)
        self.assertEqual(moved_game.white_time_remaining_ms, 182000)
