from django.contrib.auth.models import AbstractUser
from django.db import models

from config.constants import (
    PROVISIONAL_ELO_RATING,
    RATING_FIELD_BY_CATEGORY,
    TIME_CONTROL_CATEGORIES,
    TIME_CONTROL_RAPID,
)


class User(AbstractUser):
    class Role(models.TextChoices):
        PLAYER = "PLAYER", "Player"
        ADMIN = "ADMIN", "Administrator"

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"

    email = models.EmailField(unique=True)
    role = models.CharField(
        max_length=16,
        choices=Role.choices,
        default=Role.PLAYER,
    )
    rating = models.IntegerField(default=PROVISIONAL_ELO_RATING)
    rating_bullet = models.IntegerField(default=PROVISIONAL_ELO_RATING)
    rating_blitz = models.IntegerField(default=PROVISIONAL_ELO_RATING)
    rating_rapid = models.IntegerField(default=PROVISIONAL_ELO_RATING)
    rating_classical = models.IntegerField(default=PROVISIONAL_ELO_RATING)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    bio = models.TextField(blank=True, default="")
    avatar_url = models.URLField(blank=True, default="")
    country = models.CharField(max_length=64, blank=True, default="")
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        db_table = "users"
        indexes = [
            models.Index(fields=["rating"], name="idx_users_rating"),
            models.Index(fields=["status"], name="idx_users_status"),
            models.Index(fields=["role"], name="idx_users_role"),
        ]

    @property
    def is_suspended(self) -> bool:
        return self.status == self.Status.SUSPENDED

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_staff

    def get_rating_for_category(self, category: str | None) -> int:
        normalized = (category or TIME_CONTROL_RAPID).upper()
        field_name = RATING_FIELD_BY_CATEGORY.get(normalized)
        if field_name:
            return getattr(self, field_name)
        return self.rating

    def set_rating_for_category(self, category: str | None, new_rating: int) -> list[str]:
        normalized = (category or TIME_CONTROL_RAPID).upper()
        field_name = RATING_FIELD_BY_CATEGORY.get(normalized)
        self.rating = new_rating
        update_fields = ["rating", "updated_at"]
        if field_name:
            setattr(self, field_name, new_rating)
            update_fields.append(field_name)
        return update_fields

    def get_ratings_map(self) -> dict[str, int]:
        return {
            category: getattr(self, RATING_FIELD_BY_CATEGORY[category])
            for category in TIME_CONTROL_CATEGORIES
        }

    def __str__(self) -> str:
        return f"{self.username} ({self.rating})"
