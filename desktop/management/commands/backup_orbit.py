from pathlib import Path
from django.core.management.base import BaseCommand
from desktop.backups import make_backup


class Command(BaseCommand):
    help = "Создать резервную копию SQLite и личных файлов (содержит конфиденциальные данные)."

    def add_arguments(self, parser):
        parser.add_argument("destination")

    def handle(self, *args, **options):
        path = Path(options["destination"])
        with make_backup() as source, path.open("xb") as output:
            import shutil

            import os

            os.chmod(path, 0o600)
            shutil.copyfileobj(source, output)
        self.stdout.write(self.style.SUCCESS(f"Резервная копия: {path}"))
