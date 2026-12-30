"""Background worker: python -m backend.app.worker"""

import logging
import time

from sqlalchemy.exc import OperationalError

from backend.app.database.session import SessionLocal
from backend.app.services.erp import ERPClient, deliver_batch


logger = logging.getLogger("syncroll.worker")

IDLE_SECONDS = 2


def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s"
    )

    # httpx logs every request at INFO, which hides our own messages.
    logging.getLogger("httpx").setLevel(logging.WARNING)

    client = ERPClient()

    logger.info("ERP worker started. Press Ctrl+C to stop")

    while True:

        try:
            with SessionLocal() as db:
                count = deliver_batch(db, client.send)

            if count:
                logger.info("Processed %s outbox item(s)", count)
                continue

        except OperationalError:
            logger.warning("Database unavailable, trying again")

        time.sleep(IDLE_SECONDS)


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        pass
