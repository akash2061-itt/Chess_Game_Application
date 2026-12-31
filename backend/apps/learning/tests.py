from unittest.mock import patch

import chess
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Puzzle, PuzzleAttempt
from .openings import OPENING_ENTRIES, identify_opening

User = get_user_model()
VALID_PASSWORD = "StrongPassword123!"


class OpeningBookValidationTests(TestCase):
    def setUp(self):
        http_patcher = patch(
            "apps.learning.external_openings.UrllibTextHttpClient.get_text",
            return_value=None,
        )
        http_patcher.start()
        self.addCleanup(http_patcher.stop)

    def test_all_opening_book_lines_are_legal_and_api_returns_book_moves(self):
        for entry in OPENING_ENTRIES:
            board = chess.Board()
            for uci_move in entry["moves"]:
                parsed_move = chess.Move.from_uci(uci_move)
                self.assertIn(parsed_move, board.legal_moves, msg=entry["name"])
                board.push(parsed_move)

        identified = identify_opening(["e2e4", "e7e5", "g1f3", "b8c6"])
        self.assertEqual(identified["eco"], "C44")
        next_sans = [move["san"] for move in identified["book_moves"]]
        self.assertIn("Bc4", next_sans)
        self.assertIn("Bb5", next_sans)

        library_response = self.client.get(reverse("learning-openings"))
        self.assertEqual(library_response.status_code, status.HTTP_200_OK)
        self.assertEqual(library_response.data["source"], "FALLBACK")
        self.assertTrue(len(library_response.data["openings"]) >= 10)
        italian_summary = next(
            item for item in library_response.data["openings"] if item["eco"] == "C50"
        )
        detail_response = self.client.get(
            reverse("learning-opening-detail", kwargs={"opening_id": italian_summary["id"]})
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["name"], "Italian Game")
        self.assertEqual(len(detail_response.data["move_steps"]), 5)
        self.assertIn("coach_note", detail_response.data["move_steps"][0])
        self.assertIn("coach_intro", detail_response.data)

        position_response = self.client.get(f"{reverse('learning-openings')}?moves=e2e4,c7c5")
        self.assertEqual(position_response.status_code, status.HTTP_200_OK)
        self.assertEqual(position_response.data["name"], "Sicilian Defense")

    def test_lichess_tsv_boundary_imports_and_serves_paginated_detail(self):
        from .external_openings import ExternalOpeningsImporter, ITextHttpClient, LichessEcoTsvProvider
        from .models import Opening

        sample_tsv = (
            "eco\tname\tpgn\n"
            "C50\tItalian Game\t1. e4 e5 2. Nf3 Nc6 3. Bc4\n"
            "C53\tItalian Game: Giuoco Piano\t1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5\n"
            "B90\tSicilian Defense: Najdorf\t1. e4 c5 2. Nf3 d6 3. d4 cxd4 4. Nxd4 Nf6 5. Nc3 a6\n"
            "BAD\tBroken Line\t1. e4 e9\n"
        )

        class FakeTextHttpClient(ITextHttpClient):
            def get_text(self, url: str) -> str | None:
                return sample_tsv if url.endswith("/c.tsv") else None

        provider = LichessEcoTsvProvider(http_client=FakeTextHttpClient())
        importer = ExternalOpeningsImporter(provider=provider)
        result = importer.sync_openings()
        self.assertEqual(result["imported"], 3)
        self.assertEqual(Opening.objects.count(), 3)

        list_response = self.client.get(f"{reverse('learning-openings')}?query=Italian&limit=2")
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["source"], "LICHESS_ECO")
        self.assertEqual(list_response.data["total_count"], 2)
        italian = Opening.objects.get(eco="C50")
        detail_response = self.client.get(
            reverse("learning-opening-detail", kwargs={"opening_id": italian.id})
        )
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(detail_response.data["child_moves"]), 1)
        self.assertEqual(detail_response.data["child_moves"][0]["san"], "Bc5")


class DailyPuzzleAPITests(APITestCase):
    def setUp(self):
        http_patcher = patch(
            "apps.learning.external_puzzles.UrllibJsonHttpClient.get_json",
            return_value=None,
        )
        http_patcher.start()
        self.addCleanup(http_patcher.stop)
        self.player = User.objects.create_user(
            username="puzzle_solver",
            email="puzzle@example.com",
            password=VALID_PASSWORD,
        )

    def test_daily_puzzle_hides_solution_and_validates_registered_and_guest_attempts(self):
        daily_response = self.client.get(reverse("puzzles-daily"))
        self.assertEqual(daily_response.status_code, status.HTTP_200_OK)
        self.assertNotIn("solution", daily_response.data)
        self.assertNotIn("solution_uci", daily_response.data)
        puzzle_id = daily_response.data["id"]
        puzzle = Puzzle.objects.get(pk=puzzle_id)
        correct_move = puzzle.solution_uci[0]
        wrong_move = next(
            move for move in daily_response.data["legal_moves"] if move != correct_move
        )

        guest_attempt = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": puzzle_id}),
            {"uci": correct_move},
            format="json",
        )
        self.assertEqual(guest_attempt.status_code, status.HTTP_200_OK)
        self.assertTrue(guest_attempt.data["correct"])
        self.assertFalse(guest_attempt.data["saved"])
        self.assertEqual(PuzzleAttempt.objects.count(), 0)

        self.client.force_authenticate(user=self.player)
        wrong_attempt = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": puzzle_id}),
            {"uci": wrong_move},
            format="json",
        )
        self.assertEqual(wrong_attempt.status_code, status.HTTP_200_OK)
        self.assertFalse(wrong_attempt.data["correct"])
        self.assertNotIn("solution", wrong_attempt.data)
        self.assertTrue(wrong_attempt.data["saved"])

        correct_attempt = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": puzzle_id}),
            {"uci": correct_move},
            format="json",
        )
        self.assertEqual(correct_attempt.status_code, status.HTTP_200_OK)
        self.assertTrue(correct_attempt.data["correct"])
        self.assertEqual(correct_attempt.data["solution"], [correct_move])

        history_response = self.client.get(reverse("puzzles-history"))
        self.assertEqual(history_response.status_code, status.HTTP_200_OK)
        self.assertEqual(history_response.data["solved_count"], 1)
        self.assertEqual(history_response.data["current_streak"], 1)
        self.assertEqual(history_response.data["best_streak"], 1)
        self.assertEqual(history_response.data["daily_solved_today"], 1)
        self.assertEqual(history_response.data["total_points"], 40)
        self.assertIn("coach_message", correct_attempt.data)
        self.assertIn("checkmate", correct_attempt.data["coach_message"].lower())
        self.assertEqual(len(history_response.data["attempts"]), 2)

    def test_puzzle_rush_runs_summary_and_leaderboard(self):
        self.client.force_authenticate(user=self.player)
        create_run = self.client.post(
            reverse("puzzles-rush-runs"),
            {"mode": "5MIN", "score": 14, "strikes": 3},
            format="json",
        )
        self.assertEqual(create_run.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_run.data["best_today"], 14)
        self.assertEqual(create_run.data["top_score"], 14)
        self.assertEqual(create_run.data["leaderboard"][0]["username"], "puzzle_solver")
        self.assertEqual(create_run.data["leaderboard"][0]["score"], 14)

        summary_res = self.client.get(f"{reverse('puzzles-rush')}?mode=5MIN")
        self.assertEqual(summary_res.status_code, status.HTTP_200_OK)
        self.assertEqual(summary_res.data["top_score"], 14)

    def test_dynamic_puzzle_generator_creates_unique_valid_mate_puzzles(self):
        from .generators import DynamicPuzzleFactory, find_unique_mate_in_one

        factory = DynamicPuzzleFactory()
        created = factory.generate_and_persist(count=15, include_games=False, seed=42)
        self.assertEqual(len(created), 15)
        self.assertEqual(len({item.fen for item in created}), 15)
        for puzzle in created:
            board = chess.Board(puzzle.fen)
            self.assertTrue(board.is_valid(), msg=puzzle.title)
            unique_mate = find_unique_mate_in_one(board)
            self.assertIsNotNone(unique_mate, msg=puzzle.title)
            self.assertEqual(unique_mate.uci(), puzzle.solution_uci[0], msg=puzzle.title)

        api_res = self.client.post(
            reverse("puzzles-generate"),
            {"count": 5, "include_games": False},
            format="json",
        )
        self.assertEqual(api_res.status_code, status.HTTP_201_CREATED)
        # When external APIs are unreachable and puzzles already exist,
        # the API must not fill the bank with hardcoded mate-in-1 templates.
        self.assertEqual(len(api_res.data), 0)

    def test_wrong_move_returns_opponent_best_reply_and_explanation(self):
        lolli_puzzle = Puzzle.objects.create(
            title="Test Black Lolli",
            fen="6k1/5ppp/8/8/8/5b1q/5P1P/5RK1 b - - 0 1",
            solution_uci=["h3g2"],
            difficulty="INTERMEDIATE",
            theme="Lolli Mate",
            hint="Your bishop supports the queen on g2.",
        )
        response = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": lolli_puzzle.id}),
            {"uci": "h3h2"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["correct"])
        self.assertEqual(response.data["opponent_best_move_uci"], "g1h2")
        self.assertEqual(response.data["opponent_best_move_san"], "Kxh2")
        self.assertIn("Kxh2", response.data["coach_message"])
        self.assertIn("queen", response.data["coach_message"].lower())

    def test_wrong_move_uses_engine_refutation_with_multiple_legal_replies(self):
        from apps.ai.engine_client import MockChessEngineClient
        from .strategies import PuzzleMoveValidator

        validator = PuzzleMoveValidator(engine_client=MockChessEngineClient())
        result = validator.evaluate(
            fen="4r1k1/5ppp/8/8/8/8/4QPPP/6K1 w - - 0 1",
            submitted_moves=["e2e7"],
            expected_solution=["e2e8"],
            theme="Back Rank Mate",
            hint="Use the back rank.",
        )
        self.assertFalse(result.is_correct)
        self.assertEqual(result.opponent_best_move_uci, "e8e7")
        self.assertEqual(result.opponent_best_move_san, "Rxe7")
        self.assertIn("queen", result.coach_message.lower())

    def test_alternate_checkmate_in_one_is_accepted_as_correct(self):
        edge_puzzle = Puzzle.objects.create(
            title="Test Edge Queen Alt Mate",
            fen="8/8/8/8/8/6k1/3q4/7K b - - 0 1",
            solution_uci=["d2g2"],
            difficulty="BEGINNER",
            theme="Mate in 1",
            hint="Slide the queen beside White's king.",
        )
        response = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": edge_puzzle.id}),
            {"uci": "d2e1"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["correct"])
        self.assertIn("Qe1#", response.data["coach_message"])
        self.assertIn("checkmate", response.data["coach_message"].lower())

    def test_external_puzzle_parsers_and_multimove_continuation(self):
        from .external_puzzles import ChessComRandomPuzzleProvider, LichessDailyPuzzleProvider

        lichess_payload = {
            "puzzle": {
                "id": "demo1",
                "rating": 1450,
                "initialPly": 2,
                "solution": ["h5f7"],
                "themes": ["mateIn1"],
            },
            "game": {
                "pgn": "1. e4 e5 2. Qh5 Nc6 3. Bc4 Nf6",
            },
        }
        lichess_payload["puzzle"]["initialPly"] = 6
        lichess_spec = LichessDailyPuzzleProvider().parse_payload(lichess_payload)
        self.assertIsNotNone(lichess_spec)
        self.assertEqual(lichess_spec.difficulty, "INTERMEDIATE")
        self.assertEqual(lichess_spec.solution_uci, ("h5f7",))

        chesscom_payload = {
            "title": "Demo Fork",
            "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
            "pgn": '[FEN "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4"]\n\n1. Qxf7# *',
        }
        chesscom_spec = ChessComRandomPuzzleProvider().parse_payload(chesscom_payload)
        self.assertIsNotNone(chesscom_spec)
        self.assertEqual(chesscom_spec.solution_uci, ("h5f7",))
        self.assertEqual(chesscom_spec.theme, "Mate in 1")

        multi_puzzle = Puzzle.objects.create(
            title="Test Two Move Tactic",
            fen="6k1/5ppp/8/8/8/8/4QPPP/4R1K1 w - - 0 1",
            solution_uci=["e2e8", "e1e8"],
            difficulty="INTERMEDIATE",
            theme="Back Rank Mate",
            hint="Force mate.",
        )
        multi_puzzle.fen = "3r2k1/5ppp/8/8/8/8/4QPPP/4R1K1 w - - 0 1"
        multi_puzzle.solution_uci = ["e2e8", "d8e8", "e1e8"]
        multi_puzzle.save()

        step1 = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": multi_puzzle.id}),
            {"moves": ["e2e8"]},
            format="json",
        )
        self.assertEqual(step1.status_code, status.HTTP_200_OK)
        self.assertEqual(step1.data["status"], "CONTINUE")
        self.assertFalse(step1.data["correct"])
        self.assertEqual(step1.data["opponent_best_move_uci"], "d8e8")
        self.assertTrue(len(step1.data["next_legal_moves"]) > 0)

        step2 = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": multi_puzzle.id}),
            {"moves": ["e2e8", "d8e8", "e1e8"]},
            format="json",
        )
        self.assertEqual(step2.status_code, status.HTTP_200_OK)
        self.assertEqual(step2.data["status"], "SOLVED")
        self.assertTrue(step2.data["correct"])

    def test_external_puzzle_http_boundary_and_malformed_payload_containment(self):
        from .external_puzzles import (
            ChessComRandomPuzzleProvider,
            ExternalPuzzleImporter,
            IJsonHttpClient,
            LichessDailyPuzzleProvider,
        )

        class FakeJsonHttpClient(IJsonHttpClient):
            def __init__(self, responses):
                self.responses = list(responses)
                self.calls = 0

            def get_json(self, url: str) -> dict | None:
                if self.calls >= len(self.responses):
                    return None
                value = self.responses[self.calls]
                self.calls += 1
                return value

        offline_client = FakeJsonHttpClient([None, {"broken": True}])
        self.assertIsNone(LichessDailyPuzzleProvider(http_client=offline_client).fetch_puzzle())
        self.assertIsNone(ChessComRandomPuzzleProvider(http_client=offline_client).fetch_puzzle())

        valid_storm = {
            "puzzles": [
                {
                    "id": "storm1",
                    "fen": "r1b2rk1/ppp1nppp/2nq4/1B1p4/8/1P2PN2/P1PP1PPP/RN1QK2R w KQ - 0 8",
                    "line": "d2d4 d6b4 b1d2 b4b5",
                    "rating": 1014,
                }
            ]
        }
        fake_client = FakeJsonHttpClient([valid_storm])
        importer = ExternalPuzzleImporter(http_client=fake_client)
        imported = importer.import_unique_puzzles(count=1)
        self.assertEqual(len(imported), 1)
        self.assertEqual(imported[0].title, "Lichess #storm1")
        self.assertEqual(imported[0].solution_uci, ["d6b4", "b1d2", "b4b5"])
        self.assertEqual(imported[0].difficulty, "BEGINNER")

    def test_daily_puzzle_enforces_limit_of_three_per_day(self):
        self.client.force_authenticate(user=self.player)
        fens = [
            ("Daily Lim 1", "6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", ["e1e8"]),
            ("Daily Lim 2", "3k4/R7/1R6/8/8/8/8/6K1 w - - 0 1", ["b6b8"]),
            ("Daily Lim 3", "7k/5Q2/6K1/8/8/8/8/8 w - - 0 1", ["f7g7"]),
            ("Daily Lim 4", "8/8/8/8/8/1k6/2q5/K7 b - - 0 1", ["c2b2"]),
        ]
        created = [
            Puzzle.objects.create(
                title=title,
                fen=fen,
                solution_uci=sol,
                difficulty="BEGINNER",
                theme="Mate in 1",
                hint="Mate.",
            )
            for title, fen, sol in fens
        ]

        for puzzle in created[:3]:
            res = self.client.post(
                reverse("puzzles-attempt", kwargs={"puzzle_id": puzzle.id}),
                {"uci": puzzle.solution_uci[0], "is_daily": True},
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_200_OK)
            self.assertTrue(res.data["correct"])

        blocked = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": created[3].id}),
            {"uci": created[3].solution_uci[0], "is_daily": True},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_200_OK)
        self.assertEqual(blocked.data["status"], "LIMIT_REACHED")
        self.assertFalse(blocked.data["correct"])
        self.assertTrue(blocked.data["daily_limit_reached"])

        unlimited = self.client.post(
            reverse("puzzles-attempt", kwargs={"puzzle_id": created[3].id}),
            {"uci": created[3].solution_uci[0], "is_daily": False},
            format="json",
        )
        self.assertEqual(unlimited.status_code, status.HTTP_200_OK)
        self.assertTrue(unlimited.data["correct"])

    def test_online_puzzle_battle_requires_auth_matches_players_and_enforces_three_strikes(self):
        guest_join = self.client.post(reverse("puzzles-battle-queue"))
        self.assertEqual(guest_join.status_code, status.HTTP_401_UNAUTHORIZED)

        opponent = User.objects.create_user(
            username="battle_rival",
            email="rival@example.com",
            password=VALID_PASSWORD,
        )
        outsider = User.objects.create_user(
            username="battle_outsider",
            email="outsider@example.com",
            password=VALID_PASSWORD,
        )
        puzzles = [
            Puzzle.objects.create(
                title=f"Battle Mate {idx}",
                fen=fen,
                solution_uci=sol,
                difficulty="BEGINNER",
                theme="Mate in 1",
                hint="Mate.",
            )
            for idx, (fen, sol) in enumerate(
                [
                    ("6k1/5ppp/8/8/8/8/5PPP/4R1K1 w - - 0 1", ["e1e8"]),
                    ("3k4/R7/1R6/8/8/8/8/6K1 w - - 0 1", ["b6b8"]),
                    ("7k/5Q2/6K1/8/8/8/8/8 w - - 0 1", ["f7g7"]),
                    ("8/8/8/8/8/1k6/2q5/K7 b - - 0 1", ["c2b2"]),
                ],
                start=1,
            )
        ]

        self.client.force_authenticate(user=self.player)
        p1_queue = self.client.post(reverse("puzzles-battle-queue"))
        self.assertEqual(p1_queue.status_code, status.HTTP_200_OK)
        self.assertEqual(p1_queue.data["status"], "WAITING")
        battle_id = p1_queue.data["id"]

        self.client.force_authenticate(user=opponent)
        p2_queue = self.client.post(reverse("puzzles-battle-queue"))
        self.assertEqual(p2_queue.status_code, status.HTTP_200_OK)
        self.assertEqual(p2_queue.data["id"], battle_id)
        self.assertEqual(p2_queue.data["status"], "ACTIVE")
        self.assertEqual(p2_queue.data["max_strikes"], 3)
        self.assertNotIn("solution_uci", p2_queue.data["current_puzzle"])

        self.client.force_authenticate(user=outsider)
        outsider_view = self.client.get(
            reverse("puzzles-battle-detail", kwargs={"battle_id": battle_id})
        )
        self.assertEqual(outsider_view.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=opponent)
        p2_puzzle = Puzzle.objects.get(pk=p2_queue.data["current_puzzle"]["id"])
        solve_res = self.client.post(
            reverse("puzzles-battle-move", kwargs={"battle_id": battle_id}),
            {"uci": p2_puzzle.solution_uci[0]},
            format="json",
        )
        self.assertEqual(solve_res.status_code, status.HTTP_200_OK)
        self.assertTrue(solve_res.data["attempt"]["correct"])
        self.assertEqual(solve_res.data["battle"]["you"]["score"], 1)

        self.client.force_authenticate(user=self.player)
        for _ in range(3):
            state_res = self.client.get(
                reverse("puzzles-battle-detail", kwargs={"battle_id": battle_id})
            )
            current_id = state_res.data["current_puzzle"]["id"]
            current_puzzle = Puzzle.objects.get(pk=current_id)
            wrong_move = next(
                move for move in state_res.data["current_puzzle"]["legal_moves"]
                if move != current_puzzle.solution_uci[0]
            )
            wrong_res = self.client.post(
                reverse("puzzles-battle-move", kwargs={"battle_id": battle_id}),
                {"uci": wrong_move},
                format="json",
            )
            self.assertEqual(wrong_res.status_code, status.HTTP_200_OK)
            self.assertFalse(wrong_res.data["attempt"]["correct"])

        self.assertEqual(wrong_res.data["battle"]["status"], "COMPLETED")
        self.assertEqual(wrong_res.data["battle"]["outcome"], "LOSS")
        self.assertEqual(wrong_res.data["battle"]["result_reason"], "STRIKES")
        self.assertEqual(wrong_res.data["battle"]["you"]["strikes"], 3)
        self.assertEqual(wrong_res.data["battle"]["opponent"]["score"], 1)
        self.assertTrue(len(puzzles) == 4)
