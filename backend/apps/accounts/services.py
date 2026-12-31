from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied, ValidationError
from rest_framework_simplejwt.tokens import RefreshToken

from config.constants import (
    BEARER_TOKEN_TYPE,
    EDITABLE_PROFILE_FIELDS,
    PASSWORD_RESET_INVALID_LINK_MESSAGE,
    PROVISIONAL_ELO_RATING,
)

User = get_user_model()


class AccountService:
    @staticmethod
    def _ensure_unique_registration(username: str, email: str) -> None:
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError({"email": "A user with this email already exists."})
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError({"username": "A user with this username already exists."})

    @staticmethod
    def _validate_account_password(password: str, field_name: str, user: User | None = None) -> None:
        try:
            validate_password(password, user=user)
        except DjangoValidationError as validation_error:
            raise ValidationError({field_name: list(validation_error.messages)})

    @classmethod
    def register_user(cls, *, username: str, email: str, password: str) -> User:
        normalized_email = email.strip().lower()
        normalized_username = username.strip()
        cls._ensure_unique_registration(normalized_username, normalized_email)
        cls._validate_account_password(password, field_name="password")

        return User.objects.create_user(
            username=normalized_username,
            email=normalized_email,
            password=password,
            role=User.Role.PLAYER,
            rating=PROVISIONAL_ELO_RATING,
            status=User.Status.ACTIVE,
        )

    @staticmethod
    def authenticate_user(*, email: str, password: str) -> dict:
        normalized_email = email.strip().lower()
        try:
            account_user = User.objects.get(email__iexact=normalized_email)
        except User.DoesNotExist:
            raise AuthenticationFailed("Invalid email or password.")

        if not account_user.check_password(password):
            raise AuthenticationFailed("Invalid email or password.")

        if account_user.is_suspended or not account_user.is_active:
            raise PermissionDenied("Account is suspended.")

        refresh_token = RefreshToken.for_user(account_user)
        return {
            "access_token": str(refresh_token.access_token),
            "refresh_token": str(refresh_token),
            "token_type": BEARER_TOKEN_TYPE,
            "user": account_user,
        }

    @staticmethod
    def update_profile(account_user: User, profile_data: dict) -> User:
        requested_username = profile_data.get("username")
        if requested_username is not None:
            normalized_username = requested_username.strip()
            username_is_taken = (
                User.objects.filter(username__iexact=normalized_username)
                .exclude(pk=account_user.pk)
                .exists()
            )
            if username_is_taken:
                raise ValidationError({"username": "This username is already taken."})
            account_user.username = normalized_username

        for field_name in EDITABLE_PROFILE_FIELDS:
            if field_name in profile_data:
                setattr(account_user, field_name, profile_data[field_name])

        account_user.save(update_fields=["username", *EDITABLE_PROFILE_FIELDS, "updated_at"])
        return account_user

    @classmethod
    def change_password(
        cls,
        account_user: User,
        *,
        current_password: str,
        new_password: str,
    ) -> None:
        if not account_user.check_password(current_password):
            raise ValidationError({"current_password": "Current password is incorrect."})

        cls._validate_account_password(new_password, field_name="new_password", user=account_user)
        account_user.set_password(new_password)
        account_user.save(update_fields=["password", "updated_at"])

    @staticmethod
    def build_password_reset_url(account_user: User) -> str:
        uid = urlsafe_base64_encode(force_bytes(account_user.pk))
        token = default_token_generator.make_token(account_user)
        return f"{settings.FRONTEND_BASE_URL}/auth?mode=reset&uid={uid}&token={token}"

    @classmethod
    def request_password_reset(cls, *, email: str) -> None:
        normalized_email = email.strip().lower()
        account_user = User.objects.filter(
            email__iexact=normalized_email,
            is_active=True,
            status=User.Status.ACTIVE,
        ).first()
        if account_user is None:
            return

        reset_url = cls.build_password_reset_url(account_user)
        message_body = (
            f"Hello {account_user.username},\n\n"
            "We received a request to reset your Chess Game Application password.\n"
            f"Use the link below to choose a new password:\n{reset_url}\n\n"
            "If you did not request this, you can safely ignore this email."
        )
        send_mail(
            subject="Reset your Chess Arena password",
            message=message_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[account_user.email],
            fail_silently=False,
        )

    @classmethod
    def confirm_password_reset(
        cls,
        *,
        uid: str,
        token: str,
        new_password: str,
    ) -> None:
        try:
            decoded_user_id = force_str(urlsafe_base64_decode(uid))
            account_user = User.objects.get(pk=decoded_user_id)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise ValidationError({"detail": PASSWORD_RESET_INVALID_LINK_MESSAGE})

        if account_user.is_suspended or not account_user.is_active:
            raise ValidationError({"detail": PASSWORD_RESET_INVALID_LINK_MESSAGE})

        if not default_token_generator.check_token(account_user, token):
            raise ValidationError({"detail": PASSWORD_RESET_INVALID_LINK_MESSAGE})

        cls._validate_account_password(new_password, field_name="new_password", user=account_user)
        account_user.set_password(new_password)
        account_user.save(update_fields=["password", "updated_at"])
