from django.core.management.base import BaseCommand
from shortener.services.batch_processor import process_next_batch, worker_loop


class Command(BaseCommand):
    help = "Process queued import batches."

    def add_arguments(self, parser):
        parser.add_argument(
            "--once",
            action="store_true",
            help="Process a single batch and exit.",
        )

    def handle(self, *args, **options):
        once = options["once"]
        if once:
            process_next_batch()
            return
        worker_loop()
