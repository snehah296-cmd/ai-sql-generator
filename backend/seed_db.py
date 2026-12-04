import random
import getpass
from datetime import date, timedelta
import mysql.connector

random.seed(42)

password = getpass.getpass("Enter MySQL root password: ")
conn = mysql.connector.connect(host="localhost", user="root", password=password)
cur = conn.cursor()

cur.execute("DROP DATABASE IF EXISTS business_db")
cur.execute("CREATE DATABASE business_db")
cur.execute("USE business_db")

SCHEMA = [
    """CREATE TABLE departments (
        dept_id INT PRIMARY KEY AUTO_INCREMENT,
        dept_name VARCHAR(50) NOT NULL)""",
    """CREATE TABLE employees (
        emp_id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) NOT NULL,
        dept_id INT,
        salary DECIMAL(10,2),
        hire_date DATE,
        city VARCHAR(50),
        FOREIGN KEY (dept_id) REFERENCES departments(dept_id))""",
    """CREATE TABLE customers (
        customer_id INT PRIMARY KEY AUTO_INCREMENT,
        name VARCHAR(100) NOT NULL,
        city VARCHAR(50),
        email VARCHAR(100),
        signup_date DATE)""",
    """CREATE TABLE categories (
        category_id INT PRIMARY KEY AUTO_INCREMENT,
        category_name VARCHAR(50) NOT NULL)""",
    """CREATE TABLE products (
        product_id INT PRIMARY KEY AUTO_INCREMENT,
        product_name VARCHAR(100) NOT NULL,
        category_id INT,
        price DECIMAL(10,2),
        stock INT,
        FOREIGN KEY (category_id) REFERENCES categories(category_id))""",
    """CREATE TABLE orders (
        order_id INT PRIMARY KEY AUTO_INCREMENT,
        customer_id INT,
        emp_id INT,
        order_date DATE,
        status VARCHAR(20),
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
        FOREIGN KEY (emp_id) REFERENCES employees(emp_id))""",
    """CREATE TABLE order_items (
        item_id INT PRIMARY KEY AUTO_INCREMENT,
        order_id INT,
        product_id INT,
        quantity INT,
        unit_price DECIMAL(10,2),
        FOREIGN KEY (order_id) REFERENCES orders(order_id),
        FOREIGN KEY (product_id) REFERENCES products(product_id))""",
    """CREATE TABLE payments (
        payment_id INT PRIMARY KEY AUTO_INCREMENT,
        order_id INT,
        payment_date DATE,
        amount DECIMAL(10,2),
        method VARCHAR(20),
        FOREIGN KEY (order_id) REFERENCES orders(order_id))""",
]
for stmt in SCHEMA:
    cur.execute(stmt)

FIRST = ["Aarav", "Vivaan", "Aditya", "Arjun", "Rohan", "Karan", "Rahul", "Amit", "Neha", "Priya",
         "Simran", "Pooja", "Anjali", "Riya", "Sneha", "Kavya", "Manav", "Harpreet", "Gurpreet", "Jaspreet"]
LAST = ["Sharma", "Singh", "Verma", "Gupta", "Mehta", "Kaur", "Kumar", "Jain", "Malhotra", "Bansal",
        "Chopra", "Arora", "Bhatia", "Sethi", "Gill", "Sandhu", "Joshi", "Patel", "Reddy", "Nair"]
CITIES = ["Ludhiana", "Chandigarh", "Delhi", "Mumbai", "Amritsar", "Jaipur", "Pune",
          "Bengaluru", "Kolkata", "Hyderabad"]


def rand_date(start, end):
    return start + timedelta(days=random.randint(0, (end - start).days))


def rand_name():
    return f"{random.choice(FIRST)} {random.choice(LAST)}"


# departments
DEPTS = ["Sales", "IT", "HR", "Finance", "Marketing", "Support", "Operations", "Logistics"]
cur.executemany("INSERT INTO departments (dept_name) VALUES (%s)", [(d,) for d in DEPTS])

# employees (40)
emps = [(rand_name(), random.randint(1, len(DEPTS)), random.randrange(30000, 120000, 1000),
         rand_date(date(2018, 1, 1), date(2025, 12, 31)), random.choice(CITIES)) for _ in range(40)]
cur.executemany("INSERT INTO employees (name, dept_id, salary, hire_date, city) VALUES (%s,%s,%s,%s,%s)", emps)

# customers (200)
custs = []
for i in range(200):
    n = rand_name()
    email = n.lower().replace(" ", ".") + str(i + 1) + "@mail.com"
    custs.append((n, random.choice(CITIES), email, rand_date(date(2023, 1, 1), date(2026, 6, 30))))
cur.executemany("INSERT INTO customers (name, city, email, signup_date) VALUES (%s,%s,%s,%s)", custs)

# categories and products (6 x 8 = 48)
CATALOG = {
    "Electronics": [("Wireless Earbuds", 2499), ("Smart Watch", 4999), ("Bluetooth Speaker", 1999),
                    ("Power Bank", 1299), ("Laptop Stand", 899), ("Webcam", 2199),
                    ("Gaming Mouse", 1499), ("USB Hub", 799)],
    "Clothing": [("Cotton T-Shirt", 599), ("Denim Jeans", 1799), ("Winter Jacket", 3299),
                 ("Formal Shirt", 1299), ("Running Shorts", 699), ("Hoodie", 1599),
                 ("Kurta", 1199), ("Sports Socks", 249)],
    "Home & Kitchen": [("Non-stick Pan", 1099), ("Mixer Grinder", 3499), ("Water Bottle", 399),
                       ("Bedsheet Set", 1499), ("Wall Clock", 699), ("Pressure Cooker", 1899),
                       ("Dinner Set", 2599), ("LED Lamp", 549)],
    "Books": [("Python Programming", 599), ("Data Structures", 749), ("Machine Learning Basics", 899),
              ("Database Systems", 799), ("Fiction Novel", 349), ("Self Help Book", 399),
              ("History of India", 499), ("Maths Workbook", 299)],
    "Sports": [("Cricket Bat", 2199), ("Football", 899), ("Yoga Mat", 699), ("Dumbbell Set", 2499),
               ("Badminton Racket", 1299), ("Skipping Rope", 199), ("Cycling Helmet", 1599),
               ("Gym Bag", 999)],
    "Beauty": [("Face Wash", 249), ("Moisturizer", 449), ("Sunscreen", 399), ("Shampoo", 349),
               ("Perfume", 1299), ("Hair Oil", 299), ("Lip Balm", 149), ("Face Serum", 799)],
}
cur.executemany("INSERT INTO categories (category_name) VALUES (%s)", [(c,) for c in CATALOG])

products = []
for cat_id, (cat, items) in enumerate(CATALOG.items(), start=1):
    for name, price in items:
        products.append((name, cat_id, price, random.randint(0, 200)))
cur.executemany("INSERT INTO products (product_name, category_id, price, stock) VALUES (%s,%s,%s,%s)", products)
prices = {i + 1: p[2] for i, p in enumerate(products)}

# orders (1000), order_items, payments
STATUSES = ["Delivered", "Pending", "Shipped", "Cancelled"]
WEIGHTS = [70, 10, 10, 10]
METHODS = ["UPI", "Card", "Cash", "NetBanking"]

orders, items, payments = [], [], []
for oid in range(1, 1001):
    odate = rand_date(date(2025, 1, 1), date(2026, 10, 31))
    status = random.choices(STATUSES, WEIGHTS)[0]
    orders.append((random.randint(1, 200), random.randint(1, 40), odate, status))
    total = 0
    for pid in random.sample(range(1, len(products) + 1), random.randint(1, 4)):
        qty = random.randint(1, 5)
        items.append((oid, pid, qty, prices[pid]))
        total += qty * prices[pid]
    if status in ("Delivered", "Shipped"):
        payments.append((oid, odate + timedelta(days=random.randint(0, 3)), total, random.choice(METHODS)))

cur.executemany("INSERT INTO orders (customer_id, emp_id, order_date, status) VALUES (%s,%s,%s,%s)", orders)
cur.executemany("INSERT INTO order_items (order_id, product_id, quantity, unit_price) VALUES (%s,%s,%s,%s)", items)
cur.executemany("INSERT INTO payments (order_id, payment_date, amount, method) VALUES (%s,%s,%s,%s)", payments)

cur.execute("GRANT SELECT ON business_db.* TO 'ai_user'@'localhost'")
cur.execute("FLUSH PRIVILEGES")
conn.commit()

for t in ["departments", "employees", "customers", "categories", "products", "orders", "order_items", "payments"]:
    cur.execute(f"SELECT COUNT(*) FROM {t}")
    print(f"{t:12}: {cur.fetchone()[0]} rows")

cur.close()
conn.close()
print("business_db is ready.")