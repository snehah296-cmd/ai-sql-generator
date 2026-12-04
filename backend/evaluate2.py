import csv
import json
import os
import sys
import time
from decimal import Decimal

# Mode: "zero" = schema only, "few" = schema + retrieved examples
MODE = sys.argv[1] if len(sys.argv) > 1 else "few"
os.environ["FEWSHOT"] = "1" if MODE == "few" else "0"

from db import get_schema, run_query
from ai import generate_sql, fix_sql
from main import validate_sql

TESTS = [
    # ---- easy ----
    ("easy", "How many products are there?", "SELECT COUNT(*) FROM products"),
    ("easy", "List all category names", "SELECT category_name FROM categories"),
    ("easy", "How many employees work in the IT department?",
     "SELECT COUNT(*) FROM employees e JOIN departments d ON e.dept_id=d.dept_id WHERE d.dept_name='IT'"),
    ("easy", "Show products priced above 2000", "SELECT product_name FROM products WHERE price>2000"),
    ("easy", "How many orders were cancelled?", "SELECT COUNT(*) FROM orders WHERE status='Cancelled'"),
    ("easy", "What is the average price of all products?", "SELECT AVG(price) FROM products"),
    ("easy", "How many customers are from Pune?", "SELECT COUNT(*) FROM customers WHERE city='Pune'"),
    ("easy", "Show the cheapest product", "SELECT product_name FROM products ORDER BY price ASC LIMIT 1"),
    ("easy", "What is the highest salary?", "SELECT MAX(salary) FROM employees"),
    ("easy", "How many payments were made by UPI?", "SELECT COUNT(*) FROM payments WHERE method='UPI'"),
    ("easy", "List employees from Mumbai", "SELECT name FROM employees WHERE city='Mumbai'"),
    ("easy", "How many products are out of stock?", "SELECT COUNT(*) FROM products WHERE stock=0"),
    ("easy", "Show the most expensive product", "SELECT product_name FROM products ORDER BY price DESC LIMIT 1"),
    ("easy", "How many customers signed up in 2025?", "SELECT COUNT(*) FROM customers WHERE YEAR(signup_date)=2025"),
    # ---- medium ----
    ("medium", "Number of products in each category",
     "SELECT c.category_name, COUNT(*) FROM categories c JOIN products p ON c.category_id=p.category_id GROUP BY c.category_name"),
    ("medium", "Number of employees in each department",
     "SELECT d.dept_name, COUNT(*) FROM departments d JOIN employees e ON d.dept_id=e.dept_id GROUP BY d.dept_name"),
    ("medium", "Total payment amount for each payment method",
     "SELECT method, SUM(amount) FROM payments GROUP BY method"),
    ("medium", "Average product price in each category",
     "SELECT c.category_name, AVG(p.price) FROM categories c JOIN products p ON c.category_id=p.category_id GROUP BY c.category_name"),
    ("medium", "Top 5 products by total quantity sold",
     "SELECT p.product_name, SUM(oi.quantity) AS q FROM products p JOIN order_items oi ON p.product_id=oi.product_id GROUP BY p.product_id, p.product_name ORDER BY q DESC LIMIT 5"),
    ("medium", "Number of orders placed in each year",
     "SELECT YEAR(order_date), COUNT(*) FROM orders GROUP BY YEAR(order_date)"),
    ("medium", "How many different customers have placed at least one order?",
     "SELECT COUNT(DISTINCT customer_id) FROM orders"),
    ("medium", "What is the total stock of all products in the Sports category?",
     "SELECT SUM(p.stock) FROM products p JOIN categories c ON p.category_id=c.category_id WHERE c.category_name='Sports'"),
    ("medium", "How many orders were handled by employees from the Sales department?",
     "SELECT COUNT(*) FROM orders o JOIN employees e ON o.emp_id=e.emp_id JOIN departments d ON e.dept_id=d.dept_id WHERE d.dept_name='Sales'"),
    ("medium", "Average salary of employees in each city",
     "SELECT city, AVG(salary) FROM employees GROUP BY city"),
    ("medium", "How many order items contain more than 3 units?",
     "SELECT COUNT(*) FROM order_items WHERE quantity>3"),
    ("medium", "Total number of orders for each order status in 2026",
     "SELECT status, COUNT(*) FROM orders WHERE YEAR(order_date)=2026 GROUP BY status"),
    ("medium", "Total payment amount received in 2026",
     "SELECT SUM(amount) FROM payments WHERE YEAR(payment_date)=2026"),
    ("medium", "What is the average quantity per order item?", "SELECT AVG(quantity) FROM order_items"),
    # ---- hard ----
    ("hard", "Which product has the highest total value of order items (quantity times unit price)?",
     "SELECT p.product_name FROM products p JOIN order_items oi ON p.product_id=oi.product_id GROUP BY p.product_id, p.product_name ORDER BY SUM(oi.quantity*oi.unit_price) DESC LIMIT 1"),
    ("hard", "List the departments whose average salary is above 70000",
     "SELECT d.dept_name FROM departments d JOIN employees e ON d.dept_id=e.dept_id GROUP BY d.dept_id, d.dept_name HAVING AVG(e.salary)>70000"),
    ("hard", "How many products have been ordered more than 50 times?",
     "SELECT COUNT(*) FROM (SELECT product_id FROM order_items GROUP BY product_id HAVING COUNT(*)>50) t"),
    ("hard", "How many customers have a total spending above 50000 on non-cancelled orders?",
     "SELECT COUNT(*) FROM (SELECT o.customer_id FROM orders o JOIN order_items oi ON o.order_id=oi.order_id WHERE o.status<>'Cancelled' GROUP BY o.customer_id HAVING SUM(oi.quantity*oi.unit_price)>50000) t"),
    ("hard", "What is the average order value, where an order's value is the sum of its items (quantity times unit price)?",
     "SELECT AVG(v) FROM (SELECT SUM(quantity*unit_price) AS v FROM order_items GROUP BY order_id) x"),
    ("hard", "Which payment method has the highest total payment amount?",
     "SELECT method FROM payments GROUP BY method ORDER BY SUM(amount) DESC LIMIT 1"),
    ("hard", "How many orders have no payment record?",
     "SELECT COUNT(*) FROM orders o LEFT JOIN payments p ON o.order_id=p.order_id WHERE p.payment_id IS NULL"),
    ("hard", "How many employees earn more than the average salary of their own department?",
     "SELECT COUNT(*) FROM employees e WHERE salary > (SELECT AVG(salary) FROM employees e2 WHERE e2.dept_id=e.dept_id)"),
    ("hard", "What percentage of all orders are delivered?",
     "SELECT 100.0*SUM(status='Delivered')/COUNT(*) FROM orders"),
    ("hard", "Show the total quantity sold in each category",
     "SELECT c.category_name, SUM(oi.quantity) FROM categories c JOIN products p ON c.category_id=p.category_id JOIN order_items oi ON p.product_id=oi.product_id GROUP BY c.category_name"),
    ("hard", "How many customers have placed more than 5 orders?",
     "SELECT COUNT(*) FROM (SELECT customer_id FROM orders GROUP BY customer_id HAVING COUNT(*)>5) t"),
    ("hard", "Find the total payment amount for orders placed by customers from Delhi",
     "SELECT SUM(p.amount) FROM payments p JOIN orders o ON p.order_id=o.order_id JOIN customers c ON o.customer_id=c.customer_id WHERE c.city='Delhi'"),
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
    if len(gold_rows) != len(ai_rows):
        return False
    if not gold_rows:
        return True
    ai_cols = columns_of(ai_rows)
    return all(g in ai_cols for g in columns_of(gold_rows))


CHECKPOINT = f"checkpoint_{MODE}.json"


def run_one(question, gold_sql, schema):
    try:
        ai_sql, _ = generate_sql(question, schema)
        ok, reason = validate_sql(ai_sql)
        if not ok:
            return ai_sql, "BLOCKED"
        try:
            _, ai_rows = run_query(ai_sql)
        except Exception as e:
            ai_sql, _ = fix_sql(question, ai_sql, str(e), schema)
            _, ai_rows = run_query(ai_sql)
        _, gold_rows = run_query(gold_sql)
        return ai_sql, ("PASS" if same_result(gold_rows, ai_rows) else "FAIL")
    except Exception as e:
        print("   reason:", str(e)[:200])
        return str(e)[:120], "ERROR"


def main():
    print(f"MODE: {MODE}-shot | DB: {os.getenv('DB_NAME')}\n")
    schema = get_schema()

    done = {}
    if os.path.exists(CHECKPOINT):
        with open(CHECKPOINT, encoding="utf-8") as f:
            done = json.load(f)

    results = []
    for level, question, gold_sql in TESTS:
        if question in done and done[question][3] != "ERROR":
            results.append(tuple(done[question]))
            print(f"{done[question][3]:7} | {level:6} | {question}  (saved)")
            continue

        for attempt in range(3):
            ai_sql, status = run_one(question, gold_sql, schema)
            if status != "ERROR":
                break
            time.sleep(10)

        results.append((level, question, ai_sql, status))
        done[question] = [level, question, ai_sql, status]
        with open(CHECKPOINT, "w", encoding="utf-8") as f:
            json.dump(done, f)
        print(f"{status:7} | {level:6} | {question}")

        if len(results) >= 3 and all(r[3] == "ERROR" for r in results[-3:]):
            print("\nStopping: 3 errors in a row (internet or quota). Fix that, then run the same command again.")
            return
        time.sleep(4)

    total = len(results)
    passed = sum(1 for r in results if r[3] == "PASS")
    errors = sum(1 for r in results if r[3] == "ERROR")
    print(f"\n===== SUMMARY ({MODE}-shot) =====")
    for lvl in ("easy", "medium", "hard"):
        sub = [r for r in results if r[0] == lvl]
        p = sum(1 for r in sub if r[3] == "PASS")
        print(f"{lvl:6}: {p}/{len(sub)}")
    print(f"TOTAL : {passed}/{total} = {100 * passed / total:.1f}%   (errors: {errors})")

    out = f"eval_{MODE}.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["level", "question", "generated_sql", "result"])
        w.writerows(results)
    print("Saved", out)


if __name__ == "__main__":
    main()
