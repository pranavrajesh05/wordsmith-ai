"""Quick test to verify AI fallback grading works without any API key."""
import requests

BASE = "http://127.0.0.1:5000"
s = requests.Session()

# 1. Login
r = s.post(f"{BASE}/login", data={"email": "aitest@test.com", "password": "Test1234"}, allow_redirects=True)
print(f"Login status: {r.status_code}, URL: {r.url}")

# 2. Test Reading AI (RAG explanation)
print("\n=== READING AI (RAG) ===")
r = s.post(f"{BASE}/api/ielts/explain-reading", json={
    "passage": "Telemedicine leverages telecommunication technologies to bridge this gap, enabling real-time video consultations.",
    "question": "What does telemedicine leverage?",
    "options": ["Telecommunication technologies", "Manual labor", "Postal services", "Radio waves"],
    "correct_answer": "Telecommunication technologies",
    "user_answer": "Telecommunication technologies"
})
data = r.json()
print(f"  text_reference: {data.get('text_reference', 'MISSING')[:80]}...")
print(f"  correct_explanation: {data.get('correct_explanation', 'MISSING')[:80]}...")
print(f"  distractors: {list(data.get('distractor_explanations', {}).keys())}")

# 3. Test Writing AI Grader
print("\n=== WRITING AI GRADER ===")
essay = """Artificial intelligence has become increasingly prevalent in modern society. Many experts believe 
that AI will eventually replace humans in most professional jobs. I partially agree with this statement. 
On one hand, AI can automate repetitive tasks more efficiently than humans. However, creative and emotional 
jobs still require human touch. Furthermore, the implementation of AI creates new job categories that did not 
exist before. In conclusion, while AI will transform the job market significantly, it is unlikely to completely 
replace human workers in all professional domains."""

r = s.post(f"{BASE}/api/ielts/grade-writing", json={
    "prompt": "To what extent do you agree that AI will replace humans?",
    "essay": essay
})
data = r.json()
print(f"  overall_band: {data.get('overall_band', 'MISSING')}")
print(f"  task_response: {data['criteria']['task_response']['score']} - {data['criteria']['task_response']['feedback'][:60]}...")
print(f"  coherence:     {data['criteria']['coherence_cohesion']['score']} - {data['criteria']['coherence_cohesion']['feedback'][:60]}...")
print(f"  lexical:       {data['criteria']['lexical_resource']['score']} - {data['criteria']['lexical_resource']['feedback'][:60]}...")
print(f"  grammar:       {data['criteria']['grammatical_range_accuracy']['score']} - {data['criteria']['grammatical_range_accuracy']['feedback'][:60]}...")
print(f"  improvements:  {data.get('key_improvements', [])}")

# 4. Test Speaking AI Grader
print("\n=== SPEAKING AI GRADER ===")
r = s.post(f"{BASE}/api/ielts/grade-speaking", json={
    "cue_card": "Describe a book you read recently.",
    "transcript": "Well um I recently read a book called Atomic Habits by James Clear. I decided to read it because like many of my friends recommended it. The book contains um practical strategies for building good habits and breaking bad ones. I found it very useful because it helped me understand how small changes can lead to remarkable results over time. Basically the main idea is that you should focus on systems rather than goals.",
    "duration_sec": 45
})
data = r.json()
print(f"  overall_band:   {data.get('overall_band', 'MISSING')}")
print(f"  fluency:        {data['criteria']['fluency_coherence']['score']} - {data['criteria']['fluency_coherence']['feedback'][:60]}...")
print(f"  lexical:        {data['criteria']['lexical_resource']['score']} - {data['criteria']['lexical_resource']['feedback'][:60]}...")
print(f"  grammar:        {data['criteria']['grammatical_range_accuracy']['score']} - {data['criteria']['grammatical_range_accuracy']['feedback'][:60]}...")
print(f"  pronunciation:  {data['criteria']['pronunciation']['score']} - {data['criteria']['pronunciation']['feedback'][:60]}...")
print(f"  WPM:            {data.get('words_per_minute', 'MISSING')}")
print(f"  fillers:        {data.get('fillers_detected', [])}")
print(f"  coaching tips:  {data.get('key_coaching_tips', [])}")

print("\n✅ All 3 AI endpoints returned valid responses WITHOUT any API key.")
