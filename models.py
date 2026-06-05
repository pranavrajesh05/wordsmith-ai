"""
WordSmith — Database Models (FastAPI Edition)
Defines User, GameHistory, PlayerStats, and Achievement tables
using standard SQLAlchemy ORM.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, ForeignKey
from sqlalchemy.orm import relationship, declarative_base
from werkzeug.security import generate_password_hash, check_password_hash

# Standard SQLAlchemy Declarative Base
Base = declarative_base()


# ── User Model ───────────────────────────────────────────────────

class User(Base):
    """A registered player."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(80), unique=True, nullable=False)
    email = Column(String(120), unique=True, nullable=False)
    password_hash = Column(String(256), nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    saved_game_state = Column(Text, nullable=True)

    # Relationships using backref (dynamic back-population)
    games = relationship("GameHistory", backref="player", cascade="all, delete-orphan")
    stats = relationship("PlayerStats", backref="player", uselist=False, cascade="all, delete-orphan")
    achievements = relationship("Achievement", backref="player", cascade="all, delete-orphan")

    def set_password(self, password):
        """Hash and store the password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify a password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f"<User {self.username}>"


# ── Game History Model ───────────────────────────────────────────

class GameHistory(Base):
    """One completed game session."""

    __tablename__ = "game_history"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    score = Column(Integer, nullable=False, default=0)
    level_reached = Column(Integer, nullable=False, default=1)
    best_streak = Column(Integer, nullable=False, default=0)
    accuracy = Column(Float, nullable=False, default=0.0)
    played_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    mode = Column(String(50), nullable=False, default="vocabulary")
    details = Column(Text, nullable=True)

    def __repr__(self):
        return f"<Game user={self.user_id} score={self.score} mode={self.mode}>"


# ── Player Stats Model ──────────────────────────────────────────

class PlayerStats(Base):
    """Aggregated lifetime stats for a player (one-to-one with User)."""

    __tablename__ = "player_stats"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    highest_score = Column(Integer, default=0)
    total_games = Column(Integer, default=0)
    average_accuracy = Column(Float, default=0.0)
    total_correct = Column(Integer, default=0)
    total_wrong = Column(Integer, default=0)
    best_streak = Column(Integer, default=0)

    def __repr__(self):
        return f"<Stats user={self.user_id} high={self.highest_score}>"


# ── Achievement Model ────────────────────────────────────────────

class Achievement(Base):
    """An achievement unlocked by a player."""

    __tablename__ = "achievements"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    name = Column(String(100), nullable=False)
    unlocked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    def __repr__(self):
        return f"<Achievement {self.name} user={self.user_id}>"
