import getpass
import mysql.connector

password = getpass.getpass("Enter MySQL root password: ")
conn = mysql.connector.connect(host="localhost", user="root", password=password)
cur = conn.cursor()
cur.execute("DROP USER IF EXISTS 'ai_user'@'localhost'")
cur.execute("CREATE USER 'ai_user'@'localhost' IDENTIFIED BY 'StrongPass@123'")
conn.commit()
print("ai_user created")
cur.close()
conn.close()