import sqlite3
conn = sqlite3.connect('backend/database/app.db')
cursor = conn.cursor()
cursor.execute("SELECT deployment_id, project_id, repository, status FROM deployment WHERE deployment_id = '16c82ec69cb2';")
rows = cursor.fetchall()
for row in rows:
    print(row)
conn.close()