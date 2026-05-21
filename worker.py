"""Simple Redis email worker for Docker Compose."""
import logging
import time

from email_service import process_email_once

logging.basicConfig(level=logging.INFO)


def main() -> None:
    logging.info("LeanStock email worker started")
    while True:
        result = process_email_once()
        if result.get("processed"):
            logging.info("Email worker result: %s", result)
        time.sleep(3)


if __name__ == "__main__":
    main()
