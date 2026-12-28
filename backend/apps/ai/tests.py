from unittest.mock import patch

import chess
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.games.models import Game, Move
from config.constants import (
    AI_DIFFICULTY_ADVANCED,
    AI_DIFFICULTY_BEGINNER,
    AI_DIFFICULTY_INTERMEDIATE,
    AI_DIFFICULTY_MASTER,
    AI_GUEST_GAME_ID,
)

from .coach import ChessCoachService
from .engine_client import (
    EngineUnavailableError,
    MockChessEngineClient,
    StockfishEngineClient,
    build_chess_engine_client,
)
from .tactics import build_dynamic_move_comment, build_dynamic_strategy_tip
from .models import AIGame

User = get_user_model()
VALID_PASSWORD = "StrongPassword123!"


class ChessEngineClientTests(TestCase):
    def test_mock_engine_returns_legal_moves_for_all_difficulties(self):
        client = MockChessEngineClient()
        self.assertTrue(client.is_available())
        board = chess.Board()
        for difficulty in (
            AI_DIFFICULTY_BEGINNER,
            AI_DIFFICULTY_INTERMEDIATE,
            AI_DIFFICULTY_ADVANCED,
            AI_DIFFICULTY_MASTER,
        ):
            chosen_uci = client.choose_best_move(board.fen(), difficulty)
            self.assertIn(chess.Move.from_uci(chosen_uci), board.legal_moves)

    def test_stockfish_client_reports_unavailable_when_missing(self):
        client = StockfishEngineClient(executable_path="/nonexistent/stockfish")
        self.assertFalse(client.is_available())
        with self.assertRaises(EngineUnavailableError):
            client.choose_best_move(chess.STARTING_FEN, AI_DIFFICULTY_BEGINNER)

    @override_settings(STOCKFISH_PATH="")
    def test_stockfish_path_lookup_and_mock_fallback(self):
        with patch("apps.ai.engine_client.shutil.which", return_value="/usr/games/stockfish"):
            detected_client = StockfishEngineClient()
            self.assertEqual(detected_client.executable_path, "/usr/games/stockfish")

        with patch("apps.ai.engine_client.shutil.which", return_value=None):
            fallback_client = build_chess_engine_client()
            self.assertIsInstance(fallback_client, MockChessEngineClient)


class AIGameAPITests(APITestCase):
    def setUp(self):
        self.player = User.objects.create_user(
            username="ai_player",
            email="ai_player@example.com",
            password=VALID_PASSWORD,
            rating=1200,
        )
        self.other_player = User.objects.create_user(
            username="ai_outsider",
            email="ai_outsider@example.com",
            password=VALID_PASSWORD,
        )

    def test_registered_player_creates_plays_and_resigns_unrated_ai_game(self):
        self.client.force_authenticate(user=self.player)
        create_response = self.client.post(
            reverse("ai-games-create"),
            {
                "difficulty": AI_DIFFICULTY_MASTER,
                "player_color": "WHITE",
                "time_control": {"initial_seconds": 600, "increment_seconds": 0},
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_response.data["saved"])
        self.assertFalse(create_response.data["is_rated"])
        game_id = create_response.data["game_id"]

        move_response = self.client.post(
            reverse("ai-games-move", kwargs={"game_id": game_id}),
            {"uci": "e2e4"},
            format="json",
        )
        self.assertEqual(move_response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(move_response.data["last_ai_move_uci"])
        self.assertEqual(move_response.data["move_count"], 2)
        self.assertEqual(Move.objects.filter(game_id=game_id).count(), 2)

        self.client.force_authenticate(user=self.other_player)
        forbidden_response = self.client.get(reverse("ai-games-detail", kwargs={"game_id": game_id}))
        self.assertEqual(forbidden_response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.player)
        resign_response = self.client.post(reverse("ai-games-resign", kwargs={"game_id": game_id}))
        self.assertEqual(resign_response.status_code, status.HTTP_200_OK)
        self.assertEqual(resign_response.data["status"], Game.Status.COMPLETED)
        self.assertEqual(resign_response.data["result"], Game.Result.BLACK_WIN)

        self.player.refresh_from_db()
        self.assertEqual(self.player.rating, 1200)

    def test_registered_player_as_black_receives_ai_opening_move(self):
        self.client.force_authenticate(user=self.player)
        create_response = self.client.post(
            reverse("ai-games-create"),
            {"difficulty": AI_DIFFICULTY_INTERMEDIATE, "player_color": "BLACK"},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["move_count"], 1)
        self.assertIsNotNone(create_response.data["last_ai_move_uci"])
        self.assertEqual(create_response.data["turn"], "BLACK")

    def test_guest_allowed_beginner_intermediate_without_saving_and_blocked_from_advanced(self):
        initial_game_count = Game.objects.count()
        initial_ai_count = AIGame.objects.count()

        forbidden_response = self.client.post(
            reverse("ai-games-create"),
            {"difficulty": AI_DIFFICULTY_ADVANCED, "player_color": "WHITE"},
            format="json",
        )
        self.assertEqual(forbidden_response.status_code, status.HTTP_403_FORBIDDEN)

        create_response = self.client.post(
            reverse("ai-games-create"),
            {"difficulty": AI_DIFFICULTY_BEGINNER, "player_color": "WHITE"},
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_200_OK)
        self.assertEqual(create_response.data["game_id"], AI_GUEST_GAME_ID)
        self.assertTrue(create_response.data["is_guest"])
        self.assertFalse(create_response.data["saved"])

        move_response = self.client.post(
            reverse("ai-games-guest-move"),
            {
                "fen": create_response.data["current_fen"],
                "uci": "e2e4",
                "difficulty": AI_DIFFICULTY_INTERMEDIATE,
                "player_color": "WHITE",
                "move_history_uci": [],
            },
            format="json",
        )
        self.assertEqual(move_response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(move_response.data["last_ai_move_uci"])
        self.assertEqual(Game.objects.count(), initial_game_count)
        self.assertEqual(AIGame.objects.count(), initial_ai_count)

    def test_analyze_position_returns_evaluation_and_best_moves(self):
        response = self.client.post(
            reverse("ai-analyze"),
            {"fen": chess.STARTING_FEN},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("evaluation", response.data)
        self.assertTrue(len(response.data["best_moves"]) >= 1)
        first_move = response.data["best_moves"][0]
        self.assertIn("uci", first_move)
        self.assertIn("san", first_move)
        self.assertIn("evaluation", first_move)

    def test_coach_mode_returns_move_evaluation_and_teaching_comments(self):
        self.client.force_authenticate(user=self.player)
        create_response = self.client.post(
            reverse("ai-games-create"),
            {
                "difficulty": AI_DIFFICULTY_INTERMEDIATE,
                "player_color": "WHITE",
                "coach_mode": True,
            },
            format="json",
        )
        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(create_response.data["coach_mode"])
        self.assertIsNotNone(create_response.data["coach_feedback"])
        self.assertIn("move_comment", create_response.data["coach_feedback"])
        self.assertIn("tip_comment", create_response.data["coach_feedback"])

        move_response = self.client.post(
            reverse("ai-games-move", kwargs={"game_id": create_response.data["game_id"]}),
            {"uci": "e2e4"},
            format="json",
        )
        self.assertEqual(move_response.status_code, status.HTTP_200_OK)
        feedback = move_response.data["coach_feedback"]
        self.assertIn(
            feedback["classification"],
            ("BOOK", "BEST", "GOOD", "INACCURACY", "MISTAKE", "BLUNDER"),
        )
        self.assertEqual(feedback["classification"], "BOOK")
        self.assertEqual(feedback["move_uci"], "e2e4")
        self.assertIn("ai_is_book", feedback)
        self.assertIn("opening", move_response.data)
        self.assertIn("best_move_san", feedback)
        self.assertIn("centipawns", feedback)
        self.assertTrue(len(feedback["move_comment"]) > 0)
        self.assertTrue(len(feedback["tip_comment"]) > 0)

    def test_coach_evaluate_turn_handles_ai_checkmate(self):
        coach = ChessCoachService(MockChessEngineClient())
        fen_before = "7k/8/2b5/8/8/8/4q3/6K1 w - - 0 1"
        fen_after_player = "7k/8/2b5/8/8/8/4q3/7K b - - 1 1"
        fen_after_ai = "7k/8/2b5/8/8/8/6q1/7K w - - 0 2"
        feedback = coach.evaluate_turn(
            fen_before_player=fen_before,
            player_uci="g1h1",
            player_san="Kh1",
            fen_after_player=fen_after_player,
            fen_after_ai=fen_after_ai,
            player_color="WHITE",
            move_history_before_player=[],
            ai_uci="e2g2",
        )
        self.assertEqual(feedback["evaluation"], "0-1")
        self.assertEqual(feedback["centipawns"], -10000)
        self.assertIn("checkmate", feedback["move_comment"].lower())

    def test_tactical_reasoner_explains_hanging_piece_and_forks(self):
        hanging_comment = build_dynamic_move_comment(
            move_classification="BLUNDER",
            position_fen_before_move="rnbqkbnr/pppppppp/8/Q7/8/8/PPPPPPPP/RNB1KBNR w KQkq - 0 1",
            played_move_uci="a5d8",
            played_move_notation="Qxd8+",
            position_fen_after_move="rnbQkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNB1KBNR b KQkq - 0 1",
            recommended_move_uci="e2e4",
            recommended_move_notation="e4",
            recommended_move_evaluation="+0.50",
            opponent_reply_uci="e8d8",
            opponent_reply_notation="Kxd8",
            opponent_reply_evaluation="-9.00",
        )
        self.assertIn("queen", hanging_comment.lower())
        self.assertIn("d8", hanging_comment.lower())

        fork_comment = build_dynamic_move_comment(
            move_classification="BEST",
            position_fen_before_move="r3k3/8/8/3N4/8/8/8/4K3 w q - 0 1",
            played_move_uci="d5c7",
            played_move_notation="Nc7+",
            position_fen_after_move="r3k3/2N5/8/8/8/8/8/4K3 b q - 1 1",
            recommended_move_uci="d5c7",
            recommended_move_notation="Nc7+",
            recommended_move_evaluation="+5.50",
        )
        self.assertIn("forks", fork_comment.lower())
        self.assertIn("king", fork_comment.lower())
        self.assertIn("rook", fork_comment.lower())

        hanging_tip = build_dynamic_strategy_tip(
            chess.Board("4k3/8/8/4r3/8/8/4Q3/4K3 w - - 0 1"),
            is_player_white=True,
        )
        self.assertIn("e2", hanging_tip.lower())

        attacked_pawn_tip = build_dynamic_strategy_tip(
            chess.Board("rnbqkb1r/ppp2ppp/3p1n2/4p3/2P2P2/2N5/PP1PP1PP/R1BQKBNR w KQkq - 0 4"),
            is_player_white=True,
        )
        self.assertIn("f4", attacked_pawn_tip.lower())

        knight_tip = build_dynamic_strategy_tip(
            chess.Board("rnbqkbnr/pppppppp/8/8/2P5/2N5/PP1PPPPP/R1BQKBNR w KQkq - 0 2"),
            is_player_white=True,
            suggested_next_move_uci="g1f3",
        )
        self.assertIn("g1", knight_tip.lower())

    def test_game_review_returns_accuracy_best_moves_and_comments(self):
        self.client.force_authenticate(user=self.player)
        create_response = self.client.post(
            reverse("ai-games-create"),
            {"difficulty": AI_DIFFICULTY_BEGINNER, "player_color": "WHITE"},
            format="json",
        )
        game_id = create_response.data["game_id"]
        self.client.post(
            reverse("ai-games-move", kwargs={"game_id": game_id}),
            {"uci": "e2e4"},
            format="json",
        )
        self.client.post(reverse("ai-games-resign", kwargs={"game_id": game_id}))

        review_response = self.client.post(reverse("games-review", kwargs={"game_id": game_id}))
        self.assertEqual(review_response.status_code, status.HTTP_200_OK)
        self.assertIn("summary", review_response.data)
        self.assertIn("accuracy", review_response.data["summary"]["white"])
        self.assertIn("accuracy", review_response.data["summary"]["black"])
        self.assertTrue(len(review_response.data["moves"]) >= 2)
        first_move = review_response.data["moves"][0]
        self.assertIn("classification", first_move)
        self.assertIn("best_move_san", first_move)
        self.assertIn("best_move_uci", first_move)
        self.assertIn("move_comment", first_move)
