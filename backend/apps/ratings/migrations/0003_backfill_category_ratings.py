from django.db import migrations

from config.constants import PROVISIONAL_ELO_RATING, RATING_FIELD_BY_CATEGORY


def backfill_category_ratings(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    RatingHistory = apps.get_model("ratings", "RatingHistory")

    user_category_ratings = {}
    entries = RatingHistory.objects.select_related("game").order_by("created_at", "id")

    for entry in entries:
        category = entry.game.time_control_category
        if entry.time_control_category != category:
            entry.time_control_category = category
            entry.save(update_fields=["time_control_category"])
        if category in RATING_FIELD_BY_CATEGORY:
            user_category_ratings.setdefault(entry.player_id, {})[category] = entry.new_rating

    for user_id, category_map in user_category_ratings.items():
        update_values = {
            RATING_FIELD_BY_CATEGORY[category]: rating_value
            for category, rating_value in category_map.items()
        }
        if update_values:
            User.objects.filter(pk=user_id).update(**update_values)


def reset_category_ratings(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    User.objects.all().update(
        rating_bullet=PROVISIONAL_ELO_RATING,
        rating_blitz=PROVISIONAL_ELO_RATING,
        rating_rapid=PROVISIONAL_ELO_RATING,
        rating_classical=PROVISIONAL_ELO_RATING,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0002_user_rating_blitz_user_rating_bullet_and_more"),
        ("ratings", "0002_ratinghistory_time_control_category_and_more"),
    ]

    operations = [
        migrations.RunPython(backfill_category_ratings, reset_category_ratings),
    ]
