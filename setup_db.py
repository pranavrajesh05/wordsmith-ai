"""
Small helper to create the database schema and optionally add a test user.
Usage:
  python setup_db.py           # creates tables
  python setup_db.py --create-user username password
"""
import argparse
from sqlalchemy import text
from app import engine, SessionLocal
from models import Base, User, PlayerStats


def main():
    parser = argparse.ArgumentParser(description="Setup the database for WordSmith")
    parser.add_argument("--create-user", nargs=2, metavar=("username", "password"), help="Create a user with USERNAME and PASSWORD")
    args = parser.parse_args()

    print("Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("Tables created.")

    if args.create_user:
        username, password = args.create_user
        db_session = SessionLocal()
        try:
            if db_session.query(User).filter_by(username=username).first():
                print(f"User '{username}' already exists.")
            else:
                email = f"{username}@example.com"
                user = User(username=username, email=email)
                user.set_password(password)
                db_session.add(user)
                db_session.commit()
                
                # create stats row
                stats = PlayerStats(user_id=user.id)
                db_session.add(stats)
                db_session.commit()
                print(f"Created user '{username}' with email '{email}'.")
        finally:
            db_session.close()

if __name__ == "__main__":
    main()
