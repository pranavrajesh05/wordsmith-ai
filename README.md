<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-blue?logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/FastAPI-0.100+-009688?logo=fastapi&logoColor=white" />
  <img src="https://img.shields.io/badge/AI-Mistral%20API-FF6F00?logo=data:image/svg+xml;base64,..." />
  <img src="https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white" />
  <img src="https://img.shields.io/badge/License-MIT-green" />
</p>

# WordSmith AI — IELTS Preparation & English Learning Platform

> An AI-powered, gamified English learning platform for IELTS preparation, built as an internship project under **STEP – The Hindu Group**. The system leverages LLM-based evaluation and heuristic NLP pipelines to deliver real-time feedback across all four IELTS test modules.

---

## Problem Statement

IELTS candidates, especially self-learners, lack access to affordable, real-time, expert-level feedback on their Reading comprehension, Writing essays, Listening skills, and Speaking fluency. Traditional preparation requires expensive tutors or courses, and existing online tools often lack intelligent evaluation of free-form responses.

## Solution Approach

WordSmith AI addresses this gap by combining:
- **Gamified Vocabulary Training** — An arcade-style quiz game with streaks, combos, lives, and achievements to make vocabulary building engaging
- **AI-Powered IELTS Evaluation** — Automated grading of essays and spoken transcripts using the Mistral AI API with heuristic NLP fallbacks
- **RAG-Based Explanations** — AI-generated, evidence-based explanations for Reading comprehension answers
- **Browser-Native Speech Processing** — Web Speech API integration for real-time speech-to-text transcription in the Speaking module

---

## Key Features

| Module | Description | AI Integration |
|--------|-------------|----------------|
| 🎮 **Vocabulary Game** | Synonym, antonym & paraphrase quiz with combo multipliers, lives, freeze power-up, and achievement system | Question bank with adaptive difficulty |
| 📚 **Reading Lab** | Academic passage comprehension with AI explanations | RAG-powered answer explanation via Mistral |
| 🎧 **Listening Lab** | TTS-based audio playback with accent selection (US/UK/AU) and speed control | Web Speech API (SpeechSynthesis) |
| ✍️ **Writing Lab** | IELTS Task 2 essay grading on 4 official criteria | Mistral AI grader + heuristic NLP fallback |
| 🗣️ **Speaking Lab** | Cue Card response with real-time transcription | SpeechRecognition API + Mistral AI evaluation |

---

## AI Architecture

### System Architecture Diagram

```
┌────────────────────────────────────────────────────────────────────┐
│                        CLIENT (Browser)                            │
│  ┌─────────────────┐  ┌──────────────┐  ┌───────────────────────┐ │
│  │ Jinja2 Templates│  │  script.js   │  │  Web Speech API       │ │
│  │ (6 HTML files)  │  │  (1671 lines)│  │  • SpeechSynthesis    │ │
│  │                 │  │              │  │  • SpeechRecognition  │ │
│  └────────┬────────┘  └──────┬───────┘  └───────────┬───────────┘ │
│           │ Renders          │ fetch()               │ Browser    │
│           │                  │ JSON API              │ Native     │
└───────────┼──────────────────┼───────────────────────┼────────────┘
            │                  │                       │
            ▼                  ▼                       │
┌────────────────────────────────────────────────────────────────────┐
│                     SERVER (FastAPI + Uvicorn)                      │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  app.py — Route Controller (772 lines)                       │  │
│  │  • Authentication (register/login/logout/session)            │  │
│  │  • Page rendering (dashboard, leaderboard, game)             │  │
│  │  • REST API endpoints (questions, save-game, IELTS modules)  │  │
│  │  • Pydantic request/response validation                      │  │
│  └──────────────────────┬───────────────────────────────────────┘  │
│                         │                                          │
│  ┌──────────────────────▼───────────────────────────────────────┐  │
│  │  ai_service.py — AI Evaluation Engine (757 lines)            │  │
│  │  ┌────────────────────────────────────────────────────────┐  │  │
│  │  │ Mistral AI API Integration (mistral-small-latest)      │  │  │
│  │  │ • JSON mode structured output                          │  │  │
│  │  │ • 15-second timeout                                    │  │  │
│  │  │ • Markdown stripping for JSON responses                │  │  │
│  │  └────────────────┬───────────────────────────────────────┘  │  │
│  │                   │ Fallback on API failure                   │  │
│  │  ┌────────────────▼───────────────────────────────────────┐  │  │
│  │  │ Heuristic NLP Fallback Engine                          │  │  │
│  │  │ • Gibberish detection (English word ratio analysis)    │  │  │
│  │  │ • Type-Token Ratio vocabulary diversity scoring        │  │  │
│  │  │ • Discourse marker analysis for coherence              │  │  │
│  │  │ • Sentence complexity metrics (avg. length)            │  │  │
│  │  │ • Filler word detection and penalty system             │  │  │
│  │  │ • Topic relevance via keyword overlap                  │  │  │
│  │  │ • Repetition/nonsense speech detection                 │  │  │
│  │  │ • IELTS band rounding (nearest 0.5)                    │  │  │
│  │  └────────────────────────────────────────────────────────┘  │  │
│  └──────────────────────────────────────────────────────────────┘  │
│                                                                    │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  models.py — SQLAlchemy ORM (102 lines)                      │  │
│  │  • User (auth, game state)  • GameHistory (sessions)         │  │
│  │  • PlayerStats (aggregated) • Achievement (badges)           │  │
│  └──────────────────────┬───────────────────────────────────────┘  │
│                         │                                          │
│                         ▼                                          │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  SQLite Database (wordsmith.db)                               │  │
│  │  4 tables: users, game_history, player_stats, achievements   │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
            │
            ▼
┌────────────────────────────────────────────────────────────────────┐
│                   EXTERNAL SERVICES                                │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  Mistral AI API (api.mistral.ai/v1/chat/completions)         │  │
│  │  Model: mistral-small-latest                                  │  │
│  │  Features: JSON mode, structured prompts, IELTS examiner     │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────────────────────┘
```

### AI Pipeline Flow

```
User Input ──→ Validation ──→ AI Service Router ──→ ┌─ Mistral API (primary)
                                                     │    ↓ on failure
                                                     └─ Heuristic NLP (fallback)
                                                          ↓
                                                    Structured JSON Response
                                                          ↓
                                                    Frontend Rendering
```

### Evaluation Modules

| Module | AI Method | Criteria Evaluated | Fallback |
|--------|-----------|-------------------|----------|
| **Reading** | RAG-style explanation generation | Evidence extraction, distractor analysis | Keyword-matching heuristic |
| **Writing** | IELTS examiner prompt (JSON mode) | Task Response, Coherence, Lexical Resource, Grammar | Full heuristic NLP engine |
| **Speaking** | Metrics-enriched examiner prompt | Fluency, Lexical Resource, Grammar, Pronunciation | Transcript analysis engine |

---

## Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Backend** | Python 3.11+, FastAPI, Uvicorn | REST API server, session management |
| **Frontend** | HTML5, CSS3, Vanilla JavaScript | Single-page-style game interface |
| **Templates** | Jinja2 | Server-side HTML rendering |
| **Database** | SQLite + SQLAlchemy ORM | User data, game history, achievements |
| **AI/LLM** | Mistral AI API (`mistral-small-latest`) | Essay/speech grading, RAG explanations |
| **Speech** | Web Speech API (SpeechSynthesis + SpeechRecognition) | Browser-native TTS and STT |
| **Auth** | Werkzeug (PBKDF2 hashing), Starlette sessions | Password hashing, cookie sessions |
| **Validation** | Pydantic v2 | Request/response schema enforcement |

---

## Project Structure

```
wordsmith-ai/
├── app.py                  # FastAPI application — routes, auth, API endpoints
├── ai_service.py           # AI evaluation engine — Mistral integration + heuristic fallbacks
├── models.py               # SQLAlchemy ORM models — User, GameHistory, PlayerStats, Achievement
├── config.py               # Application configuration — DB URI, secret key
├── questions.json           # Vocabulary game question bank (151 questions, 3 difficulty tiers)
├── ielts_questions.json     # IELTS module content — Reading passages, Listening scripts, Writing/Speaking prompts
├── requirements.txt         # Python dependencies
├── setup_db.py              # Database initialization script with optional user creation
├── test_ai.py               # Integration test for all 3 AI endpoints
├── .env.example             # Environment variable template
├── .gitignore               # Git exclusion rules
├── LICENSE                  # MIT License
├── README.md                # This file
├── static/
│   ├── script.js            # Client-side game logic (1671 lines) — all 5 module controllers
│   └── style.css            # Application styling (37,740 bytes)
└── templates/
    ├── base.html             # Base layout — navbar, flash messages, font loading
    ├── index.html            # Main game interface — all 5 module screens
    ├── dashboard.html        # Player stats, achievements, game history
    ├── leaderboard.html      # Top scores, streaks, and accuracy rankings
    ├── login.html            # Authentication — login form
    └── register.html         # Authentication — registration form
```

---

## Setup & Installation

### Prerequisites
- Python 3.11 or higher
- pip (Python package manager)
- A Mistral AI API key ([get one here](https://console.mistral.ai)) — *optional, heuristic fallback works without it*

### Quick Start

```bash
# 1. Clone the repository
git clone https://github.com/pranavrajesh05/wordsmith-ai.git
cd wordsmith-ai

# 2. Create and activate virtual environment
python -m venv venv
source venv/bin/activate        # Linux/Mac
# venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment variables
cp .env.example .env
# Edit .env and add your MISTRAL_API_KEY (optional)

# 5. Initialize the database and create a test user
python setup_db.py --create-user testuser password123

# 6. Run the development server
python app.py
```

The application will be available at **http://127.0.0.1:5000**

### Environment Variables

| Variable | Required | Description |
|----------|----------|-------------|
| `SECRET_KEY` | Recommended | Session encryption key (defaults to dev key) |
| `MISTRAL_API_KEY` | Optional | Enables AI-powered grading; falls back to heuristics if absent |
| `DATABASE_URL` | Optional | Database connection string (defaults to SQLite) |

---

## API Documentation

FastAPI provides interactive API documentation automatically:
- **Swagger UI**: `http://127.0.0.1:5000/docs`
- **ReDoc**: `http://127.0.0.1:5000/redoc`

### Key Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/ielts/grade-writing` | Submit essay for AI grading on 4 IELTS criteria |
| `POST` | `/api/ielts/grade-speaking` | Submit speech transcript for AI evaluation |
| `POST` | `/api/ielts/explain-reading` | Get RAG-powered explanation for a reading question |
| `GET` | `/api/ielts/questions` | Fetch all IELTS module content |
| `POST` | `/api/save-game` | Save vocabulary game results and check achievements |
| `GET` | `/api/user-stats` | Retrieve cumulative player statistics |
| `GET` | `/health` | Health check with database connectivity verification |

---

## AI Engineering Details

### Prompt Engineering

The system employs structured, constraint-based prompts for each IELTS module:

- **Writing Grader**: Examiner persona prompt with explicit JSON schema, producing 4-criteria band scores with written feedback
- **Speaking Evaluator**: Metrics-enriched prompt that includes pre-computed transcript statistics (WPM, filler ratio, TTR, sentence complexity) to ground the AI's evaluation in measurable data and prevent hallucinated metrics
- **Reading Explainer**: RAG-style prompt that receives the full passage context and generates evidence-based explanations with distractor analysis

### Anti-Hallucination Mechanisms

1. **Pre-computed metrics injection** — Speaking prompts include real WPM, filler count, TTR, and keyword overlap calculated before the API call, so the AI cannot fabricate numbers
2. **Strict scoring rules** — Prompts contain explicit constraints (e.g., "NEVER give above 5.0 if fewer than 30 words")
3. **JSON mode** — Mistral's structured output mode reduces free-form hallucination
4. **Response validation** — Backend validates required fields exist in AI responses before returning
5. **Dual evaluation path** — Every AI endpoint has a complete heuristic fallback, ensuring the system never returns empty or nonsensical results

### Heuristic Fallback Engine

When the Mistral API is unavailable or fails, the system falls back to a comprehensive local NLP engine:

- **Gibberish Detection**: Checks if < 25% of words are recognizable English
- **Repetition Detection**: Identifies if a single word comprises > 40% of input
- **Vocabulary Analysis**: Type-Token Ratio (TTR) for lexical diversity scoring
- **Coherence Analysis**: Discourse marker counting and paragraph structure evaluation
- **Sentence Complexity**: Average sentence length as a proxy for grammatical range
- **Topic Relevance**: Keyword overlap between prompt/cue card and user response
- **Filler Analysis**: Detection and penalty calculation for 22+ filler/hesitation markers

---

## Future AI Enhancements

| Enhancement | Description | Relevance |
|-------------|-------------|-----------|
| **RAG with Vector Store** | Index IELTS reading passages in a vector database for semantic search-based explanations | Improves Reading module explanation quality |
| **Adaptive Difficulty System** | Track user performance history to dynamically select question difficulty | Leverages existing GameHistory data |
| **Long-term Learner Profiling** | Build persistent learner models tracking vocabulary gaps and weak IELTS criteria | Extends PlayerStats model |
| **Multi-model Evaluation Pipeline** | Compare evaluations from multiple LLMs for consensus-based scoring | Reduces single-model bias |
| **Analytics Dashboard** | Visualize performance trends, vocabulary growth, and band score progression over time | Builds on existing dashboard infrastructure |
| **Agentic Coaching Workflow** | Multi-step AI tutor that asks follow-up questions and provides iterative feedback | Natural extension of current single-turn evaluation |
| **Audio-based Pronunciation Scoring** | Process actual audio files instead of text transcripts for pronunciation assessment | Addresses current text-only limitation |

---

## Acknowledgements

- Built as part of an internship under **STEP – The Hindu Group**
- AI evaluation powered by [Mistral AI](https://mistral.ai/)
- Speech processing via the [Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API)

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

<p align="center">
  <strong>Built by <a href="https://github.com/pranavrajesh05">Pranav Rajeshkumar</a></strong>
</p>
