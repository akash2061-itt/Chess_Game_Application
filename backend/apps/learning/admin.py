from django.contrib import admin

from .models import Opening, Puzzle, PuzzleAttempt, PuzzleBattle


@admin.register(Puzzle)
class PuzzleAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "difficulty", "theme", "puzzle_date")
    list_filter = ("difficulty", "theme")


@admin.register(PuzzleAttempt)
class PuzzleAttemptAdmin(admin.ModelAdmin):
    list_display = ("id", "puzzle", "player", "is_correct", "attempted_at")
    list_filter = ("is_correct",)


@admin.register(Opening)
class OpeningAdmin(admin.ModelAdmin):
    list_display = ("eco", "name", "family", "side", "level", "ply_count", "source")
    list_filter = ("family", "side", "level", "source")
    search_fields = ("eco", "name", "pgn")


@admin.register(PuzzleBattle)
class PuzzleBattleAdmin(admin.ModelAdmin):
    list_display = ("id", "status", "player_one", "player_two", "p1_score", "p2_score", "winner", "result_reason")
    list_filter = ("status", "result_reason")
