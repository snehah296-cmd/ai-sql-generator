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
- **History & Analytics:** Track previous questions, generated queries, and query statistics.
- **Smart Visualizations:** Automatically generates charts for suitable aggregate results.
- **CSV Export:** Export query results for further analysis.
- **Dark Mode:** Switch between light and dark themes.

## Tech Stack

HTML, CSS, JavaScript, Chart.js | Python, FastAPI | MySQL 8.0 | Google Gemini API | scikit-learn | sqlglot

 Technology | Purpose |
|---|---|
| Python | Backend development |
| FastAPI | REST API development |
| HTML | Frontend structure |
| CSS | Styling and responsive design |
| JavaScript | Frontend functionality |
| MySQL 8.0 | Database management |
| Google Gemini LLM | AI-powered SQL generation |
| SQLGlot | SQL validation and safety |
| TF-IDF | Selecting relevant examples for few-shot prompting |
| MySQL Workbench | Database design and management |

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






---

## 🏗️ System Architecture

The application follows this workflow:

1. User enters a question in natural language.
2. FastAPI receives the question.
3. The live MySQL schema is retrieved.
4. Gemini AI generates an appropriate SQL query.
5. SQLGlot validates the generated query.
6. The validated query executes against MySQL using read-only database permissions.
7. Results are returned as tables, charts, and plain-English explanations.

**Architecture Flow:**

`User → Frontend → FastAPI → Gemini AI → SQLGlot Validation → MySQL → Results`

---

## 🔐 Database Security

The application implements three layers of protection:

1. **Prompt-Level Protection:** Instructs the AI to generate only SELECT queries.
2. **SQL Validation:** SQLGlot checks that only a single SELECT query is allowed.
3. **Database-Level Protection:** Uses a database account with SELECT-only permissions.

These layers help prevent accidental modification or deletion of database records.

---

## 📸 Project Screenshots

### 1. Dashboard
![Dashboard](screenshots/dashboard.png)

### 2. Business Analytics
![Analytics](screenshots/analytics.png)

### 3. Dashboard Analytics – Department Salary
![Salary Analytics](screenshots/database.png)



### 4. Data Explore –
![Data Analytics](screenshots/data-explprer.jpg)


### 5. Ask AI–
![Ask AI](screenshots/ask-ai.png)

### 6. Generate sql–
![Generate sql](screenshots/generate-sql.png)

### 7. Result–
![Result](screenshots/results.png)

### 8. History & Analytics–
![History & Analytics](screenshots/history-and-analytics.jpg)

### 9. History –
![History ](screenshots/history2.jpg)

### 10. Database –
![Database ](screenshots/database.png)





---

## 📊 Performance Results

The project was tested using natural-language questions of different difficulty levels.

| Test Dataset | Accuracy |
|---|---:|
| Company Database – 30 Questions | 96.7% |
| Business Database – Zero-shot, 40 Questions | 95.0% |
| Business Database – Few-shot, 40 Questions | 97.5% |

*These results are from the project's recorded test sets and are not a guarantee of accuracy on every database or question.*

---

## 📂 Main API Endpoints

| Endpoint | Purpose |
|---|---|
| `/ask` | Generate and execute SQL queries |
| `/schema` | Retrieve database schema |
| `/history` | Access query history |
| `/api/dashboard` | Dashboard analytics |
| `/api/tables` | Retrieve database tables |
| `/api/stats` | Retrieve query statistics |

---

## ⚙️ Requirements

- Python
- MySQL Server 8.0
- MySQL Workbench
- Google Gemini API key
- Required Python dependencies
- Internet connection for AI API access

### Setup Instructions

1. Clone the repository:

   ```bash
   git clone https://github.com/snehah296-cmd/AI-SQL-Generator.git
   ```

2. Open the project folder.

3. Install the dependencies listed in the project's requirements file.

4. Configure your MySQL database connection.

5. Configure your Gemini API key.

6. Start the FastAPI application using the project's configured startup command.

7. Open the application