import os
import json
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

DEFAULT_MODELS = (
    "gemini-3.8-flash,gemini-3.7-flash,gemini-3.6-flash,gemini-3.5-flash,"
    "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemma-4-31b-it"
)
MODELS = [m.strip() for m in os.getenv("MODELS", DEFAULT_MODELS).split(",") if m.strip()]
SKIP = set()


def call_ai(prompt):
    """Tries each model in order. Quota finished or missing model -> next model."""
    last_error = None
    for model in MODELS:
        if model in SKIP:
            continue
        for attempt in range(2):
            try:
                response = client.models.generate_content(model=model, contents=prompt)
                return response.text
            except Exception as e:
                last_error = e
                msg = str(e)
                if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "404" in msg:
                    SKIP.add(model)
                    break
                if "503" in msg or "UNAVAILABLE" in msg:
                    time.sleep(2)
                    continue
                break
    raise RuntimeError(f"All AI models are busy or out of quota. Last error: {last_error}")


def clean_sql(text):
    text = text.strip()
    text = text.replace("```sql", "").replace("```", "")
    return text.strip().rstrip(";") + ";"


def parse_reply(text):
    """Splits the reply into (sql, explanation)."""
    text = text.replace("```sql", "").replace("```", "").strip()
    explanation = ""
    if "EXPLANATION:" in text:
        sql_part, explanation = text.split("EXPLANATION:", 1)
    else:
        sql_part = text
    sql_part = sql_part.replace("SQL:", "").strip()
    return clean_sql(sql_part), explanation.strip()


RULES = """Rules:
- Use only the tables and columns listed in the schema.
- Generate only ONE SELECT query. Never use INSERT, UPDATE, DELETE, DROP or ALTER.
- Use LIMIT 100 unless the question asks for a specific number.
- If the question asks for "the most", "the highest", "the lowest", "the top one" or "which one", return only that single row using ORDER BY ... LIMIT 1.
- Reply in exactly this format and nothing else:
SQL: <the query on one line>
EXPLANATION: <2 simple sentences for a non-technical person>"""


# ---------- Few-shot learning: retrieve similar solved examples (TF-IDF + cosine similarity) ----------
# The example bank is written for business_db, so it is switched on only for that database.
USE_FEWSHOT = os.getenv("FEWSHOT", "1") == "1" and os.getenv("DB_NAME") == "business_db"
_examples = []
_vectorizer = None
_matrix = None


def _load_examples():
    global _examples, _vectorizer, _matrix
    if not USE_FEWSHOT:
        return
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "examples.json")
        with open(path, encoding="utf-8") as f:
            _examples = json.load(f)
        _vectorizer = TfidfVectorizer(ngram_range=(1, 2))
        _matrix = _vectorizer.fit_transform([e["question"] for e in _examples])
    except Exception as e:
        print("Few-shot disabled:", e)
        _examples = []


_load_examples()


def similar_examples(question, k=3):
    """Returns the k most similar solved examples as prompt text."""
    if not _examples:
        return ""
    from sklearn.metrics.pairwise import cosine_similarity
    scores = cosine_similarity(_vectorizer.transform([question]), _matrix)[0]
    top = [i for i in scores.argsort()[::-1][:k] if scores[i] > 0.1]
    if not top:
        return ""
    text = "Solved examples of similar questions (follow their style):\n"
    for i in top:
        text += f"Q: {_examples[i]['question']}\nSQL: {_examples[i]['sql']}\n\n"
    return text


def generate_sql(question, schema, context=""):
    examples = similar_examples(question)
    prompt = f"""You are an expert MySQL 8.0 developer.
Convert the user's question into a MySQL query.

Database schema:
{schema}

{examples}{RULES}

{context}
Question: {question}"""
    return parse_reply(call_ai(prompt))


def fix_sql(question, bad_sql, error, schema):
    prompt = f"""You are an expert MySQL 8.0 developer.
This SQL query failed. Fix it.

Database schema:
{schema}

Question: {question}
Failed SQL: {bad_sql}
MySQL error: {error}

{RULES}"""
    return parse_reply(call_ai(prompt))


if __name__ == "__main__":
    from db import get_schema

    q = "Top 5 customers by total spending"
    print("Few-shot enabled:", bool(_examples))
    print(similar_examples(q))
    sql, explanation = generate_sql(q, get_schema())
    print("SQL:", sql)
    print("Explanation:", explanation)