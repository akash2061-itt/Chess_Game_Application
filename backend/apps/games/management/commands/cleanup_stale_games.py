from django.core.management.base import BaseCommand

from apps.games.services import GameService


class Command(BaseCommand):
    help = "Delete expired waiting rooms and stale inactive AI games."

    def handle(self, *args, **options):
        removed_count = GameService().cleanup_stale_games()
        self.stdout.write(f"Removed {removed_count} stale game record(s).")
