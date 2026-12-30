from django.core.management.base import BaseCommand, CommandError
from desktop.backups import restore_backup


class Command(BaseCommand):
    help = "Восстановить резервную копию. СНАЧАЛА остановите все серверы Orbit OS."

    def add_arguments(self, parser):
        parser.add_argument("source")
        parser.add_argument("--server-stopped", action="store_true")

    def handle(self, *args, **options):
        if not options["server_stopped"]:
            raise CommandError(
                "Остановите ВСЕ веб-процессы и повторите с --server-stopped. Через работающую админку восстановление не выполняется."
            )
        old = restore_backup(options["source"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Восстановлено. Старая база сохранена: {old}. Старое media сохранено рядом с новым. Все сессии завершены."
            )
        )
