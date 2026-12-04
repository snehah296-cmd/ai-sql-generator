from main import validate_sql

tests = [
    "SELECT * FROM employees;",
    "SELECT name FROM employees WHERE city = 'Delhi';",
    "DELETE FROM orders WHERE order_id = 1;",
    "DROP TABLE orders;",
    "UPDATE employees SET salary = 0;",
    "INSERT INTO departments (dept_name) VALUES ('X');",
    "SELECT * FROM employees; DROP TABLE orders;",
    "SELECT * FROM employees INTO OUTFILE 'C:/x.txt';",
]

for sql in tests:
    ok, reason = validate_sql(sql)
    print(("ALLOWED" if ok else "BLOCKED"), "|", sql, "|", reason)