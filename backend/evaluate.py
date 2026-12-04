import csv
import time
from decimal import Decimal

from db import get_schema, run_query
from ai import generate_sql, fix_sql
from main import validate_sql

TESTS = [
    ("easy", "How many employees are there?", "SELECT COUNT(*) FROM employees"),
    ("easy", "Show all department names", "SELECT dept_name FROM departments"),
    ("easy", "List names of employees from Ludhiana", "SELECT name FROM employees WHERE city='Ludhiana'"),
    ("easy", "Show employees with salary above 50000", "SELECT name FROM employees WHERE salary>50000"),
    ("easy", "Which employee has the highest salary?", "SELECT name FROM employees ORDER BY salary DESC LIMIT 1"),
    ("easy", "What is the average salary of all employees?", "SELECT AVG(salary) FROM employees"),
    ("easy", "Show all customers from Delhi", "SELECT name FROM customers WHERE city='Delhi'"),
    ("easy", "How many orders are delivered?", "SELECT COUNT(*) FROM orders WHERE status='Delivered'"),
    ("easy", "What is the total amount of all orders?", "SELECT SUM(amount) FROM orders"),
    ("easy", "Show the email of Royal Mart", "SELECT email FROM customers WHERE name='Royal Mart'"),
    ("easy", "List employees hired after 2021-01-01", "SELECT name FROM employees WHERE hire_date > '2021-01-01'"),
    ("easy", "How many customers are from Ludhiana?", "SELECT COUNT(*) FROM customers WHERE city='Ludhiana'"),
    ("medium", "Average salary of each department",
     "SELECT d.dept_name, AVG(e.salary) FROM departments d JOIN employees e ON d.dept_id=e.dept_id GROUP BY d.dept_name"),
    ("medium", "Number of employees in each city", "SELECT city, COUNT(*) FROM employees GROUP BY city"),
    ("medium", "Count of orders by status", "SELECT status, COUNT(*) FROM orders GROUP BY status"),
    ("medium", "Total order amount per customer",
     "SELECT c.name, SUM(o.amount) FROM customers c JOIN orders o ON c.customer_id=o.customer_id GROUP BY c.name"),
    ("medium", "Show employee names with their department names",
     "SELECT e.name, d.dept_name FROM employees e JOIN departments d ON e.dept_id=d.dept_id"),
    ("medium", "Total salary paid by each department",
     "SELECT d.dept_name, SUM(e.salary) FROM departments d JOIN employees e ON d.dept_id=e.dept_id GROUP BY d.dept_name"),
    ("medium", "Show order ids placed in March 2024",
     "SELECT order_id FROM orders WHERE order_date BETWEEN '2024-03-01' AND '2024-03-31'"),
    ("medium", "What is the average amount of delivered orders?", "SELECT AVG(amount) FROM orders WHERE status='Delivered'"),
    ("medium", "Which employees work in the IT department?",
     "SELECT e.name FROM employees e JOIN departments d ON e.dept_id=d.dept_id WHERE d.dept_name='IT'"),
    ("medium", "Show the employee with the earliest hire date", "SELECT name FROM employees ORDER BY hire_date ASC LIMIT 1"),
    ("hard", "Which customers have placed delivered orders above 20000?",
     "SELECT DISTINCT c.name FROM customers c JOIN orders o ON c.customer_id=o.customer_id WHERE o.status='Delivered' AND o.amount>20000"),
    ("hard", "Show the name and amount of cancelled orders with the customer name",
     "SELECT c.name, o.amount FROM customers c JOIN orders o ON c.customer_id=o.customer_id WHERE o.status='Cancelled'"),
    ("hard", "Which customer has spent the most on delivered orders?",
     "SELECT c.name FROM customers c JOIN orders o ON c.customer_id=o.customer_id WHERE o.status='Delivered' GROUP BY c.customer_id, c.name ORDER BY SUM(o.amount) DESC LIMIT 1"),
    ("hard", "Show the top 3 highest paid employees with their department names",
     "SELECT e.name, d.dept_name FROM employees e JOIN departments d ON e.dept_id=d.dept_id ORDER BY e.salary DESC LIMIT 3"),
    ("hard", "Which department has the highest average salary?",
     "SELECT d.dept_name FROM departments d JOIN employees e ON d.dept_id=e.dept_id GROUP BY d.dept_id, d.dept_name ORDER BY AVG(e.salary) DESC LIMIT 1"),
    ("hard", "List customers who have not placed any orders",
     "SELECT name FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)"),
    ("hard", "Show employees earning more than the average salary",
     "SELECT name FROM employees WHERE salary > (SELECT AVG(salary) FROM employees)"),
    ("hard", "What is the total amount of orders from customers in Delhi?",
     "SELECT SUM(o.amount) FROM orders o JOIN customers c ON o.customer_id=c.customer_id WHERE c.city='Delhi'"),
]


def norm(v):
    if v is None:
        return "None"
    if isinstance(v, (int, float, Decimal)):
        return f"{float(v):.2f}"
    return str(v)


def columns_of(rows):
    if not rows:
        return []
    return [tuple(sorted(norm(r[i]) for r in rows)) for i in range(len(rows[0]))]


def same_result(gold_rows, ai_rows):
    """Match if the row count is equal and every correct column appears in the AI result."""
    if len(gold_rows) != len(ai_rows):
        return False
    if not gold_rows:
        return True
    ai_cols = columns_of(ai_rows)
    return all(g in ai_cols for g in columns_of(gold_rows))


def main():
    schema = get_schema()
    results = []
    for level, question, gold_sql in TESTS:
        ai_sql, status = "", "FAIL"
        try:
            ai_sql, _ = generate_sql(question, schema)
            ok, reason = validate_sql(ai_sql)
            if not ok:
                status = "BLOCKED"
            else:
                try:
                    _, ai_rows = run_query(ai_sql)
                except Exception as e:
                    ai_sql, _ = fix_sql(question, ai_sql, str(e), schema)
                    _, ai_rows = run_query(ai_sql)
                _, gold_rows = run_query(gold_sql)
                status = "PASS" if same_result(gold_rows, ai_rows) else "FAIL"
        except Exception as e:
            status = "ERROR"
            ai_sql = str(e)[:120]
        results.append((level, question, ai_sql, status))
        print(f"{status:7} | {level:6} | {question}")
        time.sleep(4)  # stay under the per-minute limit

    total = len(results)
    passed = sum(1 for r in results if r[3] == "PASS")
    print("\n===== SUMMARY =====")
    for lvl in ("easy", "medium", "hard"):
        sub = [r for r in results if r[0] == lvl]
        p = sum(1 for r in sub if r[3] == "PASS")
        print(f"{lvl:6}: {p}/{len(sub)}")
    print(f"TOTAL : {passed}/{total} = {100 * passed / total:.1f}%")

    with open("evaluation_results.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["level", "question", "generated_sql", "result"])
        w.writerows(results)
    print("Saved evaluation_results.csv")


if __name__ == "__main__":
    main()