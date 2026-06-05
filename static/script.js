/*
 * WordSmith — Game Logic (Full-Stack Edition)
 * Handles questions, scoring, streaks, levels, lives,
 * timer, freeze boost, revive, screen switching,
 * and saving game results to the backend.
 */

// ── State Variables ──────────────────────────────────────────────
let allQuestions = [];       // All questions loaded from the server
let usedQuestions = [];      // Track used question indices to avoid repeats
let gameQuestions = [];      // Questions for the current level
let currentIndex = 0;        // Index within the current level deck

let score = 0;
let streak = 0;
let bestStreak = 0;
let correctCount = 0;
let wrongCount = 0;
let level = 1;
let lives = 3;

let timeLeft = 15;
let timerInterval = null;
let isAnswered = false;      // Prevents double-clicking

let reviveUsed = false;      // One-time revive flag
let freezeUsed = false;      // One-time freeze flag
let freezeActive = false;    // Is timer currently frozen?
let freezeTimeout = null;    // Timeout ID for ending freeze

// Persistent data (now loaded from server instead of localStorage)
let highScore = 0;
let bestStreakAll = 0;

// Constants
const QUESTIONS_PER_LEVEL = 5;
const MAX_LIVES = 3;
const FREEZE_DURATION = 5;   // seconds

// ── DOM Elements ─────────────────────────────────────────────────
const startScreen    = document.getElementById("start-screen");
const gameScreen     = document.getElementById("game-screen");
const reviveScreen   = document.getElementById("revive-screen");
const gameoverScreen = document.getElementById("gameover-screen");

const scoreEl    = document.getElementById("score");
const highScoreEl = document.getElementById("high-score");
const levelEl    = document.getElementById("level");
const timerEl    = document.getElementById("timer");
const livesEl    = document.getElementById("lives");
const progressBar = document.getElementById("progress-bar");
const freezeBtn  = document.getElementById("freeze-btn");
const streakDisplayEl = document.getElementById("streak-display");
const comboMultiplierEl = document.getElementById("combo-multiplier");

const typeBadge  = document.getElementById("question-type-badge");
const promptEl   = document.getElementById("question-prompt");
const wordEl     = document.getElementById("question-word");
const optionsBox = document.getElementById("options-container");
const feedbackEl = document.getElementById("feedback");

const finalScoreEl   = document.getElementById("final-score");
const finalRankEl    = document.getElementById("final-rank");
const finalHighScoreEl = document.getElementById("final-high-score");
const finalStreakEl  = document.getElementById("final-best-streak");
const finalLevelEl   = document.getElementById("final-level");
const finalAccuracyEl = document.getElementById("final-accuracy");
const motivationalEl = document.getElementById("motivational-message");
const highScoreBannerEl = document.getElementById("high-score-banner");
const highScoreTextEl = document.getElementById("high-score-text");
const newAchievementsEl = document.getElementById("new-achievements");

const startPersonalBestEl = document.getElementById("start-personal-best");
const pbHighScoreEl = document.getElementById("pb-high-score");
const pbBestStreakEl = document.getElementById("pb-best-streak");

// IELTS Screens & Elements
const readingScreen  = document.getElementById("reading-screen");
const listeningScreen = document.getElementById("listening-screen");
const writingScreen  = document.getElementById("writing-screen");
const speakingScreen = document.getElementById("speaking-screen");

// ── Screen Helpers ───────────────────────────────────────────────

function showScreen(screen) {
  startScreen.classList.remove("active");
  gameScreen.classList.remove("active");
  reviveScreen.classList.remove("active");
  gameoverScreen.classList.remove("active");
  if (readingScreen) readingScreen.classList.remove("active");
  if (listeningScreen) listeningScreen.classList.remove("active");
  if (writingScreen) writingScreen.classList.remove("active");
  if (speakingScreen) speakingScreen.classList.remove("active");
  
  screen.classList.add("active");
}

// ── Server Data Management ───────────────────────────────────────

async function loadPersistentData() {
  /**
   * Load the user's stats from the server (replaces localStorage).
   */
  try {
    let response = await fetch("/api/user-stats");
    let data = await response.json();
    highScore = data.highest_score || 0;
    bestStreakAll = data.best_streak || 0;
  } catch (error) {
    console.error("Could not load user stats:", error);
    highScore = 0;
    bestStreakAll = 0;
  }
}

async function saveGameToServer() {
  /**
   * Send the completed game data to the backend.
   * Returns the server response with updated stats and new achievements.
   */
  try {
    let response = await fetch("/api/save-game", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        score: score,
        level_reached: level,
        best_streak: bestStreak,
        correct_count: correctCount,
        wrong_count: wrongCount
      })
    });

    let result = await response.json();
    return result;
  } catch (error) {
    console.error("Could not save game:", error);
    return null;
  }
}

function updateHighScore(newScore) {
  if (newScore > highScore) {
    highScore = newScore;
    return true; // Indicates new high score
  }
  return false;
}

function updateBestStreak(newStreak) {
  if (newStreak > bestStreakAll) {
    bestStreakAll = newStreak;
  }
}

// ── Rank System ──────────────────────────────────────────────────

function getRankByScore(finalScore) {
  if (finalScore >= 300) return "🎓 Language Expert";
  if (finalScore >= 250) return "⚡ IELTS Challenger";
  if (finalScore >= 180) return "🏅 Paraphrase Master";
  if (finalScore >= 120) return "🔍 Vocabulary Hunter";
  if (finalScore >= 50) return "🌱 Word Explorer";
  return "👋 Beginner";
}

// ── Combo Multiplier ─────────────────────────────────────────────

function getComboMultiplier(currentStreak) {
  if (currentStreak >= 5) return 2.0;
  if (currentStreak >= 3) return 1.5;
  return 1.0;
}

function updateComboDisplay() {
  let multiplier = getComboMultiplier(streak);
  if (multiplier > 1.0) {
    comboMultiplierEl.textContent = "🔥 ×" + multiplier.toFixed(1);
    comboMultiplierEl.style.display = "inline";
  } else {
    comboMultiplierEl.style.display = "none";
  }
}

// ── Motivational Messages ────────────────────────────────────────

function generateMotivationalMessage() {
  let accuracy = correctCount + wrongCount > 0 
    ? Math.round((correctCount / (correctCount + wrongCount)) * 100)
    : 0;

  // If new high score
  if (score > highScore) {
    return "💪 Incredible! Breaking your records!";
  }

  // Almost beat high score
  let pointsFromHighScore = highScore - score;
  if (pointsFromHighScore > 0 && pointsFromHighScore <= 25) {
    return "So close! Only " + pointsFromHighScore + " points from your high score.";
  }

  // Streak near best
  if (streak >= bestStreakAll - 1 && streak > 0) {
    return "🔥 Amazing streak! You're almost at your record!";
  }

  // Good accuracy
  if (accuracy >= 85) {
    return "Excellent accuracy! Try for a higher level next time.";
  }

  // Decent run
  if (accuracy >= 70) {
    return "Great run! You're improving steadily.";
  }

  // Encouraging
  if (level >= 3) {
    return "Solid attempt at Level " + level + "! Keep pushing harder!";
  }

  // Default motivation
  return "Nice effort! Play again and beat your score!";
}

// ── Shuffle Helper ───────────────────────────────────────────────

function shuffle(array) {
  for (let i = array.length - 1; i > 0; i--) {
    let j = Math.floor(Math.random() * (i + 1));
    [array[i], array[j]] = [array[j], array[i]];
  }
  return array;
}

// ── Fetch Questions from Server ──────────────────────────────────

async function fetchQuestions() {
  let response = await fetch("/api/questions");
  allQuestions = await response.json();
}

// ── Get Timer Duration Based on Level ────────────────────────────

function getTimerDuration() {
  if (level <= 1) return 15;   // Easy
  if (level === 2) return 12;  // Medium
  return 8;                    // Hard
}

// ── Get Difficulty Based on Level ────────────────────────────────

function getDifficulty() {
  if (level <= 1) return "easy";
  if (level === 2) return "medium";
  return "hard";
}

// ── Build a Game Deck (no repeats) ───────────────────────────────

function buildDeck() {
  let difficulty = getDifficulty();

  // Filter by difficulty, then remove already-used questions
  let pool = allQuestions.filter(function (q, index) {
    return q.difficulty === difficulty && usedQuestions.indexOf(index) === -1;
  });

  // Fallback: if not enough unused questions, allow all of that difficulty
  if (pool.length < QUESTIONS_PER_LEVEL) {
    pool = allQuestions.filter(function (q) {
      return q.difficulty === difficulty;
    });
  }

  // Final fallback: if still too few, use everything
  if (pool.length < QUESTIONS_PER_LEVEL) {
    pool = allQuestions.slice();
  }

  shuffle(pool);
  let deck = pool.slice(0, QUESTIONS_PER_LEVEL);

  // Mark these questions as used
  deck.forEach(function (q) {
    let idx = allQuestions.indexOf(q);
    if (idx !== -1 && usedQuestions.indexOf(idx) === -1) {
      usedQuestions.push(idx);
    }
  });

  return deck;
}

// ── Render Lives ─────────────────────────────────────────────────

function renderLives() {
  let hearts = "";
  for (let i = 0; i < lives; i++) {
    hearts += "❤️ ";
  }
  // Show empty hearts for lost lives
  for (let i = lives; i < MAX_LIVES; i++) {
    hearts += "🖤 ";
  }
  livesEl.textContent = hearts.trim();
}

// ── Start / Restart Game ─────────────────────────────────────────

async function startGame() {
  // Load persistent data from server
  await loadPersistentData();

  if (allQuestions.length === 0) {
    await fetchQuestions();
  }

  // Reset all state
  score = 0;
  streak = 0;
  bestStreak = 0;
  correctCount = 0;
  wrongCount = 0;
  level = 1;
  lives = MAX_LIVES;
  currentIndex = 0;
  reviveUsed = false;
  freezeUsed = false;
  freezeActive = false;
  usedQuestions = [];
  gameQuestions = [];
  stopsLeft = 1;

  // Reset freeze button
  freezeBtn.disabled = false;
  freezeBtn.classList.remove("active");

  // Build first deck
  gameQuestions = buildDeck();

  // Update UI and go
  updateStats();
  renderLives();
  updateComboDisplay();
  updateStopButtonState();
  showScreen(gameScreen);
  showQuestion();
}

// ── Show a Question ──────────────────────────────────────────────

function showQuestion() {
  isAnswered = false;
  feedbackEl.textContent = "";
  feedbackEl.className = "feedback";

  let q = gameQuestions[currentIndex];

  // Badge
  typeBadge.textContent = q.type;

  // Prompt text
  if (q.type === "synonym") {
    promptEl.textContent = "Choose the synonym of:";
  } else if (q.type === "antonym") {
    promptEl.textContent = "Choose the antonym of:";
  } else {
    promptEl.textContent = "Choose the closest meaning:";
  }

  // Question word / sentence
  wordEl.textContent = '"' + q.question + '"';
  wordEl.style.fontSize = q.type === "paraphrase" ? "1.1rem" : "";

  // Build shuffled option buttons
  let shuffledOptions = shuffle(q.options.slice());
  optionsBox.innerHTML = "";

  shuffledOptions.forEach(function (option) {
    let btn = document.createElement("button");
    btn.className = "option-btn";
    btn.textContent = option;
    btn.onclick = function () {
      checkAnswer(option, q.answer, btn);
    };
    optionsBox.appendChild(btn);
  });

  // Progress bar — based on total questions answered
  let totalAnswered = correctCount + wrongCount;
  let percent = Math.min((totalAnswered / 15) * 100, 100);
  progressBar.style.width = percent + "%";

  // Start the timer
  startTimer();
}

// ── Check Answer ─────────────────────────────────────────────────

function checkAnswer(selected, correct, clickedBtn) {
  if (isAnswered) return;
  isAnswered = true;
  stopTimer();

  // Disable all buttons and highlight correct
  let allBtns = optionsBox.querySelectorAll(".option-btn");
  allBtns.forEach(function (btn) {
    btn.disabled = true;
    if (btn.textContent === correct) {
      btn.classList.add("correct");
    }
  });

  if (selected === correct) {
    // ── Correct ──
    clickedBtn.classList.add("correct");
    streak += 1;
    correctCount += 1;
    if (streak > bestStreak) bestStreak = streak;

    // Calculate points with multiplier
    let basePoints = 10;
    let multiplier = getComboMultiplier(streak);
    let points = Math.round(basePoints * multiplier);

    // Streak bonus milestones
    let bonusText = "";
    if (streak === 5) {
      points += 20;
      bonusText = " 🔥 +20 bonus!";
    } else if (streak === 3) {
      points += 10;
      bonusText = " 🔥 +10 bonus!";
    }

    score += points;
    feedbackEl.textContent = "✓ Correct! +" + points + " pts" + bonusText;
    feedbackEl.className = bonusText ? "feedback bonus" : "feedback correct";
  } else {
    // ── Wrong ──
    clickedBtn.classList.add("wrong");
    streak = 0;
    wrongCount += 1;
    loseLife();

    feedbackEl.textContent = "✗ Wrong — Answer: " + correct;
    feedbackEl.className = "feedback wrong";
  }

  updateStats();

  // If lives are gone, don't auto-advance (loseLife handles it)
  if (lives > 0) {
    setTimeout(nextQuestion, 1200);
  }
}

// ── Lose a Life ──────────────────────────────────────────────────

function loseLife() {
  lives -= 1;
  if (lives < 0) lives = 0;
  renderLives();

  if (lives === 0) {
    // Delay to let the player see the feedback
    setTimeout(function () {
      if (!reviveUsed) {
        showScreen(reviveScreen);
      } else {
        endGame();
      }
    }, 1000);
  }
}

// ── Revive (one-time) ────────────────────────────────────────────

function useRevive() {
  reviveUsed = true;
  lives = 1;
  renderLives();
  showScreen(gameScreen);
  nextQuestion();
}

// ── Next Question ────────────────────────────────────────────────

function nextQuestion() {
  currentIndex += 1;

  // Finished this level's deck?
  if (currentIndex >= gameQuestions.length) {
    currentIndex = 0;
    level += 1;

    // Build new deck for the next level
    gameQuestions = buildDeck();
  }

  showQuestion();
}

// ── Timer ────────────────────────────────────────────────────────

function startTimer() {
  // Clear any leftover interval
  stopTimer();

  timeLeft = getTimerDuration();
  timerEl.textContent = timeLeft;
  timerEl.classList.remove("timer-warning");

  timerInterval = setInterval(function () {
    // If freeze is active, skip the countdown
    if (freezeActive) return;

    timeLeft -= 1;
    timerEl.textContent = timeLeft;

    if (timeLeft <= 5) {
      timerEl.classList.add("timer-warning");
    }

    if (timeLeft <= 0) {
      stopTimer();
      handleTimeout();
    }
  }, 1000);
}

function stopTimer() {
  clearInterval(timerInterval);
  timerInterval = null;

  // Also clear any active freeze
  if (freezeTimeout) {
    clearTimeout(freezeTimeout);
    freezeTimeout = null;
  }
  freezeActive = false;
  freezeBtn.classList.remove("active");
}

function handleTimeout() {
  if (isAnswered) return;
  isAnswered = true;

  let q = gameQuestions[currentIndex];

  // Highlight correct answer and disable all
  let allBtns = optionsBox.querySelectorAll(".option-btn");
  allBtns.forEach(function (btn) {
    btn.disabled = true;
    if (btn.textContent === q.answer) {
      btn.classList.add("correct");
    }
  });

  streak = 0;
  wrongCount += 1;
  loseLife();

  feedbackEl.textContent = "⏰ Time's up! Answer: " + q.answer;
  feedbackEl.className = "feedback wrong";

  updateStats();

  if (lives > 0) {
    setTimeout(nextQuestion, 1200);
  }
}

// ── Freeze Boost (one-time) ──────────────────────────────────────

function useFreeze() {
  if (freezeUsed || isAnswered) return;

  freezeUsed = true;
  freezeActive = true;
  freezeBtn.disabled = true;
  freezeBtn.classList.add("active");

  // Resume timer after FREEZE_DURATION seconds
  freezeTimeout = setTimeout(function () {
    freezeActive = false;
    freezeBtn.classList.remove("active");
    freezeTimeout = null;
  }, FREEZE_DURATION * 1000);
}

// ── Update Stat Displays ─────────────────────────────────────────

function updateStats() {
  scoreEl.textContent = score;
  highScoreEl.textContent = highScore;
  levelEl.textContent = level;
  
  // Update streak display
  streakDisplayEl.querySelector(".current-streak").textContent = "🔥 " + streak;
  updateComboDisplay();
}

// ── End Game ─────────────────────────────────────────────────────

async function endGame() {
  stopTimer();

  // Update local high score display
  let isNewHighScore = updateHighScore(score);
  
  // Update local best streak
  updateBestStreak(bestStreak);

  // Calculate accuracy
  let totalAnswered = correctCount + wrongCount;
  let accuracy = totalAnswered > 0 ? Math.round((correctCount / totalAnswered) * 100) : 0;

  // Display final stats
  finalScoreEl.textContent = score;
  finalRankEl.textContent = getRankByScore(score);
  finalHighScoreEl.textContent = highScore;
  finalStreakEl.textContent = bestStreakAll;
  finalLevelEl.textContent = level;
  finalAccuracyEl.textContent = accuracy + "%";

  // Show high score banner if new
  if (isNewHighScore) {
    highScoreBannerEl.style.display = "flex";
    highScoreTextEl.textContent = "✨ New High Score!";
  } else {
    highScoreBannerEl.style.display = "none";
  }

  // Show motivational message
  motivationalEl.textContent = generateMotivationalMessage();

  // Pick icon based on performance
  let icon = document.getElementById("gameover-icon");
  if (score >= 150) {
    icon.textContent = "🏆";
  } else if (score >= 80) {
    icon.textContent = "⭐";
  } else {
    icon.textContent = "💪";
  }

  // ── Save game to server ──
  let serverResult = await saveGameToServer();

  // Show newly unlocked achievements
  if (serverResult && serverResult.new_achievements && serverResult.new_achievements.length > 0) {
    displayNewAchievements(serverResult.new_achievements);
  } else {
    newAchievementsEl.style.display = "none";
  }

  // Update displayed stats from server response
  if (serverResult) {
    finalHighScoreEl.textContent = serverResult.highest_score;
    finalStreakEl.textContent = serverResult.best_streak;
    highScore = serverResult.highest_score;
    bestStreakAll = serverResult.best_streak;
  }

  showScreen(gameoverScreen);
}

// ── Display New Achievements ─────────────────────────────────────

function displayNewAchievements(achievements) {
  /**
   * Show a list of newly unlocked achievements on the game over screen.
   */
  newAchievementsEl.innerHTML = "";
  newAchievementsEl.style.display = "block";

  let heading = document.createElement("p");
  heading.className = "new-ach-heading";
  heading.textContent = "🏅 Achievements Unlocked!";
  newAchievementsEl.appendChild(heading);

  achievements.forEach(function (name) {
    let badge = document.createElement("span");
    badge.className = "new-ach-badge";
    badge.textContent = name;
    newAchievementsEl.appendChild(badge);
  });
}

// ── Resume & Pause Functionality ──────────────────────────────────
let stopsLeft = 1;

function updateStopButtonState() {
  let stopBtn = document.getElementById("stop-btn");
  if (stopBtn) {
    if (stopsLeft > 0) {
      stopBtn.style.display = "inline-block";
    } else {
      stopBtn.style.display = "none";
    }
  }
}

async function checkSavedGame() {
  try {
    let response = await fetch("/api/has-saved-game");
    let data = await response.json();
    let resumeBtn = document.getElementById("resume-btn");
    if (resumeBtn) {
      if (data.has_saved_game) {
        resumeBtn.style.display = "inline-block";
      } else {
        resumeBtn.style.display = "none";
      }
    }
  } catch (error) {
    console.error("Error checking saved game:", error);
  }
}

async function resumeGameFlow() {
  try {
    let response = await fetch("/api/resume-game", { method: "POST" });
    if (response.status === 404) {
      alert("No saved game found!");
      return;
    }
    let data = await response.json();
    if (data.status === "resumed") {
      let state = data.state;
      
      score = state.score;
      streak = state.streak;
      bestStreak = state.bestStreak;
      correctCount = state.correctCount;
      wrongCount = state.wrongCount;
      level = state.level;
      lives = state.lives;
      currentIndex = state.currentIndex;
      reviveUsed = state.reviveUsed;
      freezeUsed = state.freezeUsed;
      usedQuestions = state.usedQuestions || [];
      gameQuestions = state.gameQuestions || [];
      stopsLeft = state.stopsLeft !== undefined ? state.stopsLeft : 0;

      if (allQuestions.length === 0) {
        await fetchQuestions();
      }

      if (!gameQuestions || gameQuestions.length === 0) {
        gameQuestions = buildDeck();
        currentIndex = 0;
      }

      freezeBtn.disabled = freezeUsed;
      freezeBtn.classList.remove("active");

      updateStats();
      renderLives();
      updateComboDisplay();
      updateStopButtonState();
      showScreen(gameScreen);
      showQuestion();
    }
  } catch (error) {
    console.error("Error resuming game:", error);
  }
}

async function pauseGameAndExit() {
  if (stopsLeft <= 0) return;
  
  stopsLeft = 0;
  stopTimer();
  
  let state = {
    score: score,
    streak: streak,
    bestStreak: bestStreak,
    correctCount: correctCount,
    wrongCount: wrongCount,
    level: level,
    lives: lives,
    currentIndex: currentIndex,
    reviveUsed: reviveUsed,
    freezeUsed: freezeUsed,
    usedQuestions: usedQuestions,
    gameQuestions: gameQuestions,
    stopsLeft: 0
  };

  try {
    let response = await fetch("/api/pause-game", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(state)
    });
    
    if (response.ok) {
      showScreen(startScreen);
      await initPage();
    } else {
      console.error("Failed to pause game:", response.statusText);
    }
  } catch (error) {
    console.error("Error pausing game:", error);
  }
}

async function handleNavigation(event) {
  if (gameScreen.classList.contains("active") && lives > 0 && stopsLeft > 0) {
    event.preventDefault();
    let targetUrl = event.currentTarget.href;
    
    stopTimer();
    stopsLeft = 0;
    let state = {
      score: score,
      streak: streak,
      bestStreak: bestStreak,
      correctCount: correctCount,
      wrongCount: wrongCount,
      level: level,
      lives: lives,
      currentIndex: currentIndex,
      reviveUsed: reviveUsed,
      freezeUsed: freezeUsed,
      usedQuestions: usedQuestions,
      gameQuestions: gameQuestions,
      stopsLeft: 0
    };
    
    try {
      await fetch("/api/pause-game", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(state)
      });
    } catch (e) {
      console.error("Error pausing game during navigation:", e);
    }
    
    window.location.href = targetUrl;
  }
}

window.addEventListener("beforeunload", function (event) {
  if (gameScreen.classList.contains("active") && lives > 0 && stopsLeft > 0) {
    stopsLeft = 0;
    let state = {
      score: score,
      streak: streak,
      bestStreak: bestStreak,
      correctCount: correctCount,
      wrongCount: wrongCount,
      level: level,
      lives: lives,
      currentIndex: currentIndex,
      reviveUsed: reviveUsed,
      freezeUsed: freezeUsed,
      usedQuestions: usedQuestions,
      gameQuestions: gameQuestions,
      stopsLeft: 0
    };
    const blob = new Blob([JSON.stringify(state)], { type: 'application/json' });
    navigator.sendBeacon("/api/pause-game", blob);
  }
});

// ── IELTS AI PREPARATION MODULES ──────────────────────────────────
let ieltsData = null;
let currentMode = "vocabulary";

// Reading State
let readingPassageIndex = 0;
let readingQuestionIndex = 0;
let readingScore = 0;
let readingSelectedOption = null;

// Listening State
let listeningPassageIndex = 0;
let listeningQuestionIndex = 0;
let listeningScore = 0;
let listeningSelectedOption = null;
let speakingDurationInterval = null;
let speakingDurationSec = 0;
let recognition = null;
let isRecording = false;

// 1. Hub Selection Action
function selectHubMode(mode) {
  currentMode = mode;
  if (mode === "vocabulary") {
    startGame();
  } else if (mode === "reading") {
    startReadingLab();
  } else if (mode === "listening") {
    startListeningLab();
  } else if (mode === "writing") {
    startWritingLab();
  } else if (mode === "speaking") {
    startSpeakingLab();
  }
}

function exitToHub() {
  // Reset any active states
  stopTimer();
  stopListeningAudio();
  stopSpeakingRecording();
  
  currentMode = "vocabulary";
  showScreen(startScreen);
  
  // Re-display personal bests if they exist
  if (highScore > 0 || bestStreakAll > 0) {
    startPersonalBestEl.style.display = "block";
    pbHighScoreEl.textContent = highScore;
    pbBestStreakEl.textContent = bestStreakAll;
  }
}

// Fetch IELTS questions helper
async function fetchIELTSQuestions() {
  if (ieltsData) return;
  try {
    let response = await fetch("/api/ielts/questions");
    ieltsData = await response.json();
  } catch (e) {
    console.error("Error loading IELTS questions:", e);
    // Mock backup local structure to make it completely robust
    ieltsData = {
      reading: [{
        title: "Default Reading Passage",
        passage: "Telemedicine is a valuable tool in modern healthcare, connecting patients in rural areas with medical centers...",
        questions: [{
          question: "What is telemedicine?",
          options: ["A tool for farming", "A video consultation system", "A transport vehicle", "None of the above"],
          answer: "A video consultation system"
        }]
      }],
      listening: [{
        title: "Admissions Interview",
        script: "Master programs require a band score of 6.5 minimum, with no band below 6.0.",
        questions: [{
          question: "What is the minimum IELTS band score required?",
          options: ["Band 5.5", "Band 6.0", "Band 6.5", "Band 7.0"],
          answer: "Band 6.5"
        }]
      }],
      writing: [{
        prompt: "To what extent do you agree that artificial intelligence will replace humans in most professional jobs?"
      }],
      speaking: [{
        topic: "Describe a book you read recently.",
        cue_card: "Describe a book you read recently.\n- What book it was\n- Why you read it\n- Explain why it was useful."
      }]
    };
  }
}

// ── 2. READING LAB CONTROLLER ──
async function startReadingLab() {
  showScreen(readingScreen);
  await fetchIELTSQuestions();
  
  readingPassageIndex = Math.floor(Math.random() * ieltsData.reading.length);
  readingQuestionIndex = 0;
  readingScore = 0;
  readingSelectedOption = null;
  
  loadReadingPassage();
}

function loadReadingPassage() {
  let passage = ieltsData.reading[readingPassageIndex];
  document.getElementById("reading-passage-title").innerText = passage.title;
  document.getElementById("reading-passage-text").innerText = passage.passage;
  
  loadReadingQuestion();
}

function loadReadingQuestion() {
  let passage = ieltsData.reading[readingPassageIndex];
  let question = passage.questions[readingQuestionIndex];
  
  document.getElementById("reading-q-num").innerText = readingQuestionIndex + 1;
  document.getElementById("reading-q-total").innerText = passage.questions.length;
  document.getElementById("reading-score-tracker").innerText = `Score: ${readingScore}/${readingQuestionIndex}`;
  
  document.getElementById("reading-question-text").innerText = question.question;
  
  let optionsContainer = document.getElementById("reading-options-container");
  optionsContainer.innerHTML = "";
  readingSelectedOption = null;
  
  // Hide actions and feedback
  document.getElementById("reading-submit-btn").disabled = true;
  document.getElementById("reading-submit-btn").style.display = "block";
  document.getElementById("reading-ai-btn").style.display = "none";
  document.getElementById("reading-next-btn").style.display = "none";
  document.getElementById("reading-ai-box").style.display = "none";
  document.getElementById("reading-feedback").innerText = "";
  
  question.options.forEach((opt, idx) => {
    let btn = document.createElement("button");
    btn.className = "option-btn";
    btn.innerText = opt;
    btn.onclick = () => selectReadingOption(btn, opt);
    optionsContainer.appendChild(btn);
  });
}

function selectReadingOption(button, opt) {
  // Clear other selections
  let btns = document.querySelectorAll("#reading-options-container .option-btn");
  btns.forEach(b => b.classList.remove("correct"));
  button.classList.add("correct");
  
  readingSelectedOption = opt;
  document.getElementById("reading-submit-btn").disabled = false;
}

async function submitReadingAnswer() {
  let passage = ieltsData.reading[readingPassageIndex];
  let question = passage.questions[readingQuestionIndex];
  
  let btns = document.querySelectorAll("#reading-options-container .option-btn");
  btns.forEach(btn => {
    btn.disabled = true;
    if (btn.innerText === question.answer) {
      btn.classList.add("correct");
    } else if (btn.innerText === readingSelectedOption && readingSelectedOption !== question.answer) {
      btn.classList.add("wrong");
    }
  });
  
  let isCorrect = (readingSelectedOption === question.answer);
  if (isCorrect) {
    readingScore++;
    document.getElementById("reading-feedback").className = "feedback correct";
    document.getElementById("reading-feedback").innerText = "Correct answer!";
  } else {
    document.getElementById("reading-feedback").className = "feedback wrong";
    document.getElementById("reading-feedback").innerText = `Incorrect. Correct: ${question.answer}`;
  }
  
  document.getElementById("reading-score-tracker").innerText = `Score: ${readingScore}/${readingQuestionIndex + 1}`;
  document.getElementById("reading-submit-btn").style.display = "none";
  document.getElementById("reading-ai-btn").style.display = "block";
  document.getElementById("reading-next-btn").style.display = "block";
}

async function askReadingAI() {
  let passage = ieltsData.reading[readingPassageIndex];
  let question = passage.questions[readingQuestionIndex];
  
  document.getElementById("reading-ai-btn").disabled = true;
  document.getElementById("reading-ai-btn").innerText = "Thinking...";
  
  try {
    let response = await fetch("/api/ielts/explain-reading", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        passage: passage.passage,
        question: question.question,
        options: question.options,
        correct_answer: question.answer,
        user_answer: readingSelectedOption
      })
    });
    
    let result = await response.json();
    
    document.getElementById("reading-ai-ref").innerText = result.text_reference;
    document.getElementById("reading-ai-explanation").innerText = result.correct_explanation;
    
    let listFeedback = document.getElementById("reading-ai-options-feedback");
    listFeedback.innerHTML = "<strong>Option analysis:</strong><br/>";
    for (let opt in result.distractor_explanations) {
      listFeedback.innerHTML += `• <em>${opt}</em>: ${result.distractor_explanations[opt]}<br/>`;
    }
    
    document.getElementById("reading-ai-box").style.display = "block";
  } catch (e) {
    console.error("AI Error:", e);
  } finally {
    document.getElementById("reading-ai-btn").disabled = false;
    document.getElementById("reading-ai-btn").innerText = "💡 Ask AI Tutor";
  }
}

function nextReadingQuestion() {
  let passage = ieltsData.reading[readingPassageIndex];
  readingQuestionIndex++;
  
  if (readingQuestionIndex < passage.questions.length) {
    loadReadingQuestion();
  } else {
    // Official IELTS Academic Reading band conversion
    // Maps percentage correct to approximate band score
    let pct = readingScore / passage.questions.length;
    let band;
    if (pct >= 1.0)       band = 8.0;   // Perfect score on sample
    else if (pct >= 0.85) band = 7.5;
    else if (pct >= 0.75) band = 7.0;
    else if (pct >= 0.65) band = 6.5;
    else if (pct >= 0.55) band = 6.0;
    else if (pct >= 0.45) band = 5.5;
    else if (pct >= 0.35) band = 5.0;
    else if (pct >= 0.25) band = 4.5;
    else if (pct >= 0.15) band = 4.0;
    else if (pct > 0)     band = 3.5;
    else                  band = 2.5;   // Zero correct
    
    let details = JSON.stringify({
      correct: readingScore,
      total: passage.questions.length,
      passageTitle: passage.title
    });
    
    alert(`Reading lab completed! You scored ${readingScore} out of ${passage.questions.length} questions. Estimated Band: ${band.toFixed(1)}`);
    
    fetch("/api/ielts/save-result", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        mode: "reading",
        score: band,
        details: details
      })
    }).then(() => {
      exitToHub();
    });
  }
}


// ── 3. LISTENING LAB CONTROLLER ──
async function startListeningLab() {
  showScreen(listeningScreen);
  await fetchIELTSQuestions();
  
  listeningPassageIndex = Math.floor(Math.random() * ieltsData.listening.length);
  listeningQuestionIndex = 0;
  listeningScore = 0;
  listeningSelectedOption = null;
  
  loadListeningQuestion();
}

function playListeningAudio() {
  stopListeningAudio();
  
  let passage = ieltsData.listening[listeningPassageIndex];
  let utterance = new SpeechSynthesisUtterance(passage.script);
  
  let lang = "en-GB";
  let voiceSelect = document.getElementById("listening-voice-select").value;
  if (voiceSelect === "us") lang = "en-US";
  if (voiceSelect === "au") lang = "en-AU";
  utterance.lang = lang;
  
  let speed = parseFloat(document.getElementById("listening-speed").value);
  utterance.rate = speed;
  
  let voices = window.speechSynthesis.getVoices();
  let matchingVoice = voices.find(v => v.lang.startsWith(lang));
  if (matchingVoice) utterance.voice = matchingVoice;
  
  document.getElementById("audio-playing-indicator").style.display = "flex";
  
  utterance.onend = () => {
    document.getElementById("audio-playing-indicator").style.display = "none";
  };
  
  window.speechSynthesis.speak(utterance);
}

function stopListeningAudio() {
  window.speechSynthesis.cancel();
  if (document.getElementById("audio-playing-indicator")) {
    document.getElementById("audio-playing-indicator").style.display = "none";
  }
}

function loadListeningQuestion() {
  let passage = ieltsData.listening[listeningPassageIndex];
  let question = passage.questions[listeningQuestionIndex];
  
  document.getElementById("listening-q-num").innerText = listeningQuestionIndex + 1;
  document.getElementById("listening-q-total").innerText = passage.questions.length;
  document.getElementById("listening-score-tracker").innerText = `Score: ${listeningScore}/${listeningQuestionIndex}`;
  
  document.getElementById("listening-question-text").innerText = question.question;
  
  let optionsContainer = document.getElementById("listening-options-container");
  optionsContainer.innerHTML = "";
  listeningSelectedOption = null;
  
  document.getElementById("listening-submit-btn").disabled = true;
  document.getElementById("listening-submit-btn").style.display = "block";
  document.getElementById("listening-analyst-btn").style.display = "none";
  document.getElementById("listening-next-btn").style.display = "none";
  document.getElementById("listening-script-box").style.display = "none";
  document.getElementById("listening-feedback").innerText = "";
  
  question.options.forEach((opt, idx) => {
    let btn = document.createElement("button");
    btn.className = "option-btn";
    btn.innerText = opt;
    btn.onclick = () => selectListeningOption(btn, opt);
    optionsContainer.appendChild(btn);
  });
}

function selectListeningOption(button, opt) {
  let btns = document.querySelectorAll("#listening-options-container .option-btn");
  btns.forEach(b => b.classList.remove("correct"));
  button.classList.add("correct");
  
  listeningSelectedOption = opt;
  document.getElementById("listening-submit-btn").disabled = false;
}

function submitListeningAnswer() {
  let passage = ieltsData.listening[listeningPassageIndex];
  let question = passage.questions[listeningQuestionIndex];
  
  let btns = document.querySelectorAll("#listening-options-container .option-btn");
  btns.forEach(btn => {
    btn.disabled = true;
    if (btn.innerText === question.answer) {
      btn.classList.add("correct");
    } else if (btn.innerText === listeningSelectedOption && listeningSelectedOption !== question.answer) {
      btn.classList.add("wrong");
    }
  });
  
  let isCorrect = (listeningSelectedOption === question.answer);
  if (isCorrect) {
    listeningScore++;
    document.getElementById("listening-feedback").className = "feedback correct";
    document.getElementById("listening-feedback").innerText = "Correct answer!";
  } else {
    document.getElementById("listening-feedback").className = "feedback wrong";
    document.getElementById("listening-feedback").innerText = `Incorrect. Correct: ${question.answer}`;
  }
  
  document.getElementById("listening-score-tracker").innerText = `Score: ${listeningScore}/${listeningQuestionIndex + 1}`;
  document.getElementById("listening-submit-btn").style.display = "none";
  document.getElementById("listening-analyst-btn").style.display = "block";
  document.getElementById("listening-next-btn").style.display = "block";
}

function revealListeningScript() {
  let passage = ieltsData.listening[listeningPassageIndex];
  
  document.getElementById("listening-transcript-text").innerText = passage.script;
  
  let phoneticTips = document.getElementById("listening-phonetic-tips");
  phoneticTips.innerHTML = `
    <li><strong>Transcript Clues:</strong> The key information is linked to keywords in the text.</li>
    <li><strong>Distractors:</strong> Pay close attention to numbers and specific spelling patterns.</li>
  `;
  
  document.getElementById("listening-script-box").style.display = "block";
}

function nextListeningQuestion() {
  let passage = ieltsData.listening[listeningPassageIndex];
  listeningQuestionIndex++;
  
  if (listeningQuestionIndex < passage.questions.length) {
    loadListeningQuestion();
  } else {
    stopListeningAudio();
    // Official IELTS Listening band conversion
    // Maps percentage correct to approximate band score
    let pct = listeningScore / passage.questions.length;
    let band;
    if (pct >= 1.0)       band = 8.0;   // Perfect score on sample
    else if (pct >= 0.85) band = 7.5;
    else if (pct >= 0.75) band = 7.0;
    else if (pct >= 0.65) band = 6.5;
    else if (pct >= 0.55) band = 6.0;
    else if (pct >= 0.45) band = 5.5;
    else if (pct >= 0.35) band = 5.0;
    else if (pct >= 0.25) band = 4.5;
    else if (pct >= 0.15) band = 4.0;
    else if (pct > 0)     band = 3.5;
    else                  band = 2.5;   // Zero correct
    
    let details = JSON.stringify({
      correct: listeningScore,
      total: passage.questions.length,
      scriptTitle: passage.title
    });
    
    alert(`Listening lab completed! You scored ${listeningScore} out of ${passage.questions.length} questions. Estimated Band: ${band.toFixed(1)}`);
    
    fetch("/api/ielts/save-result", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        mode: "listening",
        score: band,
        details: details
      })
    }).then(() => {
      exitToHub();
    });
  }
}


// ── 4. WRITING LAB CONTROLLER ──
let writingPrompt = "";
let currentWritingReport = null;

async function startWritingLab() {
  showScreen(writingScreen);
  await fetchIELTSQuestions();
  
  let randomPromptIdx = Math.floor(Math.random() * ieltsData.writing.length);
  writingPrompt = ieltsData.writing[randomPromptIdx].prompt;
  
  document.getElementById("writing-prompt-text").innerText = writingPrompt;
  document.getElementById("writing-textarea").value = "";
  document.getElementById("writing-word-count").innerText = "0 words";
  
  document.getElementById("writing-report").style.display = "none";
  document.getElementById("writing-loading").style.display = "none";
  document.getElementById("writing-grade-btn").disabled = false;
  
  currentWritingReport = null;
}

function updateWritingWordCount() {
  let text = document.getElementById("writing-textarea").value.trim();
  let words = text ? text.split(/\s+/).length : 0;
  document.getElementById("writing-word-count").innerText = `${words} words`;
}

async function submitEssayForGrading() {
  let essay = document.getElementById("writing-textarea").value.trim();
  if (essay.split(/\s+/).length < 20) {
    alert("Please write a longer response (at least 20 words) for evaluation.");
    return;
  }
  
  document.getElementById("writing-grade-btn").disabled = true;
  document.getElementById("writing-loading").style.display = "block";
  document.getElementById("writing-report").style.display = "none";
  
  try {
    let response = await fetch("/api/ielts/grade-writing", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        prompt: writingPrompt,
        essay: essay
      })
    });
    
    let result = await response.json();
    currentWritingReport = result;
    
    document.getElementById("writing-band").innerText = result.overall_band.toFixed(1);
    document.getElementById("crit-tr-score").innerText = result.criteria.task_response.score.toFixed(1);
    document.getElementById("crit-tr-feedback").innerText = result.criteria.task_response.feedback;
    
    document.getElementById("crit-cc-score").innerText = result.criteria.coherence_cohesion.score.toFixed(1);
    document.getElementById("crit-cc-feedback").innerText = result.criteria.coherence_cohesion.feedback;
    
    document.getElementById("crit-lr-score").innerText = result.criteria.lexical_resource.score.toFixed(1);
    document.getElementById("crit-lr-feedback").innerText = result.criteria.lexical_resource.feedback;
    
    document.getElementById("crit-gra-score").innerText = result.criteria.grammatical_range_accuracy.score.toFixed(1);
    document.getElementById("crit-gra-feedback").innerText = result.criteria.grammatical_range_accuracy.feedback;
    
    let improvementsList = document.getElementById("writing-improvements-list");
    improvementsList.innerHTML = "";
    result.key_improvements.forEach(tip => {
      let li = document.createElement("li");
      li.innerText = tip;
      improvementsList.appendChild(li);
    });
    
    let correctionsSection = document.getElementById("writing-corrections-section");
    let correctionsList = document.getElementById("writing-corrections-list");
    correctionsList.innerHTML = "";
    
    let keys = Object.keys(result.corrected_sentences || {});
    if (keys.length > 0) {
      correctionsSection.style.display = "block";
      keys.forEach(key => {
        let tr = document.createElement("tr");
        tr.innerHTML = `<td>${key}</td><td>${result.corrected_sentences[key]}</td>`;
        correctionsList.appendChild(tr);
      });
    } else {
      correctionsSection.style.display = "none";
    }
    
    document.getElementById("writing-report").style.display = "block";
  } catch (e) {
    console.error("Grading failed:", e);
    alert("Grade submission failed. Please try again.");
    document.getElementById("writing-grade-btn").disabled = false;
  } finally {
    document.getElementById("writing-loading").style.display = "none";
  }
}


// ── 5. SPEAKING LAB CONTROLLER ──
let speakingPrompt = "";
let currentSpeakingReport = null;

async function startSpeakingLab() {
  showScreen(speakingScreen);
  await fetchIELTSQuestions();
  
  let randomCardIdx = Math.floor(Math.random() * ieltsData.speaking.length);
  let card = ieltsData.speaking[randomCardIdx];
  
  speakingPrompt = card.topic;
  document.getElementById("speaking-cue-card-topic").innerText = card.topic;
  document.getElementById("speaking-cue-card-details").innerText = card.cue_card;
  
  document.getElementById("speaking-duration").innerText = "00:00";
  document.getElementById("speaking-transcript-area").value = "";
  
  document.getElementById("speaking-report").style.display = "none";
  document.getElementById("speaking-loading").style.display = "none";
  document.getElementById("speaking-submit-btn").style.display = "none";
  
  let recordBtn = document.getElementById("speaking-record-btn");
  recordBtn.innerText = "🎙️ Start Recording";
  recordBtn.className = "speaking-record-btn";
  recordBtn.disabled = false;
  
  isRecording = false;
  speakingDurationSec = 0;
  currentSpeakingReport = null;
  
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRecognition) {
    recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = "en-US";
    
    recognition.onresult = (event) => {
      let finalTranscript = "";
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        if (event.results[i].isFinal) {
          finalTranscript += event.results[i][0].transcript + " ";
        }
      }
      if (finalTranscript) {
        document.getElementById("speaking-transcript-area").value += finalTranscript;
        updateSpeakingSubmitButton();
      }
    };
    
    recognition.onerror = (e) => {
      console.warn("Speech recognition error:", e);
    };
  } else {
    console.warn("SpeechRecognition not supported in this browser.");
  }
}

function toggleSpeakingRecording() {
  let recordBtn = document.getElementById("speaking-record-btn");
  
  if (!isRecording) {
    isRecording = true;
    speakingDurationSec = 0;
    document.getElementById("speaking-duration").innerText = "00:00";
    document.getElementById("speaking-transcript-area").value = "";
    
    recordBtn.innerText = "⏹️ Stop Recording";
    recordBtn.classList.add("recording");
    
    if (recognition) {
      try {
        recognition.start();
      } catch (e) {
        console.error(e);
      }
    }
    
    speakingDurationInterval = setInterval(() => {
      speakingDurationSec++;
      let mins = Math.floor(speakingDurationSec / 60).toString().padStart(2, "0");
      let secs = (speakingDurationSec % 60).toString().padStart(2, "0");
      document.getElementById("speaking-duration").innerText = `${mins}:${secs}`;
    }, 1000);
    
  } else {
    stopSpeakingRecording();
  }
}

function stopSpeakingRecording() {
  if (speakingDurationInterval) {
    clearInterval(speakingDurationInterval);
    speakingDurationInterval = null;
  }
  
  if (isRecording) {
    isRecording = false;
    let recordBtn = document.getElementById("speaking-record-btn");
    if (recordBtn) {
      recordBtn.innerText = "🎙️ Start Recording";
      recordBtn.classList.remove("recording");
    }
    
    if (recognition) {
      try {
        recognition.stop();
      } catch (e) {
        console.error(e);
      }
    }
    
    updateSpeakingSubmitButton();
  }
}

function updateSpeakingSubmitButton() {
  let text = document.getElementById("speaking-transcript-area").value.trim();
  let submitBtn = document.getElementById("speaking-submit-btn");
  if (text.split(/\s+/).length >= 5) {
    submitBtn.style.display = "inline-block";
  } else {
    submitBtn.style.display = "none";
  }
}

async function submitSpeakingTranscript() {
  stopSpeakingRecording();
  
  let transcript = document.getElementById("speaking-transcript-area").value.trim();
  if (transcript.split(/\s+/).length < 5) {
    alert("Speak or enter text before evaluating.");
    return;
  }
  
  document.getElementById("speaking-record-btn").disabled = true;
  document.getElementById("speaking-submit-btn").disabled = true;
  document.getElementById("speaking-loading").style.display = "block";
  document.getElementById("speaking-report").style.display = "none";
  
  try {
    let response = await fetch("/api/ielts/grade-speaking", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        cue_card: speakingPrompt,
        transcript: transcript,
        duration_sec: speakingDurationSec || 60
      })
    });
    
    let result = await response.json();
    currentSpeakingReport = result;
    
    document.getElementById("speaking-band").innerText = result.overall_band.toFixed(1);
    document.getElementById("crit-fc-score").innerText = result.criteria.fluency_coherence.score.toFixed(1);
    document.getElementById("crit-fc-feedback").innerText = result.criteria.fluency_coherence.feedback;
    
    document.getElementById("crit-slr-score").innerText = result.criteria.lexical_resource.score.toFixed(1);
    document.getElementById("crit-slr-feedback").innerText = result.criteria.lexical_resource.feedback;
    
    document.getElementById("crit-sgra-score").innerText = result.criteria.grammatical_range_accuracy.score.toFixed(1);
    document.getElementById("crit-sgra-feedback").innerText = result.criteria.grammatical_range_accuracy.feedback;
    
    document.getElementById("crit-sp-score").innerText = result.criteria.pronunciation.score.toFixed(1);
    document.getElementById("crit-sp-feedback").innerText = result.criteria.pronunciation.feedback;
    
    document.getElementById("speech-wpm").innerText = `${result.words_per_minute} WPM`;
    document.getElementById("speech-fillers").innerText = result.fillers_detected.length > 0 ? result.fillers_detected.join(", ") : "None";
    
    let tipsList = document.getElementById("speaking-tips-list");
    tipsList.innerHTML = "";
    result.key_coaching_tips.forEach(tip => {
      let li = document.createElement("li");
      li.innerText = tip;
      tipsList.appendChild(li);
    });
    
    document.getElementById("speaking-report").style.display = "block";
  } catch (e) {
    console.error(e);
    alert("Speech evaluation failed. Please try again.");
    document.getElementById("speaking-record-btn").disabled = false;
    document.getElementById("speaking-submit-btn").disabled = false;
  } finally {
    document.getElementById("speaking-loading").style.display = "none";
  }
}

// ── 6. GENERAL RESULT SAVE FOR WRITING & SPEAKING ──
function saveIELTSResult(mode) {
  let band = 0;
  let details = "";
  
  if (mode === "writing" && currentWritingReport) {
    band = currentWritingReport.overall_band;
    details = JSON.stringify(currentWritingReport);
  } else if (mode === "speaking" && currentSpeakingReport) {
    band = currentSpeakingReport.overall_band;
    details = JSON.stringify(currentSpeakingReport);
  }
  
  if (band <= 0) {
    exitToHub();
    return;
  }
  
  fetch("/api/ielts/save-result", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({
      mode: mode,
      score: band,
      details: details
    })
  }).then(() => {
    exitToHub();
  });
}

// ── Page Initialization ──────────────────────────────────────────

async function initPage() {
  // Load saved data from server
  await loadPersistentData();
  
  // Check for any paused games to resume
  await checkSavedGame();
  
  // Display personal bests on start screen if they exist
  if (highScore > 0 || bestStreakAll > 0) {
    startPersonalBestEl.style.display = "block";
    pbHighScoreEl.textContent = highScore;
    pbBestStreakEl.textContent = bestStreakAll;
  }

  // Intercept navbar navigation to automatically pause the game
  let navLinks = document.querySelectorAll(".navbar .nav-link");
  navLinks.forEach(function (link) {
    link.addEventListener("click", handleNavigation);
  });
  let navBrand = document.querySelector(".navbar .nav-brand");
  if (navBrand) {
    navBrand.addEventListener("click", handleNavigation);
  }
}

// Run initialization when page loads
document.addEventListener("DOMContentLoaded", initPage);
