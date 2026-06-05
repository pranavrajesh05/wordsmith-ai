"""
WordSmith — Application Configuration
Stores database URI, secret key, and app-wide settings.
"""

import os


class Config:
    """Central configuration for the WordSmith application."""

    # Secret key for session cookies (change this in production!)
    SECRET_KEY = os.environ.get("SECRET_KEY", "wordsmith-dev-secret-key-change-me")

    # Database connection string
    # Uses SQLite by default (zero-config, file-based)
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///" + os.path.join(os.path.abspath(os.path.dirname(__file__)), "wordsmith.db")
    )

    # Silence the deprecation warning
    SQLALCHEMY_TRACK_MODIFICATIONS = False
