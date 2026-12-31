from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from config.constants import PASSWORD_RESET_REQUEST_MESSAGE

from .models import PROVISIONAL_ELO_RATING

User = get_user_model()

VALID_PASSWORD = "StrongPassword123!"


class AccountsAPITests(APITestCase):
    def setUp(self):
        self.register_url = reverse("auth-register")
        self.login_url = reverse("auth-login")
        self.profile_url = reverse("users-me")

    def test_register_creates_player_with_provisional_rating(self):
        register_response = self.client.post(
            self.register_url,
            {
                "username": "chess_player",
                "email": "player@example.com",
                "password": VALID_PASSWORD,
            },
            format="json",
        )
        self.assertEqual(register_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(register_response.data["message"], "User registered successfully")

        created_user = User.objects.get(email="player@example.com")
        self.assertEqual(created_user.rating, PROVISIONAL_ELO_RATING)
        self.assertEqual(created_user.role, User.Role.PLAYER)
        self.assertEqual(created_user.status, User.Status.ACTIVE)
        self.assertNotEqual(created_user.password, VALID_PASSWORD)

    def test_duplicate_email_or_username_is_rejected(self):
        User.objects.create_user(
            username="existing",
            email="existing@example.com",
            password=VALID_PASSWORD,
        )
        duplicate_email_response = self.client.post(
            self.register_url,
            {"username": "other", "email": "existing@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        self.assertEqual(duplicate_email_response.status_code, status.HTTP_400_BAD_REQUEST)

        duplicate_username_response = self.client.post(
            self.register_url,
            {"username": "existing", "email": "other@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        self.assertEqual(duplicate_username_response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_and_profile_update(self):
        User.objects.create_user(
            username="alice",
            email="alice@example.com",
            password=VALID_PASSWORD,
        )
        login_response = self.client.post(
            self.login_url,
            {"email": "alice@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertEqual(login_response.data["token_type"], "bearer")

        access_token = login_response.data["access_token"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

        profile_response = self.client.get(self.profile_url)
        self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_response.data["rating"], PROVISIONAL_ELO_RATING)

        update_response = self.client.patch(
            self.profile_url,
            {"bio": "Love Sicilian Defense", "country": "IN"},
            format="json",
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["bio"], "Love Sicilian Defense")
        self.assertEqual(update_response.data["country"], "IN")

    def test_suspended_user_cannot_login_or_use_existing_token(self):
        player = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password=VALID_PASSWORD,
        )
        login_response = self.client.post(
            self.login_url,
            {"email": "bob@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        access_token = login_response.data["access_token"]

        player.status = User.Status.SUSPENDED
        player.save(update_fields=["status"])

        blocked_login_response = self.client.post(
            self.login_url,
            {"email": "bob@example.com", "password": VALID_PASSWORD},
            format="json",
        )
        self.assertEqual(blocked_login_response.status_code, status.HTTP_403_FORBIDDEN)

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        blocked_profile_response = self.client.get(self.profile_url)
        self.assertEqual(blocked_profile_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_password_reset_email_flow_and_token_invalidation(self):
        player = User.objects.create_user(
            username="reset_player",
            email="reset@example.com",
            password=VALID_PASSWORD,
        )
        reset_request_url = reverse("auth-password-reset")
        reset_confirm_url = reverse("auth-password-reset-confirm")

        unknown_response = self.client.post(
            reset_request_url,
            {"email": "missing@example.com"},
            format="json",
        )
        self.assertEqual(unknown_response.status_code, status.HTTP_200_OK)
        self.assertEqual(unknown_response.data["message"], PASSWORD_RESET_REQUEST_MESSAGE)
        self.assertEqual(len(mail.outbox), 0)

        known_response = self.client.post(
            reset_request_url,
            {"email": player.email},
            format="json",
        )
        self.assertEqual(known_response.status_code, status.HTTP_200_OK)
        self.assertEqual(known_response.data["message"], PASSWORD_RESET_REQUEST_MESSAGE)
        self.assertEqual(len(mail.outbox), 1)

        email_body = mail.outbox[0].body
        reset_link = next(line.strip() for line in email_body.splitlines() if "mode=reset" in line)
        query_params = parse_qs(urlparse(reset_link).query)
        uid = query_params["uid"][0]
        token = query_params["token"][0]

        bad_confirm = self.client.post(
            reset_confirm_url,
            {"uid": uid, "token": "invalid-token", "new_password": "BrandNewPassword456!"},
            format="json",
        )
        self.assertEqual(bad_confirm.status_code, status.HTTP_400_BAD_REQUEST)

        new_password = "BrandNewPassword456!"
        confirm_response = self.client.post(
            reset_confirm_url,
            {"uid": uid, "token": token, "new_password": new_password},
            format="json",
        )
        self.assertEqual(confirm_response.status_code, status.HTTP_200_OK)

        reused_token_response = self.client.post(
            reset_confirm_url,
            {"uid": uid, "token": token, "new_password": "AnotherPassword789!"},
            format="json",
        )
        self.assertEqual(reused_token_response.status_code, status.HTTP_400_BAD_REQUEST)

        old_login = self.client.post(
            self.login_url,
            {"email": player.email, "password": VALID_PASSWORD},
            format="json",
        )
        self.assertEqual(old_login.status_code, status.HTTP_403_FORBIDDEN)

        new_login = self.client.post(
            self.login_url,
            {"email": player.email, "password": new_password},
            format="json",
        )
        self.assertEqual(new_login.status_code, status.HTTP_200_OK)

    def test_suspended_user_cannot_request_or_confirm_password_reset(self):
        suspended = User.objects.create_user(
            username="suspended_reset",
            email="suspended@example.com",
            password=VALID_PASSWORD,
        )
        from .services import AccountService

        reset_url = AccountService.build_password_reset_url(suspended)
        query_params = parse_qs(urlparse(reset_url).query)
        suspended.status = User.Status.SUSPENDED
        suspended.save(update_fields=["status"])

        request_res = self.client.post(
            reverse("auth-password-reset"),
            {"email": suspended.email},
            format="json",
        )
        self.assertEqual(request_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 0)

        confirm_res = self.client.post(
            reverse("auth-password-reset-confirm"),
            {
                "uid": query_params["uid"][0],
                "token": query_params["token"][0],
                "new_password": "BrandNewPassword456!",
            },
            format="json",
        )
        self.assertEqual(confirm_res.status_code, status.HTTP_400_BAD_REQUEST)
