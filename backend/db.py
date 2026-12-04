import os
import mysql.connector
from dotenv import load_dotenv

load_dotenv()


def get_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


def get_schema():
    """Reads all tables and columns automatically and returns them as text."""
    conn = get_connection()
    cursor = conn.cursor()
    db_name = os.getenv("DB_NAME")

    cursor.execute(
        """
        SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = %s
        ORDER BY TABLE_NAME, ORDINAL_POSITION
        """,
        (db_name,),
    )

    tables = {}
    for table, column, col_type, key in cursor.fetchall():
        label = f"{column} ({col_type})"
        if key == "PRI":
            label += " PRIMARY KEY"
        elif key == "MUL":
            label += " FOREIGN KEY"
        tables.setdefault(table, []).append(label)

    cursor.close()
    conn.close()

    schema_text = ""
    for table, cols in tables.items():
        schema_text += f"Table {table}: " + ", ".join(cols) + "\n"
    return schema_text


def run_query(sql):
    """Runs a SQL query and returns column names and rows."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(sql)
    columns = [col[0] for col in cursor.description]
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return columns, rows


if __name__ == "__main__":
    print("SCHEMA:")
    print(get_schema())
    print("TEST QUERY:")
    print(run_query("SELECT * FROM employees LIMIT 3"))