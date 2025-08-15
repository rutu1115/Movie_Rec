import psycopg2
from datetime import datetime

# Connect to your database
conn = psycopg2.connect(
    dbname="movie_recommender",
    user="postgres",
    password="Rutuja",
    host="localhost",   # or your DB host
    port="5432"         # default for PostgreSQL
)
cur = conn.cursor()

with open(r"ml-100k\u.data", encoding='latin-1') as f:
    for line in f:
        user_id, movie_id, rating, ts = line.strip().split('\t')
        rating_time = datetime.fromtimestamp(int(ts))  # convert to Python datetime
        
        cur.execute("""
            INSERT INTO ratings (user_id, movie_id, rating, rating_timestamp)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (user_id, movie_id) 
            DO UPDATE
            SET rating = EXCLUDED.rating,
                rating_timestamp = EXCLUDED.rating_timestamp;
        """, (user_id, movie_id, rating, datetime.now()))
        
conn.commit()
cur.close()
conn.close()

print("ratings table loaded successfully.")
