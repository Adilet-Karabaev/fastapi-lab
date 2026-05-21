"""Simple Redis email worker for Docker Compose."""
import logging
import time

from background_jobs import start_scheduler
from email_service import process_email_once

logging.basicConfig(level=logging.INFO)


def main() -> None:
    logging.info("LeanStock email worker started")
    scheduler = start_scheduler()
    while True:
        try:
            result = process_email_once()
            if result.get("processed"):
                logging.info("Email worker result: %s", result)
            time.sleep(3)
        except KeyboardInterrupt:
            scheduler.shutdown()
            raise


if __name__ == "__main__":
    main()
