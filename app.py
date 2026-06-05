"""
WordSmith — IELTS Vocabulary Game (FastAPI Edition)
A FastAPI app with SQLite, authentication, leaderboard,
dashboard, game history, and achievements.
"""

import json
import os
import logging
import sys
from datetime import datetime, timezone
from contextlib import asynccontextmanager
from typing import List, Dict, Any

from fastapi import FastAPI, Request, Form, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from pydantic import BaseModel, Field
from jinja2 import pass_context

from config import Config
from models import Base, User, GameHistory, PlayerStats, Achievement
import ai_service

# ── Configure Logging ──────────────────────────────────────────────

logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)


# ── Create Engine & SessionLocal ───────────────────────────────────

engine = create_engine(Config.SQLALCHEMY_DATABASE_URI, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


# ── Lifespan/Startup Tasks ─────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events management for DB initialization."""
    try:
        logger.info("Creating database tables (if not present)...")
        Base.metadata.create_all(bind=engine)
        
        # Ensure column exists for resume functionality
        from sqlalchemy import inspect
        inspector = inspect(engine)
        columns = [c['name'] for c in inspector.get_columns('users')]
        if 'saved_game_state' not in columns:
            logger.info("Adding saved_game_state column to users table...")
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN saved_game_state TEXT"))
            logger.info("Column added successfully.")
            
        # Ensure columns exist for IELTS modules in game_history
        gh_columns = [c['name'] for c in inspector.get_columns('game_history')]
        if 'mode' not in gh_columns:
            logger.info("Adding mode column to game_history table...")
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE game_history ADD COLUMN mode VARCHAR(50) DEFAULT 'vocabulary'"))
            logger.info("Column mode added successfully.")
        if 'details' not in gh_columns:
            logger.info("Adding details column to game_history table...")
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE game_history ADD COLUMN details TEXT"))
            logger.info("Column details added successfully.")
            
        logger.info("Database initialized successfully.")
    except Exception as e:
        logger.exception("Database initialization failed: %s", e)
    yield


# ── Initialize App ─────────────────────────────────────────────────

app = FastAPI(
    title="WordSmith API",
    description="Interactive backend services for the WordSmith Vocabulary Game.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable sessions
app.add_middleware(SessionMiddleware, secret_key=Config.SECRET_KEY)

# Templates Setup
def session_context_processor(request: Request):
    return {"session": request.session}

templates = Jinja2Templates(directory="templates", context_processors=[session_context_processor])
app.mount("/static", StaticFiles(directory="static"), name="static")


# ── Template Context Helpers ───────────────────────────────────────

@pass_context
def custom_url_for(context: dict, name: str, **path_params):
    """Override default url_for to translate Flask syntax (filename) for static files."""
    request = context["request"]
    if name == "static" and "filename" in path_params:
        path_params["path"] = path_params.pop("filename")
    return str(request.url_for(name, **path_params))

@pass_context
def get_flashed_messages(context: dict, with_categories: bool = False):
    """Retrieve and clear flash messages stored in the user's session."""
    request = context["request"]
    messages = request.session.pop("flash_messages", [])
    if with_categories:
        return [(msg.get("category", "info"), msg.get("message", "")) for msg in messages]
    return [msg.get("message", "") for msg in messages]

templates.env.globals["url_for"] = custom_url_for
templates.env.globals["get_flashed_messages"] = get_flashed_messages


def flash(request: Request, message: str, category: str = "info"):
    """Push a flash message into the user's session."""
    if "flash_messages" not in request.session:
        request.session["flash_messages"] = []
    request.session["flash_messages"].append({"message": message, "category": category})


# ── Dependencies ───────────────────────────────────────────────────

def get_db():
    """Dependency to retrieve a new database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_authenticated_user(request: Request, db: Session = Depends(get_db)):
    """Enforce and return current user based on cookie-backed session."""
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or unauthorized. Please log in."
        )
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found."
        )
    return user


# ── Helper: Load Questions ───────────────────────────────────────

def load_questions():
    """Read all questions from the JSON file."""
    path = os.path.join(os.path.dirname(__file__), "questions.json")
    with open(path, "r", encoding="utf-8") as file:
        questions = json.load(file)
    return questions


def load_ielts_questions():
    """Read all IELTS questions from the ielts_questions.json file."""
    path = os.path.join(os.path.dirname(__file__), "ielts_questions.json")
    with open(path, "r", encoding="utf-8") as file:
        questions = json.load(file)
    return questions


# ── Pydantic Request/Response DTOs ─────────────────────────────────

class SaveGameRequest(BaseModel):
    score: int = Field(..., examples=[150], description="Total score from the game")
    level_reached: int = Field(..., examples=[4], description="Highest level reached")
    best_streak: int = Field(..., examples=[5], description="Best streak in the game")
    correct_count: int = Field(..., examples=[12], description="Number of correct answers")
    wrong_count: int = Field(..., examples=[3], description="Number of wrong answers")

class SaveGameResponse(BaseModel):
    status: str = Field(..., examples=["saved"])
    highest_score: int = Field(..., examples=[150])
    best_streak: int = Field(..., examples=[5])
    new_achievements: List[str] = Field(..., examples=[["Streak Master", "Vocabulary Expert"]])

class UserStatsResponse(BaseModel):
    highest_score: int = Field(..., examples=[500])
    best_streak: int = Field(..., examples=[10])
    total_games: int = Field(..., examples=[50])
    average_accuracy: float = Field(..., examples=[75.5])

class HasSavedGameResponse(BaseModel):
    has_saved_game: bool = Field(..., examples=[True])


# IELTS Requests DTOs
class ReadingExplainRequest(BaseModel):
    passage: str
    question: str
    options: List[str]
    correct_answer: str
    user_answer: str = ""

class ReadingExplainResponse(BaseModel):
    correct_explanation: str = Field(..., description="Explanation of why the answer is correct")
    distractor_explanations: Dict[str, str] = Field(..., description="Explanations of why other options are wrong")
    text_reference: str = Field(..., description="Exact reference from the text")

class WritingGradeRequest(BaseModel):
    prompt: str
    essay: str

class CriteriaScore(BaseModel):
    score: float
    feedback: str

class WritingCriteria(BaseModel):
    task_response: CriteriaScore
    coherence_cohesion: CriteriaScore
    lexical_resource: CriteriaScore
    grammatical_range_accuracy: CriteriaScore

class WritingGradeResponse(BaseModel):
    overall_band: float
    criteria: WritingCriteria
    key_improvements: List[str]
    corrected_sentences: Dict[str, str]
    word_count: int

class SpeakingGradeRequest(BaseModel):
    cue_card: str
    transcript: str
    duration_sec: int

class SpeakingCriteria(BaseModel):
    fluency_coherence: CriteriaScore
    lexical_resource: CriteriaScore
    grammatical_range_accuracy: CriteriaScore
    pronunciation: CriteriaScore

class SpeakingGradeResponse(BaseModel):
    overall_band: float
    criteria: SpeakingCriteria
    fillers_detected: List[str]
    words_per_minute: int
    key_coaching_tips: List[str]

class IELTSSaveRequest(BaseModel):
    mode: str
    score: float
    details: str

class IELTSSaveResponse(BaseModel):
    status: str
    game_id: int


# ══════════════════════════════════════════════════════════════════
#  AUTHENTICATION ENDPOINTS
# ══════════════════════════════════════════════════════════════════

@app.get("/register", response_class=HTMLResponse, tags=["Authentication"], name="register")
def register_get(request: Request):
    """Show the account registration form."""
    if "user_id" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse("register.html", {"request": request})


@app.post("/register", response_class=HTMLResponse, tags=["Authentication"])
def register_post(
    request: Request,
    username: str = Form(""),
    email: str = Form(""),
    password: str = Form(""),
    confirm_password: str = Form(""),
    db: Session = Depends(get_db)
):
    """Register a new player account."""
    if "user_id" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

    username = username.strip()
    email = email.strip().lower()
    errors = []

    if not username or len(username) < 3:
        errors.append("Username must be at least 3 characters.")
    if not email or "@" not in email:
        errors.append("Please enter a valid email address.")
    if not password or len(password) < 6:
        errors.append("Password must be at least 6 characters.")
    if password != confirm_password:
        errors.append("Passwords do not match.")

    if db.query(User).filter_by(username=username).first():
        errors.append("Username is already taken.")
    if db.query(User).filter_by(email=email).first():
        errors.append("Email is already registered.")

    if errors:
        for error in errors:
            flash(request, error, "error")
        return templates.TemplateResponse(
            "register.html", 
            {"request": request, "username": username, "email": email}
        )

    new_user = User(username=username, email=email)
    new_user.set_password(password)
    db.add(new_user)
    db.commit()

    # Create empty stats record for the new user
    new_stats = PlayerStats(user_id=new_user.id)
    db.add(new_stats)
    db.commit()

    flash(request, "Account created! Please log in.", "success")
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/login", response_class=HTMLResponse, tags=["Authentication"], name="login")
def login_get(request: Request):
    """Show the account login form."""
    if "user_id" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse("login.html", {"request": request})


@app.post("/login", response_class=HTMLResponse, tags=["Authentication"])
def login_post(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    db: Session = Depends(get_db)
):
    """Authenticate credentials and create session."""
    if "user_id" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

    username = username.strip()
    user = db.query(User).filter_by(username=username).first()

    if user and user.check_password(password):
        request.session["user_id"] = user.id
        request.session["username"] = user.username
        flash(request, f"Welcome back, {user.username}!", "success")
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    else:
        flash(request, "Invalid username or password.", "error")
        return templates.TemplateResponse(
            "login.html", 
            {"request": request, "username": username}
        )


@app.get("/logout", tags=["Authentication"])
def logout(request: Request):
    """Terminate user session and cookie."""
    request.session.clear()
    flash(request, "You have been logged out.", "success")
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)


# ══════════════════════════════════════════════════════════════════
#  WEB UI PAGES
# ══════════════════════════════════════════════════════════════════

@app.get("/", response_class=HTMLResponse, tags=["Pages"])
def home(request: Request, db: Session = Depends(get_db)):
    """Render main interactive gameplay screen."""
    user_id = request.session.get("user_id")
    if not user_id:
        flash(request, "Please log in to continue.", "warning")
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    
    user = db.get(User, user_id)
    return templates.TemplateResponse("index.html", {"request": request, "user": user})


@app.get("/dashboard", response_class=HTMLResponse, tags=["Pages"])
def dashboard(request: Request, db: Session = Depends(get_db)):
    """Render personal dashboard with lifetime scores, stats, and achievements."""
    user_id = request.session.get("user_id")
    if not user_id:
        flash(request, "Please log in to continue.", "warning")
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    user = db.get(User, user_id)
    stats = db.query(PlayerStats).filter_by(user_id=user.id).first()

    # Get recent games (latest 10)
    all_games = (
        db.query(GameHistory)
        .filter_by(user_id=user.id)
        .order_by(GameHistory.played_at.desc())
        .all()
    )
    recent_games = all_games[:10]

    # Calculate unified standard metrics
    total_xp = 0
    ielts_scores = []
    vocab_high_score = 0
    
    for game in all_games:
        if game.mode in ['reading', 'listening', 'writing', 'speaking']:
            # IELTS Lab: Score is stored as band * 10. 
            band = game.score / 10.0
            ielts_scores.append(band)
            total_xp += int(band * 100) # Give 100 XP per band point (e.g. 7.0 = 700 XP)
        else:
            # Arcade Game
            total_xp += game.score
            if game.score > vocab_high_score:
                vocab_high_score = game.score
                
    avg_band = round(sum(ielts_scores) / len(ielts_scores), 1) if ielts_scores else 0.0

    # Get achievements
    achievements = db.query(Achievement).filter_by(user_id=user.id).all()
    achievement_names = [a.name for a in achievements]

    # All possible achievements for display
    all_achievements = [
        {"name": "First Game",       "icon": "🎮", "desc": "Complete your first game"},
        {"name": "Streak Master",    "icon": "🔥", "desc": "Reach a 5 streak in a game"},
        {"name": "Vocabulary Expert", "icon": "📚", "desc": "Score 200 or more"},
        {"name": "Level 10 Reached", "icon": "⭐", "desc": "Reach level 10"},
        {"name": "Sharpshooter",     "icon": "🎯", "desc": "Achieve 80%+ accuracy"},
        {"name": "Centurion",        "icon": "💯", "desc": "Play 100 games"},
        {"name": "Unstoppable",      "icon": "⚡", "desc": "Reach a 10 streak"},
        {"name": "Word Legend",      "icon": "👑", "desc": "Score 500 or more"},
    ]

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "stats": stats,
            "recent_games": recent_games,
            "achievement_names": achievement_names,
            "all_achievements": all_achievements,
            "total_xp": total_xp,
            "avg_band": avg_band,
            "vocab_high_score": vocab_high_score
        }
    )


@app.get("/leaderboard", response_class=HTMLResponse, tags=["Pages"])
def leaderboard(request: Request, db: Session = Depends(get_db)):
    """Render top player leaderboards across high scores, streaks, and accuracies."""
    user_id = request.session.get("user_id")
    if not user_id:
        flash(request, "Please log in to continue.", "warning")
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    user = db.get(User, user_id)

    # Top 20 by highest score
    top_scores = (
        db.query(User.username, PlayerStats.highest_score, PlayerStats.total_games)
        .join(PlayerStats, User.id == PlayerStats.user_id)
        .filter(PlayerStats.total_games > 0)
        .order_by(PlayerStats.highest_score.desc())
        .limit(20)
        .all()
    )

    # Top 20 by best streak
    top_streaks = (
        db.query(User.username, PlayerStats.best_streak, PlayerStats.total_games)
        .join(PlayerStats, User.id == PlayerStats.user_id)
        .filter(PlayerStats.total_games > 0)
        .order_by(PlayerStats.best_streak.desc())
        .limit(20)
        .all()
    )

    # Top 20 by average accuracy (with at least 3 games)
    top_accuracy = (
        db.query(User.username, PlayerStats.average_accuracy, PlayerStats.total_games)
        .join(PlayerStats, User.id == PlayerStats.user_id)
        .filter(PlayerStats.total_games >= 3)
        .order_by(PlayerStats.average_accuracy.desc())
        .limit(20)
        .all()
    )

    return templates.TemplateResponse(
        "leaderboard.html",
        {
            "request": request,
            "user": user,
            "top_scores": top_scores,
            "top_streaks": top_streaks,
            "top_accuracy": top_accuracy
        }
    )


# ══════════════════════════════════════════════════════════════════
#  API ROUTES
# ══════════════════════════════════════════════════════════════════

@app.get("/api/questions", response_model=List[Dict[str, Any]], tags=["Questions"])
def get_questions(user: User = Depends(get_authenticated_user)):
    """Fetch all available vocabulary questions."""
    questions = load_questions()
    return questions


@app.post("/api/save-game", response_model=SaveGameResponse, tags=["Game Management"])
def save_game(
    data: SaveGameRequest,
    user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    """Save game statistics upon session end, updates player stats, and checks achievements."""
    game_score = data.score
    game_level = data.level_reached
    game_streak = data.best_streak
    game_correct = data.correct_count
    game_wrong = data.wrong_count

    # Calculate accuracy
    total_answers = game_correct + game_wrong
    game_accuracy = round((game_correct / total_answers) * 100, 1) if total_answers > 0 else 0.0

    # Save Game History
    game = GameHistory(
        user_id=user.id,
        score=game_score,
        level_reached=game_level,
        best_streak=game_streak,
        accuracy=game_accuracy
    )
    db.add(game)

    # Update Player Stats
    stats = db.query(PlayerStats).filter_by(user_id=user.id).first()
    if not stats:
        stats = PlayerStats(user_id=user.id)
        db.add(stats)

    stats.total_games += 1
    stats.total_correct += game_correct
    stats.total_wrong += game_wrong

    # Update highest score
    if game_score > stats.highest_score:
        stats.highest_score = game_score

    # Update best streak
    if game_streak > stats.best_streak:
        stats.best_streak = game_streak

    # Recalculate average accuracy
    total_all = stats.total_correct + stats.total_wrong
    if total_all > 0:
        stats.average_accuracy = round((stats.total_correct / total_all) * 100, 1)

    # Check Achievements
    new_achievements = check_achievements(db, user.id, stats, game_score, game_streak, game_accuracy, game_level)

    db.commit()

    return {
        "status": "saved",
        "highest_score": stats.highest_score,
        "best_streak": stats.best_streak,
        "new_achievements": new_achievements
    }


@app.get("/api/user-stats", response_model=UserStatsResponse, tags=["Player Stats"])
def get_user_stats(
    user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    """Retrieve cumulative player stats."""
    stats = db.query(PlayerStats).filter_by(user_id=user.id).first()
    if not stats:
        return {"highest_score": 0, "best_streak": 0, "total_games": 0, "average_accuracy": 0.0}

    return {
        "highest_score": stats.highest_score,
        "best_streak": stats.best_streak,
        "total_games": stats.total_games,
        "average_accuracy": stats.average_accuracy
    }


@app.post("/api/pause-game", tags=["Game Management"])
def pause_game(
    data: Dict[str, Any],
    user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    """Serialize and save intermediate game state."""
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No data provided")
    
    # Store the state as a JSON string
    user.saved_game_state = json.dumps(data)
    db.commit()
    return {"status": "saved"}


@app.post("/api/resume-game", tags=["Game Management"])
def resume_game(
    user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    """De-serialize saved game state and clear it from db immediately."""
    if not user.saved_game_state:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No saved game found")
    
    state = json.loads(user.saved_game_state)
    
    # Clear it immediately so it can only be resumed once
    user.saved_game_state = None
    db.commit()
    
    return {"status": "resumed", "state": state}


@app.get("/api/has-saved-game", response_model=HasSavedGameResponse, tags=["Game Management"])
def has_saved_game(user: User = Depends(get_authenticated_user)):
    """Check if the current player has a game checkpoint to load."""
    return {"has_saved_game": user.saved_game_state is not None}


# ── IELTS AI Endpoints ──────────────────────────────────────────────

@app.get("/api/ielts/questions", tags=["IELTS Hub (All Modules)"])
def get_ielts_questions(user: User = Depends(get_authenticated_user)):
    """Fetch all available IELTS Reading, Listening, Writing, and Speaking tasks."""
    return load_ielts_questions()


@app.post("/api/ielts/explain-reading", response_model=ReadingExplainResponse, tags=["IELTS Reading Module"])
def explain_reading(
    data: ReadingExplainRequest,
    user: User = Depends(get_authenticated_user)
):
    """Retrieve AI-powered RAG explanation for a Reading question choice."""
    explanation = ai_service.explain_reading_question(
        passage=data.passage,
        question=data.question,
        options=data.options,
        correct_answer=data.correct_answer,
        user_answer=data.user_answer
    )
    return explanation


@app.post("/api/ielts/grade-writing", response_model=WritingGradeResponse, tags=["IELTS Writing Module"])
def grade_writing(
    data: WritingGradeRequest,
    user: User = Depends(get_authenticated_user)
):
    """Submit essay to the AI Writing Grader and receive scoring and suggestions."""
    evaluation = ai_service.grade_writing_essay(
        prompt=data.prompt,
        essay=data.essay
    )
    return evaluation


@app.post("/api/ielts/grade-speaking", response_model=SpeakingGradeResponse, tags=["IELTS Speaking Module"])
def grade_speaking(
    data: SpeakingGradeRequest,
    user: User = Depends(get_authenticated_user)
):
    """Grade a transcribed spoken cue card response."""
    evaluation = ai_service.grade_speaking_transcript(
        cue_card=data.cue_card,
        transcript=data.transcript,
        duration_sec=data.duration_sec
    )
    return evaluation


@app.post("/api/ielts/save-result", response_model=IELTSSaveResponse, tags=["IELTS Database & Progress"])
def save_ielts_result(
    data: IELTSSaveRequest,
    user: User = Depends(get_authenticated_user),
    db: Session = Depends(get_db)
):
    """Save an IELTS training session result to Game History."""
    # Convert band score (e.g. 7.5) to score scale 10-100 (e.g. 75)
    score_value = int(data.score * 10)
    
    game = GameHistory(
        user_id=user.id,
        score=score_value,
        level_reached=1,
        best_streak=0,
        accuracy=100.0,
        mode=data.mode,
        details=data.details
    )
    db.add(game)
    
    # Update PlayerStats totals
    stats = db.query(PlayerStats).filter_by(user_id=user.id).first()
    if not stats:
        stats = PlayerStats(user_id=user.id)
        db.add(stats)
        
    stats.total_games += 1
    if score_value > stats.highest_score:
        stats.highest_score = score_value
        
    db.commit()
    return {"status": "saved", "game_id": game.id}


@app.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint verifying DB connection."""
    try:
        db.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception as e:
        logger.exception("Health check failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database connection error: {str(e)}"
        )


# ── Achievement Verification ───────────────────────────────────────

def check_achievements(db: Session, user_id: int, stats: PlayerStats, score: int, streak: int, accuracy: float, level: int):
    """Check thresholds and unlock new achievements."""
    existing = {a.name for a in db.query(Achievement).filter_by(user_id=user_id).all()}
    newly_unlocked = []

    checks = [
        ("First Game",        stats.total_games >= 1),
        ("Streak Master",     streak >= 5),
        ("Vocabulary Expert",  score >= 200),
        ("Level 10 Reached",  level >= 10),
        ("Sharpshooter",      accuracy >= 80.0),
        ("Centurion",         stats.total_games >= 100),
        ("Unstoppable",       streak >= 10),
        ("Word Legend",       score >= 500),
    ]

    for name, condition in checks:
        if condition and name not in existing:
            achievement = Achievement(user_id=user_id, name=name)
            db.add(achievement)
            newly_unlocked.append(name)

    return newly_unlocked


# ── Run Local Server ───────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=5000, reload=True)
