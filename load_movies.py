import psycopg2
from datetime import datetime

conn = psycopg2.connect(
    dbname="movie_recommender",
    user="postgres",
    password="Rutuja",
    host="localhost",
    port="5432"
)
cur = conn.cursor()

with open(r"ml-100k\u.item", encoding='latin-1') as f:
    for line in f:
        fields = line.strip().split('|')
        movie_id = int(fields[0])
        title = fields[1]
        
        # Handle blank release dates
        release_date_str = fields[2]
        release_date = None
        if release_date_str:
            release_date = datetime.strptime(release_date_str, "%d-%b-%Y").date()
        
        imdb_url = fields[4]
        
        # Genre flags
        genres = list(map(int, fields[5:]))  # 19 flags
        action = bool(genres[0])   # Example: if first flag is "Action"
        comedy = bool(genres[4])   # Example: 5th flag is "Comedy"
        drama = bool(genres[7])    # Example: 8th flag is "Drama"

        cur.execute("""
            INSERT INTO movies (movie_id, title, release_date, imdb_url, action, comedy, drama)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (movie_id) DO NOTHING;
        """, (movie_id, title, release_date, imdb_url, action, comedy, drama))

conn.commit()
cur.close()
conn.close()

print("Movies loaded successfully.")
