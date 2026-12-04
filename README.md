# AI SQL Generator

Ask your database in plain English. The AI writes the SQL, the system checks it, runs it on MySQL and explains it.

**Industrial Training Major Project**
Sneha | Reg. No: 12401147 | B.Tech CS&AI

## Features

- English (typed or spoken) to MySQL query using the Gemini API
- Live schema reading from MySQL, so it works with any database
- Plain-English explanation of every generated query
- Three-layer safety: prompt rules, sqlglot validation (single SELECT only), read-only MySQL user
- Automatic error correction (up to 2 retries) and follow-up questions
- Few-shot learning with TF-IDF and cosine similarity (scikit-learn)
- Dashboard, Data Explorer, History and Analytics, Schema pages
- Automatic charts, CSV export, dark mode

## Tech Stack

HTML, CSS, JavaScript, Chart.js | Python, FastAPI | MySQL 8.0 | Google Gemini API | scikit-learn | sqlglot

## Accuracy (execution accuracy)

| Test | Result |
|---|---|
| company_db, 30 questions | 29/30 = 96.7% |
| business_db, 40 questions, zero-shot | 38/40 = 95.0% |
| business_db, 40 questions, few-shot | 39/40 = 97.5% |

## How to run

1. Install Python 3.10+ and MySQL 8.0.
2. Create the virtual environment and install the libraries:
```
   python -m venv venv
   venv\Scripts\activate
   pip install fastapi uvicorn mysql-connector-python python-dotenv sqlglot google-genai scikit-learn
```
3. Create the database and the read-only user (enter your MySQL root password when asked):
```
   python backend\setup_user.py
   python backend\seed_db.py
```
4. Copy `backend/.env.example` to `backend/.env` and fill in your database password and Gemini API key.
5. Start the server and open http://127.0.0.1:8000/
```
   cd backend
   uvicorn main:app --reload
```

## Safety note

The app connects with a read-only database user and allows only a single SELECT statement, so it cannot modify or delete data.

## Limitations

Needs internet and the free API quota. Test sets are small. The sample data is randomly generated.