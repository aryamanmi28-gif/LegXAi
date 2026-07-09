import mysql.connector

conn = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Arya@2816",
    database="LegXAI"
)

cursor = conn.cursor()

print("Connected to LegXAI Database successfully!")
