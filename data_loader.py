# data_loader.py - Script to load MovieLens 100K dataset into PostgreSQL
import pandas as pd
import psycopg2
import psycopg2.extras
from datetime import datetime
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': 'movie_recommender',
    'user': 'postgres',
    'password': 'Rutuja'
}

def create_connection():
    """Create database connection"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        return conn
    except Exception as e:
        logger.error(f"Database connection error: {e}")
        return None

def load_movies_data(file_path):
    """Load movies data from u.item file"""
    logger.info("Loading movies data...")
    
    # Column names for u.item file
    columns = [
        'movie_id', 'title', 'release_date', 'video_release_date', 'imdb_url',
        'unknown', 'action', 'adventure', 'animation', 'children', 'comedy',
        'crime', 'documentary', 'drama', 'fantasy', 'film_noir', 'horror',
        'musical', 'mystery', 'romance', 'sci_fi', 'thriller', 'war', 'western'
    ]
    
    try:
        # Read the file with proper encoding and separator
        df = pd.read_csv(file_path, sep='|', names=columns, encoding='latin1')
        
        # Convert release_date to proper date format
        df['release_date'] = pd.to_datetime(df['release_date'], format='%d-%b-%Y', errors='coerce')
        
        # Convert boolean columns
        genre_columns = ['unknown', 'action', 'adventure', 'animation', 'children', 'comedy',
                        'crime', 'documentary', 'drama', 'fantasy', 'film_noir', 'horror',
                        'musical', 'mystery', 'romance', 'sci_fi', 'thriller', 'war', 'western']
        
        for col in genre_columns:
            df[col] = df[col].astype(bool)
        
        # Drop video_release_date as we don't need it
        df = df.drop('video_release_date', axis=1)
        
        logger.info(f"Loaded {len(df)} movies")
        return df
        
    except Exception as e:
        logger.error(f"Error loading movies data: {e}")
        return None

def load_ratings_data(file_path):
    """Load ratings data from u.data file"""
    logger.info("Loading ratings data...")
    
    try:
        # Column names for u.data file
        columns = ['user_id', 'movie_id', 'rating', 'timestamp']
        
        df = pd.read_csv(file_path, sep='\t', names=columns)
        
        # Convert timestamp to datetime
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
        
        logger.info(f"Loaded {len(df)} ratings")
        return df
        
    except Exception as e:
        logger.error(f"Error loading ratings data: {e}")
        return None

def load_users_data(file_path):
    """Load users data from u.user file"""
    logger.info("Loading users data...")
    
    try:
        # Column names for u.user file
        columns = ['user_id', 'age', 'gender', 'occupation', 'zip_code']
        
        df = pd.read_csv(file_path, sep='|', names=columns)
        
        logger.info(f"Loaded {len(df)} users")
        return df
        
    except Exception as e:
        logger.error(f"Error loading users data: {e}")
        return None

def insert_movies_to_db(movies_df):
    """Insert movies data into PostgreSQL"""
    conn = create_connection()
    if not conn:
        return False
    
    try:
        cur = conn.cursor()
        
        logger.info("Inserting movies into database...")
        
        # Clear existing movies data
        cur.execute("DELETE FROM recommendations")
        cur.execute("DELETE FROM user_feedback")
        cur.execute("DELETE FROM ratings")
        cur.execute("DELETE FROM movies")
        
        # Insert movies
        for _, row in movies_df.iterrows():
            cur.execute('''
                INSERT INTO movies (
                    movie_id, title, release_date, imdb_url, unknown, action,
                    adventure, animation, children, comedy, crime, documentary,
                    drama, fantasy, film_noir, horror, musical, mystery,
                    romance, sci_fi, thriller, war, western
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            ''', (
                row['movie_id'], row['title'], row['release_date'],
                row['imdb_url'], row['unknown'], row['action'],
                row['adventure'], row['animation'], row['children'],
                row['comedy'], row['crime'], row['documentary'],
                row['drama'], row['fantasy'], row['film_noir'],
                row['horror'], row['musical'], row['mystery'],
                row['romance'], row['sci_fi'], row['thriller'],
                row['war'], row['western']
            ))
        
        conn.commit()
        logger.info(f"Successfully inserted {len(movies_df)} movies")
        return True
        
    except Exception as e:
        logger.error(f"Error inserting movies: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def insert_demo_users_to_db(users_df):
    """Insert demo users data into PostgreSQL"""
    conn = create_connection()
    if not conn:
        return False
    
    try:
        cur = conn.cursor()
        
        logger.info("Inserting demo users into database...")
        
        # Create demo users based on original dataset
        from werkzeug.security import generate_password_hash
        
        demo_users = []
        for i in range(1, min(21, len(users_df) + 1)):  # Create 20 demo users
            demo_users.append({
                'username': f'demo_user_{i}',
                'email': f'demo{i}@example.com',
                'password_hash': generate_password_hash('password123')
            })
        
        for user in demo_users:
            cur.execute('''
                INSERT INTO users (username, email, password_hash)
                VALUES (%s, %s, %s)
                ON CONFLICT (username) DO NOTHING
            ''', (user['username'], user['email'], user['password_hash']))
        
        conn.commit()
        logger.info(f"Successfully created {len(demo_users)} demo users")
        return True
        
    except Exception as e:
        logger.error(f"Error inserting demo users: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def insert_ratings_to_db(ratings_df):
    """Insert sample ratings data into PostgreSQL"""
    conn = create_connection()
    if not conn:
        return False
    
    try:
        cur = conn.cursor()
        
        logger.info("Inserting sample ratings into database...")
        
        # Get existing user IDs from our users table
        cur.execute("SELECT user_id FROM users ORDER BY user_id LIMIT 20")
        our_user_ids = [row[0] for row in cur.fetchall()]
        
        if not our_user_ids:
            logger.warning("No users found in database")
            return False
        
        # Map original user IDs to our user IDs
        original_user_ids = ratings_df['user_id'].unique()[:len(our_user_ids)]
        user_id_mapping = dict(zip(original_user_ids, our_user_ids))
        
        # Filter ratings for users we're mapping and sample them
        sample_ratings = ratings_df[
            ratings_df['user_id'].isin(original_user_ids)
        ].sample(n=min(5000, len(ratings_df)), random_state=42)  # Sample 5000 ratings
        
        # Insert sample ratings
        for _, row in sample_ratings.iterrows():
            our_user_id = user_id_mapping.get(row['user_id'])
            if our_user_id:
                cur.execute('''
                    INSERT INTO ratings (user_id, movie_id, rating, timestamp)
                    VALUES (%s, %s, %s, %s)
                    ON CONFLICT (user_id, movie_id) DO NOTHING
                ''', (our_user_id, row['movie_id'], row['rating'], row['timestamp']))
        
        conn.commit()
        logger.info(f"Successfully inserted sample ratings")
        return True
        
    except Exception as e:
        logger.error(f"Error inserting ratings: {e}")
        conn.rollback()
        return False
    finally:
        conn.close()

def main():
    """Main function to load all data"""
    logger.info("Starting MovieLens 100K data loading process...")
    
    # File paths - adjust these based on where you extracted the dataset
    data_dir = 'ml-100k'  # Adjust this path
    
    if not os.path.exists(data_dir):
        logger.error(f"Data directory {data_dir} not found!")
        logger.info("Please download and extract the MovieLens 100K dataset")
        logger.info("URL: https://www.kaggle.com/datasets/prajitdatta/movielens-100k-dataset")
        return
    
    movies_file = os.path.join(data_dir, 'u.item')
    ratings_file = os.path.join(data_dir, 'u.data')
    users_file = os.path.join(data_dir, 'u.user')
    
    # Check if files exist
    for file_path in [movies_file, ratings_file, users_file]:
        if not os.path.exists(file_path):
            logger.error(f"File {file_path} not found!")
            return
    
    # Load data
    movies_df = load_movies_data(movies_file)
    if movies_df is None:
        logger.error("Failed to load movies data")
        return
    
    ratings_df = load_ratings_data(ratings_file)
    if ratings_df is None:
        logger.error("Failed to load ratings data")
        return
    
    users_df = load_users_data(users_file)
    if users_df is None:
        logger.error("Failed to load users data")
        return
    
    # Insert data into database
    if not insert_movies_to_db(movies_df):
        logger.error("Failed to insert movies data")
        return
    
    if not insert_demo_users_to_db(users_df):
        logger.error("Failed to insert demo users")
        return
    
    if not insert_ratings_to_db(ratings_df):
        logger.error("Failed to insert ratings data")
        return
    
    logger.info("Data loading completed successfully!")
    logger.info("You can now run the Flask application")

if __name__ == '__main__':
    main()