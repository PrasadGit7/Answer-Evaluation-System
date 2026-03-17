"""Quick test: identical text should score ~98-99%, different text should score lower"""
from backend.evaluation_engine import EvaluationEngine

engine = EvaluationEngine()

model_text = (
    "Machine learning is a subset of artificial intelligence that enables systems "
    "to learn and improve from experience without being explicitly programmed. "
    "It focuses on the development of computer programs that can access data and "
    "use it to learn for themselves. The process begins with observations or data, "
    "such as examples, direct experience, or instruction, in order to look for "
    "patterns in data and make better decisions in the future."
)

# Test 1: Identical text
print("=== Test 1: Identical text ===")
r1 = engine.evaluate_single_question("Uploaded Question", model_text, model_text, max_marks=10)
print(f"Score: {r1['final_score']}% | Grade: {r1['grade']}")

# Test 2: Partial answer
student_partial = (
    "Machine learning is part of AI. It helps systems learn from data. "
    "Programs can access data and use patterns."
)
print("\n=== Test 2: Partial answer ===")
r2 = engine.evaluate_single_question("Uploaded Question", model_text, student_partial, max_marks=10)
print(f"Score: {r2['final_score']}% | Grade: {r2['grade']}")
print(f"  Semantic={r2['semantic_score']}, Keyword={r2['keyword_score']}, Relevance={r2['relevance_score']}")

# Test 3: Completely wrong answer
student_wrong = (
    "Photosynthesis is the process by which plants convert sunlight into energy. "
    "They use chlorophyll to absorb light and convert carbon dioxide into glucose."
)
print("\n=== Test 3: Completely wrong answer ===")
r3 = engine.evaluate_single_question("Uploaded Question", model_text, student_wrong, max_marks=10)
print(f"Score: {r3['final_score']}% | Grade: {r3['grade']}")
print(f"  Semantic={r3['semantic_score']}, Keyword={r3['keyword_score']}, Relevance={r3['relevance_score']}")
