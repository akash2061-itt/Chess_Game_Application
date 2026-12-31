from django.contrib.auth import get_user_model
from rest_framework import serializers

from config.constants import (
    MAX_BIO_LENGTH,
    MAX_COUNTRY_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    MIN_USERNAME_LENGTH,
)

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(
        min_length=MIN_USERNAME_LENGTH,
        max_length=MAX_USERNAME_LENGTH,
    )
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=MIN_PASSWORD_LENGTH)


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class UserProfileSerializer(serializers.ModelSerializer):
    trophies = serializers.SerializerMethodField()
    ratings = serializers.SerializerMethodField()

    def get_trophies(self, obj) -> list[dict]:
        from apps.tournaments.services import serialize_trophy

        return [
            serialize_trophy(trophy)
            for trophy in obj.trophies.select_related("tournament")
        ]

    def get_ratings(self, obj) -> dict[str, int]:
        return obj.get_ratings_map()

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "role",
            "rating",
            "ratings",
            "status",
            "bio",
            "avatar_url",
            "country",
            "date_joined",
            "trophies",
        )
        read_only_fields = (
            "id",
            "email",
            "role",
            "rating",
            "ratings",
            "status",
            "date_joined",
            "trophies",
        )


class ProfileUpdateSerializer(serializers.Serializer):
    username = serializers.CharField(
        min_length=MIN_USERNAME_LENGTH,
        max_length=MAX_USERNAME_LENGTH,
        required=False,
    )
    bio = serializers.CharField(max_length=MAX_BIO_LENGTH, required=False, allow_blank=True)
    avatar_url = serializers.URLField(required=False, allow_blank=True)
    country = serializers.CharField(max_length=MAX_COUNTRY_LENGTH, required=False, allow_blank=True)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=MIN_PASSWORD_LENGTH)


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=MIN_PASSWORD_LENGTH)
