import sqlite3

conn = sqlite3.connect("salesacademy.db")
cursor = conn.cursor()

cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
print("Таблиці в базі:", cursor.fetchall())

try:
    cursor.execute("SELECT * FROM users;")
    print("Вміст таблиці user:", cursor.fetchall())
except Exception as e:
    print("Помилка при запиті:", e)

conn.close()