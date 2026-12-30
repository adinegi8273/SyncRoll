from getpass import getpass

from pydantic import ValidationError

from backend.app.database.session import SessionLocal
from backend.app.models.enums import UserRole
from backend.app.schemas.auth import UserCreate

from backend.app.services.auth import (
    create_user,
    DuplicateUserError
)


def main():

    email = input("Admin email: ").strip()

    password = getpass("Admin password: ")
    confirm_password = getpass("Confirm password: ")

    if password != confirm_password:
        print("Passwords do not match.")
        return

    try:
        data = UserCreate(
            email=email,
            password=password,
            role=UserRole.ADMIN
        )

    except ValidationError:
        print("Invalid email or password length.")
        return

    with SessionLocal() as db:

        try:
            user = create_user(db, data)

            print("Administrator created successfully.")
            print(f"Email: {user.email}")
            print(f"User ID: {user.id}")

        except DuplicateUserError:
            print("Email already registered.")


if __name__ == "__main__":
    main()