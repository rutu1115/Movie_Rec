import psycopg2

# Connect to your database
conn = psycopg2.connect(
    dbname="movie_recommender",
    user="postgres",
    password="Rutuja",
    host="localhost",   # or your DB host
    port="5432"         # default for PostgreSQL
)
cur = conn.cursor()

# Open the u.user file and insert records
with open(r"ml-100k\u.user", encoding='latin-1') as f:
    for line in f:
        fields = line.strip().split('|')
        user_id = int(fields[0])
        age = int(fields[1])
        gender = fields[2]
        occupation = fields[3]
        zip_code = fields[4]

        cur.execute("""
            INSERT INTO users VALUES (%s,%s,%s,%s,%s)
            ON CONFLICT (user_id) DO NOTHING;
        """, (user_id, age, gender, occupation, zip_code))

conn.commit()
cur.close()
conn.close()

print("Users table loaded successfully.")
