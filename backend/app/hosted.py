"""Runs the whole project in one container, for a free host.

    python -m backend.app.hosted

It updates the tables, creates the first administrator and the demo
data if they are missing, and then starts the API, the worker and the
simulated ERP. With a paid host, run them as separate services instead,
like docker-compose.yml does.
"""

import os
import subprocess
import sys
import time

from pydantic import SecretStr

from backend.app.core.config import settings
from backend.app.core.seed_demo import (
    add_todays_classes,
    create_demo,
    demo_exists,
    find_admin
)
from backend.app.database.session import SessionLocal
from backend.app.models.enums import UserRole
from backend.app.schemas.auth import UserCreate
from backend.app.services.auth import create_user


def prepare_data():

    with SessionLocal() as db:

        admin = find_admin(db)

        if admin is None:

            admin = create_user(
                db,
                UserCreate(
                    email=os.environ["ADMIN_EMAIL"],
                    password=SecretStr(os.environ["ADMIN_PASSWORD"]),
                    role=UserRole.ADMIN
                )
            )
            print("First administrator created")

        if settings.demo_password is None:
            return

        if demo_exists(db):
            add_todays_classes(db)

        else:
            create_demo(db, admin, settings.demo_password.get_secret_value())
            print("Demo data created")


def main():

    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"], check=True
    )
    prepare_data()

    # The first password is only needed once, so do not pass it on.
    environment = {
        key: value
        for key, value in os.environ.items()
        if key != "ADMIN_PASSWORD"
    }

    commands = [
        [
            sys.executable, "-m", "uvicorn", "backend.app.main:app",
            "--host", "0.0.0.0",
            "--port", os.environ.get("PORT", "8000"),
            # The host's proxy tells us the visitor's real address.
            "--proxy-headers", "--forwarded-allow-ips", "*"
        ],
        [sys.executable, "-m", "backend.erp_simulator"],
        [sys.executable, "-m", "backend.app.worker"],
    ]

    processes = [
        subprocess.Popen(command, env=environment) for command in commands
    ]

    # If one program stops, stop everything. The host starts us again.
    while all(process.poll() is None for process in processes):
        time.sleep(1)

    for process in processes:
        process.terminate()

    sys.exit(1)


if __name__ == "__main__":
    main()
