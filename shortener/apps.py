import logging
import os
import sys
import threading

from django.apps import AppConfig

_worker_lock = threading.Lock()
_worker_started = False


class ShortenerConfig(AppConfig):
    name = 'shortener'

    def ready(self) -> None:
        global _worker_started
        if not _is_truthy(os.getenv("BATCH_WORKER_ENABLED", "")):
            return
        if "PYTEST_CURRENT_TEST" in os.environ or "pytest" in sys.modules:
            return
        if not any("runserver" in arg for arg in sys.argv):
            return

        with _worker_lock:
            if _worker_started:
                return
            _worker_started = True

        from shortener.services.batch_processor import worker_loop

        logging.getLogger(__name__).info("Batch worker started")
        thread = threading.Thread(
            target=worker_loop,
            daemon=True,
            name="shortener-batch-worker",
        )
        thread.start()


def _is_truthy(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "on"}
