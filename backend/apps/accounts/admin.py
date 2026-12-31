from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        "id",
        "username",
        "email",
        "role",
        "rating",
        "rating_rapid",
        "rating_blitz",
        "rating_bullet",
        "rating_classical",
        "status",
        "is_staff",
    )
    list_filter = ("role", "status", "is_staff")
    search_fields = ("username", "email")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Chess Platform", {
            "fields": (
                "role",
                "rating",
                "rating_bullet",
                "rating_blitz",
                "rating_rapid",
                "rating_classical",
                "status",
                "bio",
                "avatar_url",
                "country",
            )
        }),
    )
