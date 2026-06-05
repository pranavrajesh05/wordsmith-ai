"""
WordSmith — AI Service (Mistral API Integration)
Interfaces with the official Mistral AI API for automated grading, RAG-based explanations,
and phonetic transcript analyses. Falls back to a local heuristic NLP evaluator if the key is missing or fails.
"""

import os
import json
import urllib.request
import urllib.error
import re

# Load MISTRAL_API_KEY from environment
MISTRAL_API_KEY = os.environ.get("MISTRAL_API_KEY", "")

def get_ai_response(prompt: str, json_mode: bool = False) -> str:
    """Helper to query the Mistral API via standard library POST."""
    if not MISTRAL_API_KEY:
        raise ValueError("MISTRAL_API_KEY is not configured.")
        
    url = "https://api.mistral.ai/v1/chat/completions"
    payload = {
        "model": "mistral-small-latest", # Great balance of speed, cost, and intelligence
        "messages": [{"role": "user", "content": prompt}]
    }
    
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
        
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {MISTRAL_API_KEY}"
        },
        method="POST"
    )
    
    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            res_body = response.read().decode("utf-8")
            res_json = json.loads(res_body)
            content = res_json['choices'][0]['message']['content']
            # Mistral sometimes wraps JSON in markdown blocks even in json mode
            if json_mode:
                content = re.sub(r'```json|```', '', content).strip()
            return content
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode("utf-8")
        raise RuntimeError(f"Mistral API HTTP Error: {error_msg}")
    except Exception as e:
        raise RuntimeError(f"Mistral connection failed: {str(e)}")

# ── 1. Reading: RAG Explanations ────────────────────────────────────

def explain_reading_question(passage: str, question: str, options: list, correct_answer: str, user_answer: str = "") -> dict:
    """Generates an explanation of why the correct answer is right and why others are wrong."""
    prompt = f"""
    You are an expert IELTS Reading Instructor. Given the reading passage and question below, explain the correct answer.
    
    Reading Passage:
    "{passage}"
    
    Question: "{question}"
    Options: {json.dumps(options)}
    Correct Answer: "{correct_answer}"
    User's Answer: "{user_answer}"
    
    Generate a JSON response matching the schema exactly:
    {{
        "correct_explanation": "Detailed explanation of why the correct answer is correct, referencing the exact sentence in the text.",
        "distractor_explanations": {{
            "option1": "Why this is incorrect",
            "option2": "Why this is incorrect",
            "option3": "Why this is incorrect"
        }},
        "text_reference": "The exact sentence or clause from the passage that justifies the correct answer."
    }}
    Do not add markdown formatting or backticks around the JSON.
    """
    
    try:
        response_text = get_ai_response(prompt, json_mode=True)
        return json.loads(response_text)
    except Exception:
        # Fallback to local heuristic if API fails
        ref = ""
        sentences = re.split(r'(?<=[.!?])\s+', passage)
        keywords = [w.lower() for w in correct_answer.split() if len(w) > 3]
        for s in sentences:
            if any(kw in s.lower() for kw in keywords):
                ref = s
                break
        if not ref and len(sentences) > 0:
            ref = sentences[min(2, len(sentences)-1)]
            
        distractors = {opt: "This option misinterprets the text." for opt in options if opt != correct_answer}
        return {
            "correct_explanation": f"The answer is correct because the passage states: '{ref or passage[:100]}...'.",
            "distractor_explanations": distractors,
            "text_reference": ref or "Reference found in passage."
        }

# ── 2. Writing: AI Essay Grader ────────────────────────────────────

# Common English words for gibberish detection (top ~200 function + content words)
_COMMON_ENGLISH_WORDS = {
    "the", "be", "to", "of", "and", "a", "in", "that", "have", "i", "it", "for",
    "not", "on", "with", "he", "as", "you", "do", "at", "this", "but", "his",
    "by", "from", "they", "we", "say", "her", "she", "or", "an", "will", "my",
    "one", "all", "would", "there", "their", "what", "so", "up", "out", "if",
    "about", "who", "get", "which", "go", "me", "when", "make", "can", "like",
    "time", "no", "just", "him", "know", "take", "people", "into", "year",
    "your", "good", "some", "could", "them", "see", "other", "than", "then",
    "now", "look", "only", "come", "its", "over", "think", "also", "back",
    "after", "use", "two", "how", "our", "work", "first", "well", "way", "even",
    "new", "want", "because", "any", "these", "give", "day", "most", "us",
    "is", "are", "was", "were", "been", "being", "has", "had", "did", "does",
    "should", "must", "may", "might", "shall", "very", "more", "many", "much",
    "such", "own", "same", "still", "while", "through", "between", "each",
    "where", "before", "too", "those", "both", "however", "therefore",
    "although", "since", "during", "without", "within", "whether", "another",
    "often", "never", "always", "world", "life", "society", "country",
    "important", "different", "example", "government", "believe", "argue",
    "opinion", "agree", "disagree", "furthermore", "moreover", "nevertheless",
    "conclusion", "addition", "reason", "result", "effect", "cause",
    "increase", "decrease", "develop", "provide", "support", "suggest",
    "education", "technology", "environment", "economic", "cultural", "social",
    "individual", "community", "significant", "advantage", "disadvantage",
    "artificial", "intelligence", "replace", "professional", "human", "jobs",
    "travel", "international", "popular", "cheaper", "trend", "change",
    "problem", "solution", "benefit", "challenge", "future", "modern",
    "traditional", "global", "local", "public", "private", "health", "system"
}

# Discourse markers for coherence detection
_DISCOURSE_MARKERS = {
    "however", "moreover", "furthermore", "nevertheless", "therefore",
    "consequently", "additionally", "in addition", "on the other hand",
    "in contrast", "for example", "for instance", "in conclusion",
    "to summarize", "as a result", "in other words", "that is to say",
    "firstly", "secondly", "thirdly", "finally", "meanwhile",
    "although", "despite", "whereas", "while", "since", "because",
    "thus", "hence", "accordingly", "similarly", "likewise",
    "in my opinion", "i believe", "it is argued", "some people believe",
    "on one hand", "in particular", "specifically", "overall"
}


def _heuristic_writing_grade(prompt: str, essay: str) -> dict:
    """Proper local fallback: grades essay using real text analysis when AI is unavailable."""
    words = essay.split()
    word_count = len(words)
    
    # ── Gibberish Detection ──
    # Check what fraction of words are recognizable English
    clean_words = [re.sub(r'[^a-z]', '', w.lower()) for w in words if len(w) > 1]
    english_count = sum(1 for w in clean_words if w in _COMMON_ENGLISH_WORDS)
    english_ratio = english_count / max(len(clean_words), 1)
    is_gibberish = english_ratio < 0.25  # Less than 25% recognizable English
    
    # ── Word Count Scoring ──
    # IELTS Task 2 requires 250+ words. Under 150 is a serious penalty.
    if word_count < 20:
        wc_penalty = "catastrophic"
    elif word_count < 100:
        wc_penalty = "severe"
    elif word_count < 200:
        wc_penalty = "moderate"
    elif word_count < 250:
        wc_penalty = "minor"
    else:
        wc_penalty = "none"
    
    # ── If gibberish, fail hard ──
    if is_gibberish:
        overall = 2.0 if word_count < 50 else 2.5
        return {
            "overall_band": overall,
            "criteria": {
                "task_response": {"score": 2.0, "feedback": f"The response does not contain coherent English text. Only {int(english_ratio*100)}% of words are recognizable. The essay does not address the prompt in any meaningful way."},
                "coherence_cohesion": {"score": 2.0, "feedback": "No logical structure or coherent organization can be identified. The text appears to be random characters or non-English input."},
                "lexical_resource": {"score": 2.0, "feedback": f"Vocabulary cannot be assessed — the text does not use identifiable English words. ({english_count} recognizable words out of {len(clean_words)})."},
                "grammatical_range_accuracy": {"score": 2.0, "feedback": "No grammatical structures can be identified. The text does not form valid English sentences."}
            },
            "key_improvements": [
                "Write your essay in clear, coherent English sentences.",
                "Address the essay prompt directly with a clear thesis statement.",
                f"Your essay is {word_count} words. IELTS Task 2 requires 250-300 words minimum."
            ],
            "corrected_sentences": {},
            "word_count": word_count
        }
    
    # ── Task Response (prompt relevance + word count) ──
    prompt_keywords = set(re.sub(r'[^a-z\s]', '', prompt.lower()).split())
    prompt_keywords -= {"a", "an", "the", "to", "of", "in", "and", "or", "with", "your", "you", "do", "some", "give", "this", "that"}
    essay_words_set = set(re.sub(r'[^a-z\s]', '', essay.lower()).split())
    prompt_overlap = prompt_keywords & essay_words_set
    relevance = len(prompt_overlap) / max(len(prompt_keywords), 1)
    
    if wc_penalty == "catastrophic":
        tr_score = 2.5
        tr_fb = f"Critically underweight ({word_count} words). IELTS Task 2 requires at minimum 250 words. The response is too short to develop any argument."
    elif wc_penalty == "severe":
        tr_score = 3.5
        tr_fb = f"Severely underweight ({word_count} words vs 250 required). Ideas are undeveloped. The response cannot demonstrate adequate task achievement at this length."
    elif relevance < 0.15:
        tr_score = 3.5
        tr_fb = f"The response does not appear to address the essay prompt. Key topic words are missing from your answer."
    elif wc_penalty == "moderate":
        tr_score = 5.0
        tr_fb = f"Below required length ({word_count}/250 words). Some relevant ideas are present but insufficiently developed due to brevity."
    elif relevance < 0.30:
        tr_score = 5.0
        tr_fb = f"Partially addresses the prompt but key aspects of the question are not covered. Relevance: {int(relevance*100)}%."
    elif wc_penalty == "minor":
        tr_score = 5.5
        tr_fb = f"Slightly under the recommended word count ({word_count}/250). Main ideas are present but could be more fully developed."
    elif relevance >= 0.50:
        tr_score = 6.5
        tr_fb = f"Addresses the task with relevant ideas ({word_count} words). Main points are supported, though some aspects could be explored in more depth."
    else:
        tr_score = 6.0
        tr_fb = f"Addresses the main topic ({word_count} words) but some key aspects of the prompt need stronger development."
    
    # ── Coherence & Cohesion (paragraph structure + discourse markers) ──
    paragraphs = [p.strip() for p in essay.split('\n') if p.strip()]
    paragraph_count = len(paragraphs)
    lower_essay = essay.lower()
    markers_found = [m for m in _DISCOURSE_MARKERS if m in lower_essay]
    marker_count = len(markers_found)
    
    sentences = re.split(r'[.!?]+', essay)
    sentences = [s.strip() for s in sentences if s.strip()]
    sentence_count = max(len(sentences), 1)
    
    if sentence_count <= 2:
        cc_score = 3.0
        cc_fb = f"Only {sentence_count} sentence(s) detected. No logical structure or paragraph organization. An essay requires multiple paragraphs with clear progression."
    elif marker_count == 0 and paragraph_count <= 1:
        cc_score = 4.0
        cc_fb = "No discourse markers or linking devices used. The essay is written as a single block without paragraph breaks. Use connectors like 'However', 'Furthermore', 'In conclusion'."
    elif marker_count < 3:
        cc_score = 5.0
        cc_fb = f"Limited use of cohesive devices ({marker_count} found). Paragraphing is {'present' if paragraph_count > 1 else 'absent'}. Use more linking words to connect ideas."
    elif paragraph_count >= 3 and marker_count >= 5:
        cc_score = 6.5
        cc_fb = f"Good use of cohesive devices ({marker_count} markers found) across {paragraph_count} paragraphs. Ideas flow logically."
    else:
        cc_score = 6.0
        cc_fb = f"Adequate organization with {marker_count} linking devices across {paragraph_count} paragraph(s). Could improve paragraph structure."
    
    # ── Lexical Resource (vocabulary diversity) ──
    unique_words = set(re.sub(r'[^a-z\s]', '', w.lower()) for w in words if len(w) > 2)
    ttr = len(unique_words) / max(word_count, 1)
    
    if word_count < 30:
        lr_score = 3.0
        lr_fb = f"Insufficient text ({word_count} words) to assess vocabulary range."
    elif ttr < 0.30:
        lr_score = 4.0
        lr_fb = f"Very limited vocabulary range (diversity: {int(ttr*100)}%). Heavy repetition of basic words. Incorporate synonyms and topic-specific terms."
    elif ttr < 0.45:
        lr_score = 5.0
        lr_fb = f"Limited vocabulary (diversity: {int(ttr*100)}%). Mostly common, everyday words used with little variation."
    elif ttr < 0.55:
        lr_score = 6.0
        lr_fb = f"Adequate vocabulary (diversity: {int(ttr*100)}%). Sufficient range but lacks sophistication or less common vocabulary."
    elif ttr < 0.65:
        lr_score = 6.5
        lr_fb = f"Good vocabulary range (diversity: {int(ttr*100)}%). Some less common words used effectively."
    else:
        lr_score = 7.0
        lr_fb = f"Strong vocabulary range (diversity: {int(ttr*100)}%). Demonstrates flexible use of language with varied word choice."
    
    # ── Grammatical Range & Accuracy (sentence complexity) ──
    avg_sentence_length = word_count / sentence_count
    
    if word_count < 30:
        gra_score = 3.0
        gra_fb = "Insufficient text to assess grammatical range. Produce multiple complete sentences."
    elif avg_sentence_length < 6:
        gra_score = 4.0
        gra_fb = f"Very short, fragmented sentences (avg {avg_sentence_length:.0f} words). Limited to simple sentence structures. Use compound and complex sentences."
    elif avg_sentence_length < 10:
        gra_score = 5.0
        gra_fb = f"Mostly simple sentence structures (avg {avg_sentence_length:.0f} words/sentence). Limited use of subordinate clauses."
    elif avg_sentence_length < 16:
        gra_score = 6.0
        gra_fb = f"Mix of simple and compound sentences (avg {avg_sentence_length:.0f} words/sentence). Some complex structures present."
    elif avg_sentence_length < 22:
        gra_score = 6.5
        gra_fb = f"Good grammatical range (avg {avg_sentence_length:.0f} words/sentence). Variety of complex structures used."
    else:
        gra_score = 6.5
        gra_fb = f"Complex structures present (avg {avg_sentence_length:.0f} words/sentence). Ensure accuracy is maintained."
    
    # ── Apply word count penalty across all scores ──
    if wc_penalty == "catastrophic":
        cc_score = min(cc_score, 3.0)
        lr_score = min(lr_score, 3.0)
        gra_score = min(gra_score, 3.0)
    elif wc_penalty == "severe":
        cc_score = min(cc_score, 4.0)
        lr_score = min(lr_score, 4.0)
        gra_score = min(gra_score, 4.0)
    elif wc_penalty == "moderate":
        cc_score = min(cc_score, 5.5)
        lr_score = min(lr_score, 5.5)
        gra_score = min(gra_score, 5.5)
    
    # Round all scores to nearest 0.5 (IELTS standard)
    def round_band(s):
        return round(s * 2) / 2
    
    tr_score = round_band(tr_score)
    cc_score = round_band(cc_score)
    lr_score = round_band(lr_score)
    gra_score = round_band(gra_score)
    overall = round_band((tr_score + cc_score + lr_score + gra_score) / 4)
    
    # ── Generate specific improvement tips ──
    tips = []
    if word_count < 250:
        tips.append(f"CRITICAL: Your essay is {word_count} words. IELTS Task 2 requires a minimum of 250 words. You will be penalized for under-length responses.")
    if marker_count < 3:
        tips.append("Use more discourse markers and linking devices (e.g., 'However', 'Furthermore', 'In conclusion', 'On the other hand') to improve coherence.")
    if paragraph_count <= 1:
        tips.append("Structure your essay into clear paragraphs: Introduction, 2-3 body paragraphs, and a conclusion.")
    if ttr < 0.45:
        tips.append("Expand your vocabulary. Avoid repeating the same words — use synonyms and topic-specific academic vocabulary.")
    if relevance < 0.30:
        tips.append("Make sure your essay directly addresses the prompt. Restate the question in your introduction and provide a clear thesis.")
    if not tips:
        tips.append("Solid essay structure. Focus on developing each point with specific examples to push towards Band 7+.")
    tips.append("Note: AI grading was unavailable. This is a heuristic evaluation based on text analysis. Scores may differ from a human examiner.")
    
    return {
        "overall_band": overall,
        "criteria": {
            "task_response": {"score": tr_score, "feedback": tr_fb},
            "coherence_cohesion": {"score": cc_score, "feedback": cc_fb},
            "lexical_resource": {"score": lr_score, "feedback": lr_fb},
            "grammatical_range_accuracy": {"score": gra_score, "feedback": gra_fb}
        },
        "key_improvements": tips,
        "corrected_sentences": {},
        "word_count": word_count
    }


def grade_writing_essay(prompt: str, essay: str) -> dict:
    """Grades an IELTS essay on the 4 key criteria and returns band scores and feedback."""
    system_prompt = f"""
    You are an official IELTS Writing Examiner. Evaluate this Task 2 essay based on the official guidelines.
    
    Essay Prompt:
    "{prompt}"
    
    Candidate Essay:
    "{essay}"
    
    Generate a JSON response containing detailed feedback and band scores.
    The response schema MUST be exactly:
    {{
        "overall_band": 6.5,
        "criteria": {{
            "task_response": {{"score": 6.5, "feedback": "feedback"}},
            "coherence_cohesion": {{"score": 6.0, "feedback": "feedback"}},
            "lexical_resource": {{"score": 7.0, "feedback": "feedback"}},
            "grammatical_range_accuracy": {{"score": 6.5, "feedback": "feedback"}}
        }},
        "key_improvements": ["improvement 1", "improvement 2"],
        "corrected_sentences": {{"original": "corrected"}},
        "word_count": {len(essay.split())}
    }}
    Do not add markdown formatting or backticks around the JSON.
    """
    
    try:
        response_text = get_ai_response(system_prompt, json_mode=True)
        return json.loads(response_text)
    except Exception:
        # Use the proper heuristic fallback instead of flat 6.0
        return _heuristic_writing_grade(prompt, essay)

# ── 3. Speaking: AI Audio Evaluator ─────────────────────────────────

# Common filler words and hesitation markers to detect in transcripts
FILLER_WORDS = {
    "um", "uh", "uhh", "umm", "erm", "er", "ah", "ahh", "hmm", "hm",
    "like", "basically", "actually", "literally", "you know", "i mean",
    "sort of", "kind of", "well", "so", "right", "okay", "ok"
}

def _analyze_transcript(transcript: str, duration_sec: int, cue_card: str) -> dict:
    """Pre-analyze transcript to extract concrete metrics for the AI and fallback."""
    words = transcript.split()
    word_count = len(words)
    wpm = int(word_count / (duration_sec or 60) * 60) if duration_sec > 0 else 0
    
    # Detect fillers
    lower_text = transcript.lower()
    fillers_found = []
    # Check multi-word fillers first
    for filler in ["you know", "i mean", "sort of", "kind of"]:
        count = lower_text.count(filler)
        if count > 0:
            fillers_found.extend([filler] * count)
    # Check single-word fillers
    lower_words = lower_text.split()
    for word in lower_words:
        cleaned = re.sub(r'[^a-z]', '', word)
        if cleaned in {"um", "uh", "uhh", "umm", "erm", "er", "ah", "ahh", "hmm", "hm",
                        "like", "basically", "actually", "literally", "well", "so", "okay", "ok"}:
            fillers_found.append(cleaned)
    
    # Vocabulary diversity (Type-Token Ratio)
    unique_words = set(re.sub(r'[^a-z\s]', '', w.lower()) for w in words if len(w) > 2)
    ttr = round(len(unique_words) / max(word_count, 1), 2)
    
    # Sentence complexity estimate
    sentences = re.split(r'[.!?]+', transcript)
    sentences = [s.strip() for s in sentences if s.strip()]
    sentence_count = max(len(sentences), 1)
    avg_sentence_length = round(word_count / sentence_count, 1)
    
    # Topic relevance: check if cue card keywords appear in transcript
    cue_keywords = set(re.sub(r'[^a-z\s]', '', cue_card.lower()).split())
    cue_keywords -= {"a", "an", "the", "you", "your", "and", "or", "to", "of", "in", "on",
                      "it", "is", "was", "that", "this", "with", "for", "should", "say",
                      "describe", "explain", "what", "why", "how", "who", "where", "when"}
    transcript_words_set = set(re.sub(r'[^a-z\s]', '', transcript.lower()).split())
    keyword_overlap = cue_keywords & transcript_words_set
    relevance_ratio = round(len(keyword_overlap) / max(len(cue_keywords), 1), 2)
    
    # Filler ratio
    filler_ratio = round(len(fillers_found) / max(word_count, 1), 2)
    
    return {
        "word_count": word_count,
        "wpm": wpm,
        "fillers_found": fillers_found,
        "filler_count": len(fillers_found),
        "filler_ratio": filler_ratio,
        "unique_word_count": len(unique_words),
        "ttr": ttr,
        "sentence_count": sentence_count,
        "avg_sentence_length": avg_sentence_length,
        "relevance_ratio": relevance_ratio,
        "keyword_overlap": list(keyword_overlap),
        "duration_sec": duration_sec
    }


def _heuristic_speaking_grade(transcript: str, metrics: dict, cue_card: str) -> dict:
    """Smart local fallback: grades speaking using real text analysis when AI is unavailable."""
    wc = metrics["word_count"]
    wpm = metrics["wpm"]
    ttr = metrics["ttr"]
    filler_ratio = metrics["filler_ratio"]
    avg_sl = metrics["avg_sentence_length"]
    relevance = metrics["relevance_ratio"]
    fillers = metrics["fillers_found"]
    
    # ── Repetition / Nonsense Detection ──
    # If a single word makes up >40% of the transcript, or TTR is below 10%,
    # the response is repetitive nonsense (e.g. "blah blah blah")
    lower_words = transcript.lower().split()
    word_freq = {}
    for w in lower_words:
        cleaned = re.sub(r'[^a-z]', '', w)
        if cleaned:
            word_freq[cleaned] = word_freq.get(cleaned, 0) + 1
    
    most_common_word = max(word_freq, key=word_freq.get) if word_freq else ""
    most_common_ratio = word_freq.get(most_common_word, 0) / max(wc, 1)
    is_repetitive = (most_common_ratio > 0.40 and wc > 5) or (ttr < 0.10 and wc > 5)
    
    if is_repetitive:
        overall = 2.0 if wc < 30 else 2.5
        return {
            "overall_band": overall,
            "criteria": {
                "fluency_coherence": {"score": 2.0, "feedback": f"The response consists of repetitive speech — the word '{most_common_word}' makes up {int(most_common_ratio*100)}% of your transcript. No coherent ideas, arguments, or connected speech is present."},
                "lexical_resource": {"score": 2.0, "feedback": f"No meaningful vocabulary demonstrated. Only {metrics['unique_word_count']} unique word(s) used across {wc} total words (diversity: {int(ttr*100)}%). IELTS requires demonstrating a range of vocabulary."},
                "grammatical_range_accuracy": {"score": 2.0, "feedback": "No grammatical structures can be identified. Repeating a single word does not constitute sentence construction. Produce complete sentences with subjects, verbs, and objects."},
                "pronunciation": {"score": 2.0, "feedback": "Pronunciation cannot be assessed from repetitive or nonsensical speech. Produce varied, meaningful English sentences."}
            },
            "fillers_detected": list(set(fillers)),
            "words_per_minute": wpm,
            "key_coaching_tips": [
                f"Your response is not valid speech — you repeated '{most_common_word}' {word_freq.get(most_common_word, 0)} times out of {wc} words.",
                "IELTS Part 2 requires 1-2 minutes of meaningful, connected speech addressing all bullet points on the cue card.",
                "Practice speaking in complete sentences: describe experiences, give reasons, and provide specific examples."
            ]
        }
    
    # ── Fluency & Coherence (based on WPM, filler ratio, word count) ──
    if wc < 10:
        fc_score = 3.0
        fc_fb = f"Extremely short response ({wc} words). A Band 6+ response requires sustained speech for 1-2 minutes with clear development of ideas."
    elif wpm < 60:
        fc_score = 4.0
        fc_fb = f"Very slow pace ({wpm} WPM). Natural fluent speech is 120-150 WPM. Long pauses and hesitations severely limit coherence."
    elif wpm < 90:
        fc_score = 5.0
        fc_fb = f"Below-average pace ({wpm} WPM) with noticeable hesitation. Try to maintain a steadier flow without long pauses between ideas."
    elif wpm < 120:
        fc_score = 6.0
        fc_fb = f"Adequate pace ({wpm} WPM). Speech maintains reasonable flow but could be more natural. Some repetition or self-correction present."
    elif wpm < 160:
        fc_score = 7.0
        fc_fb = f"Good fluency ({wpm} WPM). Speech flows naturally with only occasional hesitation. Ideas are connected logically."
    else:
        fc_score = 7.5
        fc_fb = f"Strong fluency ({wpm} WPM). Confident, natural delivery with minimal hesitation."
    
    # Penalize for excessive fillers
    if filler_ratio > 0.15:
        fc_score = max(3.0, fc_score - 1.5)
        fc_fb += f" HIGH filler frequency ({metrics['filler_count']} fillers detected = {int(filler_ratio*100)}% of speech). This severely impacts fluency."
    elif filler_ratio > 0.08:
        fc_score = max(3.5, fc_score - 1.0)
        fc_fb += f" Noticeable filler usage ({metrics['filler_count']} fillers = {int(filler_ratio*100)}% of speech). Practice reducing hesitation markers."
    elif filler_ratio > 0.04:
        fc_score = max(4.0, fc_score - 0.5)
        fc_fb += f" Some fillers detected ({metrics['filler_count']}). Minor impact on fluency."
    
    # Penalize short responses (not enough speech for Part 2)
    if wc < 50 and wc >= 10:
        fc_score = min(fc_score, 4.0)
        fc_fb += f" Very short response ({wc} words). IELTS Part 2 requires 150-250 words of sustained speech."
    elif wc < 100:
        fc_score = min(fc_score, 5.0)
        fc_fb += f" Short response ({wc} words). Aim for at least 150 words for a complete answer."
    
    # ── Lexical Resource (based on vocabulary diversity TTR) ──
    if wc < 10:
        lr_score = 3.0
        lr_fb = f"Insufficient language produced ({wc} words). Cannot assess vocabulary range. Minimum 50+ words needed for meaningful evaluation."
    elif ttr < 0.15:
        lr_score = 3.0
        lr_fb = f"Extremely limited vocabulary (diversity: {int(ttr*100)}%). Almost no variety in word choice — speech consists of repetitive language."
    elif ttr < 0.35:
        lr_score = 4.0
        lr_fb = f"Very limited vocabulary range (diversity: {int(ttr*100)}%). Heavy repetition of basic words. Use synonyms and varied expressions."
    elif ttr < 0.50:
        lr_score = 5.0
        lr_fb = f"Limited vocabulary (diversity: {int(ttr*100)}%). Mostly common, everyday words with little variation. Try incorporating topic-specific vocabulary."
    elif ttr < 0.65:
        lr_score = 6.0
        lr_fb = f"Adequate vocabulary (diversity: {int(ttr*100)}%). Uses a sufficient range of words but lacks sophisticated or less common vocabulary."
    elif ttr < 0.75:
        lr_score = 7.0
        lr_fb = f"Good vocabulary range (diversity: {int(ttr*100)}%). Demonstrates flexible use of language with some less common and idiomatic expressions."
    else:
        lr_score = 7.5
        lr_fb = f"Strong vocabulary range (diversity: {int(ttr*100)}%). Effective use of varied and precise language with natural collocations."
    
    # ── Grammatical Range & Accuracy ──
    # Sentence length alone is meaningless without actual vocabulary variety.
    # A transcript with TTR < 15% cannot demonstrate grammatical structures
    # regardless of sentence length (e.g. "blah blah blah" = 16 words, 0 grammar).
    if wc < 10:
        gra_score = 3.0
        gra_fb = "Too few words to assess grammatical range. Produce complete sentences addressing all points on the cue card."
    elif ttr < 0.15:
        gra_score = 2.5
        gra_fb = f"No grammatical structures identifiable. Vocabulary diversity is only {int(ttr*100)}% — the transcript does not contain varied sentence patterns."
    elif ttr < 0.30:
        gra_score = 3.5
        gra_fb = f"Minimal grammatical range. With only {int(ttr*100)}% vocabulary diversity, sentence structures are too repetitive to demonstrate grammar competence."
    elif avg_sl < 5:
        gra_score = 4.0
        gra_fb = f"Very short, fragmented sentences (avg {avg_sl} words/sentence). Use compound and complex sentence structures."
    elif avg_sl < 8:
        gra_score = 5.0
        gra_fb = f"Simple sentence structures (avg {avg_sl} words/sentence). Limited use of subordinate clauses or complex grammar."
    elif avg_sl < 14:
        gra_score = 6.0
        gra_fb = f"Adequate sentence complexity (avg {avg_sl} words/sentence). Mix of simple and compound sentences. Add more complex structures."
    elif avg_sl < 20:
        gra_score = 6.5
        gra_fb = f"Good grammatical range (avg {avg_sl} words/sentence). Uses a variety of complex structures with reasonable accuracy."
    else:
        gra_score = 6.5
        gra_fb = f"Complex structures present (avg {avg_sl} words/sentence). Ensure accuracy is maintained with long sentences."
    
    # Grammar cannot exceed lexical resource by more than 1 band
    # (you can't have great grammar with terrible vocabulary)
    gra_score = min(gra_score, lr_score + 1.0)
    
    # ── Topic Relevance Penalty (applied to ALL criteria) ──
    tips = []
    if relevance < 0.15 and wc > 10:
        penalty = 1.0
        fc_score = max(3.0, fc_score - penalty)
        lr_score = max(3.0, lr_score - penalty)
        gra_score = max(3.0, gra_score - penalty)
        tips.append(f"Your response appears OFF-TOPIC. The cue card asked about '{cue_card.split(chr(10))[0]}' but your answer did not address the key points.")
    elif relevance < 0.30 and wc > 10:
        penalty = 0.5
        fc_score = max(3.0, fc_score - penalty)
        gra_score = max(3.0, gra_score - penalty)
        tips.append("Partially relevant response. Make sure to address ALL bullet points on the cue card, not just the topic in general.")
    
    # ── Pronunciation (estimated AFTER all penalties are applied) ──
    # Pronunciation is conservatively tied to the LOWEST of fluency and lexical scores,
    # because if the speaker can't produce varied words fluently, pronunciation is unassessable.
    if wc < 10:
        pr_score = 3.0
        pr_fb = "Insufficient speech produced to assess pronunciation."
    else:
        pr_score = min(5.5, fc_score, lr_score + 0.5)
        pr_fb = "Pronunciation assessment is limited in text-only mode. Score is conservatively estimated from overall speech quality and vocabulary range. For accurate pronunciation scoring, use the AI evaluator with a valid API key."
    
    # Round all scores to nearest 0.5 (IELTS standard)
    def round_band(score):
        return round(score * 2) / 2
    
    fc_score = round_band(fc_score)
    lr_score = round_band(lr_score)
    gra_score = round_band(gra_score)
    pr_score = round_band(pr_score)
    
    overall = round_band((fc_score + lr_score + gra_score + pr_score) / 4)
    
    # ── Generate specific coaching tips ──
    if wc < 30:
        tips.insert(0, f"CRITICAL: You only spoke {wc} words in {metrics['duration_sec']}s. IELTS Part 2 requires 1-2 minutes of sustained speech (typically 150-250 words). Practice speaking longer.")
    if wpm > 0 and wpm < 100:
        tips.append(f"Your speaking rate is {wpm} WPM which is below natural conversational pace (120-150 WPM). Practice speaking at a steady, natural speed.")
    if ttr < 0.50:
        tips.append(f"Vocabulary diversity is low ({int(ttr*100)}%). Avoid repeating the same words. Learn synonyms for common words like 'good' → 'excellent, beneficial, remarkable'.")
    if metrics["filler_count"] > 3:
        unique_fillers = list(set(metrics["fillers_found"]))[:5]
        tips.append(f"Reduce filler words: you used [{', '.join(unique_fillers)}] a total of {metrics['filler_count']} times. Replace pauses with brief silence instead.")
    if avg_sl < 8 and wc > 15 and ttr > 0.15:
        tips.append("Use more complex sentence structures. Connect ideas with linking words: 'furthermore', 'consequently', 'on the other hand', 'in addition to'.")
    if not tips:
        tips.append("Overall adequate response. Focus on expanding your ideas with examples and personal experiences to push towards Band 7+.")
    
    return {
        "overall_band": overall,
        "criteria": {
            "fluency_coherence": {"score": fc_score, "feedback": fc_fb},
            "lexical_resource": {"score": lr_score, "feedback": lr_fb},
            "grammatical_range_accuracy": {"score": gra_score, "feedback": gra_fb},
            "pronunciation": {"score": pr_score, "feedback": pr_fb}
        },
        "fillers_detected": list(set(fillers)),
        "words_per_minute": wpm,
        "key_coaching_tips": tips
    }


def grade_speaking_transcript(cue_card: str, transcript: str, duration_sec: int) -> dict:
    """Grades a transcribed spoken speech on IELTS criteria using Mistral AI or local heuristics."""
    
    # Pre-analyze transcript for concrete metrics
    metrics = _analyze_transcript(transcript, duration_sec, cue_card)
    
    # Build a comprehensive, strict IELTS examiner prompt with real metrics
    system_prompt = f"""You are a STRICT, certified IELTS Speaking Examiner with 15+ years of experience.
You must evaluate the candidate's Part 2 (Cue Card) spoken response with ZERO leniency.

══════════════════════════════════════════════════
TASK CONTEXT
══════════════════════════════════════════════════
Cue Card Prompt:
\"{cue_card}\"

Candidate's Spoken Transcript (captured via speech-to-text):
\"{transcript}\"

══════════════════════════════════════════════════
PRE-COMPUTED TRANSCRIPT METRICS (use these facts)
══════════════════════════════════════════════════
- Total words spoken: {metrics['word_count']}
- Speech duration: {duration_sec} seconds
- Words per minute (WPM): {metrics['wpm']}
- Filler words detected: {metrics['fillers_found']} (count: {metrics['filler_count']}, ratio: {metrics['filler_ratio']})
- Vocabulary diversity (Type-Token Ratio): {metrics['ttr']} ({metrics['unique_word_count']} unique words)
- Number of sentences: {metrics['sentence_count']}
- Average sentence length: {metrics['avg_sentence_length']} words
- Topic keyword overlap with cue card: {metrics['relevance_ratio']} (matched: {metrics['keyword_overlap']})

══════════════════════════════════════════════════
STRICT SCORING RULES (YOU MUST FOLLOW THESE)
══════════════════════════════════════════════════

1. NEVER give a score above 5.0 for ANY criteria if the candidate spoke fewer than 30 words.
2. NEVER give a score above 6.0 for Fluency if WPM is below 80.
3. NEVER give a score above 6.0 for Lexical Resource if TTR (vocabulary diversity) is below 0.45.
4. PENALIZE heavily if the response is OFF-TOPIC or does not address the cue card bullet points.
5. PENALIZE if filler ratio exceeds 10% of total words.
6. For Part 2, candidates should speak for 1-2 minutes (120-250 words). Short responses MUST receive lower bands.
7. Scores MUST be in 0.5 increments (e.g., 4.0, 4.5, 5.0, 5.5, 6.0, etc.)
8. The overall band is the AVERAGE of the 4 criteria, rounded to the nearest 0.5.

══════════════════════════════════════════════════
IELTS BAND DESCRIPTORS (reference for scoring)
══════════════════════════════════════════════════

Band 4: Basic competence. Very limited range, frequent errors, struggles to maintain flow.
Band 5: Modest competence. Limited flexibility, noticeable errors, slow with repetition.
Band 6: Competent. Adequate range, some errors, generally maintains flow with some hesitation.
Band 7: Good. Flexible and fluent, uses less common vocabulary, mostly accurate grammar, speaks at length.
Band 8: Very good. Wide range, rare errors, fully fluent, sophisticated vocabulary.
Band 9: Expert. Full flexibility, native-like fluency, rare inaccuracies.

══════════════════════════════════════════════════
RESPONSE FORMAT (strict JSON, no markdown)
══════════════════════════════════════════════════

Return ONLY this JSON structure:
{{
    "overall_band": <float>,
    "criteria": {{
        "fluency_coherence": {{"score": <float>, "feedback": "<2-3 sentences with SPECIFIC examples from the transcript>"}},
        "lexical_resource": {{"score": <float>, "feedback": "<2-3 sentences citing specific vocabulary used or missing>"}},
        "grammatical_range_accuracy": {{"score": <float>, "feedback": "<2-3 sentences pointing out specific grammar patterns, errors, or strengths>"}},
        "pronunciation": {{"score": <float>, "feedback": "<1-2 sentences — note this is estimated from text only>"}}
    }},
    "fillers_detected": [<list of unique filler words found>],
    "words_per_minute": {metrics['wpm']},
    "key_coaching_tips": ["<specific actionable tip 1>", "<specific actionable tip 2>", "<specific actionable tip 3>"]
}}

IMPORTANT: Each feedback string MUST reference SPECIFIC words, phrases, or sentences from the candidate's actual transcript. Do NOT give generic feedback like "good vocabulary" — instead say exactly WHAT was good or bad."""
    
    try:
        response_text = get_ai_response(system_prompt, json_mode=True)
        result = json.loads(response_text)
        
        # Validate and enforce structure
        required_criteria = ["fluency_coherence", "lexical_resource", "grammatical_range_accuracy", "pronunciation"]
        if "criteria" not in result or not all(c in result["criteria"] for c in required_criteria):
            raise ValueError("AI returned incomplete criteria structure")
        
        # Ensure fillers_detected always exists
        if "fillers_detected" not in result:
            result["fillers_detected"] = list(set(metrics["fillers_found"]))
        if "words_per_minute" not in result:
            result["words_per_minute"] = metrics["wpm"]
        if "key_coaching_tips" not in result:
            result["key_coaching_tips"] = ["Review your transcript and practice speaking for longer durations."]
            
        return result
    except Exception:
        # Use the smart heuristic fallback instead of flat 6.0
        return _heuristic_speaking_grade(transcript, metrics, cue_card)
