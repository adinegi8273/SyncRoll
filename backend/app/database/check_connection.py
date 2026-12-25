from sqlalchemy import text

from backend.app.database.session import engine


def check_connection():

    try:

        with engine.connect() as connection:

            result = connection.execute(
                text(
                    "SELECT current_database(), current_user"
                )
            ).one()

            print("=" * 50)
            print("DATABASE CONNECTION SUCCESSFUL")
            print("=" * 50)

            print(f"Database: {result[0]}")
            print(f"User: {result[1]}")

    except Exception as error:

        print("DATABASE CONNECTION FAILED")
        print(error)
        raise


if __name__ == "__main__":
    check_connection()