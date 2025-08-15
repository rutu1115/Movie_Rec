# app.py - Main Flask Application
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import psycopg2
import psycopg2.extras
import hashlib
import os
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import NMF
from werkzeug.security import generate_password_hash, check_password_hash
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this'

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': 'movie_recommender',
    'user': 'postgres',
    'password': 'Rutuja'
}

class DatabaseManager:
    def __init__(self):
        self.config = DB_CONFIG
    
    def get_connection(self):
        try:
            conn = psycopg2.connect(**self.config)
            return conn
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            return None
    
    def create_tables(self):
        """Create all necessary tables"""
        conn = self.get_connection()
        if not conn:
            return False
        
        try:
            cur = conn.cursor()
            
            # Users table
            cur.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    user_id SERIAL PRIMARY KEY,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Movies table
            cur.execute('''
                CREATE TABLE IF NOT EXISTS movies (
                    movie_id INTEGER PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    release_date DATE,
                    imdb_url VARCHAR(255),
                    unknown BOOLEAN DEFAULT FALSE,
                    action BOOLEAN DEFAULT FALSE,
                    adventure BOOLEAN DEFAULT FALSE,
                    animation BOOLEAN DEFAULT FALSE,
                    children BOOLEAN DEFAULT FALSE,
                    comedy BOOLEAN DEFAULT FALSE,
                    crime BOOLEAN DEFAULT FALSE,
                    documentary BOOLEAN DEFAULT FALSE,
                    drama BOOLEAN DEFAULT FALSE,
                    fantasy BOOLEAN DEFAULT FALSE,
                    film_noir BOOLEAN DEFAULT FALSE,
                    horror BOOLEAN DEFAULT FALSE,
                    musical BOOLEAN DEFAULT FALSE,
                    mystery BOOLEAN DEFAULT FALSE,
                    romance BOOLEAN DEFAULT FALSE,
                    sci_fi BOOLEAN DEFAULT FALSE,
                    thriller BOOLEAN DEFAULT FALSE,
                    war BOOLEAN DEFAULT FALSE,
                    western BOOLEAN DEFAULT FALSE
                )
            ''')
            
            # Ratings table
            cur.execute('''
                CREATE TABLE IF NOT EXISTS ratings (
                    rating_id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(user_id),
                    movie_id INTEGER REFERENCES movies(movie_id),
                    rating INTEGER CHECK (rating >= 1 AND rating <= 5),
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, movie_id)
                )
            ''')
            
            # Recommendations table
            cur.execute('''
                CREATE TABLE IF NOT EXISTS recommendations (
                    rec_id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(user_id),
                    movie_id INTEGER REFERENCES movies(movie_id),
                    predicted_rating DECIMAL(3,2),
                    algorithm VARCHAR(50),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # User feedback table
            cur.execute('''
                CREATE TABLE IF NOT EXISTS user_feedback (
                    feedback_id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(user_id),
                    movie_id INTEGER REFERENCES movies(movie_id),
                    feedback VARCHAR(20) CHECK (feedback IN ('like', 'dislike')),
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            logger.info("Tables created successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error creating tables: {e}")
            conn.rollback()
            return False
        finally:
            conn.close()

class MovieRecommender:
    def __init__(self, db_manager):
        self.db = db_manager
    
    def get_user_ratings_matrix(self):
        """Get user-item ratings matrix"""
        conn = self.db.get_connection()
        if not conn:
            return None
        
        try:
            query = '''
                SELECT user_id, movie_id, rating
                FROM ratings
                ORDER BY user_id, movie_id
            '''
            df = pd.read_sql(query, conn)
            
            # Create user-item matrix
            ratings_matrix = df.pivot_table(
                index='user_id', 
                columns='movie_id', 
                values='rating'
            ).fillna(0)
            
            return ratings_matrix
            
        except Exception as e:
            logger.error(f"Error getting ratings matrix: {e}")
            return None
        finally:
            conn.close()
    
    def collaborative_filtering_recommendations(self, user_id, n_recommendations=10):
        """Generate recommendations using collaborative filtering"""
        ratings_matrix = self.get_user_ratings_matrix()
        if ratings_matrix is None or user_id not in ratings_matrix.index:
            return []
        
        try:
            # Calculate user similarity using cosine similarity
            user_similarity = cosine_similarity(ratings_matrix)
            user_similarity_df = pd.DataFrame(
                user_similarity,
                index=ratings_matrix.index,
                columns=ratings_matrix.index
            )
            
            # Get similar users
            similar_users = user_similarity_df[user_id].sort_values(ascending=False)[1:11]
            
            # Get movies rated by similar users but not by target user
            user_movies = set(ratings_matrix.loc[user_id][ratings_matrix.loc[user_id] > 0].index)
            recommendations = {}
            
            for similar_user, similarity_score in similar_users.items():
                similar_user_movies = ratings_matrix.loc[similar_user]
                for movie_id, rating in similar_user_movies.items():
                    if rating > 0 and movie_id not in user_movies:
                        if movie_id not in recommendations:
                            recommendations[movie_id] = 0
                        recommendations[movie_id] += similarity_score * rating
            
            # Sort and return top recommendations
            sorted_recs = sorted(recommendations.items(), key=lambda x: x[1], reverse=True)
            return sorted_recs[:n_recommendations]
            
        except Exception as e:
            logger.error(f"Error in collaborative filtering: {e}")
            return []
    
    def content_based_recommendations(self, user_id, n_recommendations=10):
        """Generate recommendations using content-based filtering"""
        conn = self.db.get_connection()
        if not conn:
            return []
        
        try:
            # Get user's rated movies and their genres
            user_ratings_query = '''
                SELECT r.movie_id, r.rating, m.*
                FROM ratings r
                JOIN movies m ON r.movie_id = m.movie_id
                WHERE r.user_id = %s AND r.rating >= 4
            '''
            
            user_df = pd.read_sql(user_ratings_query, conn, params=[user_id])
            
            if user_df.empty:
                return []
            
            # Get genre columns
            genre_columns = ['unknown', 'action', 'adventure', 'animation', 'children',
                           'comedy', 'crime', 'documentary', 'drama', 'fantasy',
                           'film_noir', 'horror', 'musical', 'mystery', 'romance',
                           'sci_fi', 'thriller', 'war', 'western']
            
            # Calculate user's genre preferences
            user_profile = user_df[genre_columns].mean()
            
            # Get all movies not rated by user
            all_movies_query = '''
                SELECT m.*
                FROM movies m
                WHERE m.movie_id NOT IN (
                    SELECT movie_id FROM ratings WHERE user_id = %s
                )
            '''
            
            all_movies_df = pd.read_sql(all_movies_query, conn, params=[user_id])
            
            if all_movies_df.empty:
                return []
            
            # Calculate similarity between user profile and movies
            movie_features = all_movies_df[genre_columns]
            similarities = cosine_similarity([user_profile], movie_features)[0]
            
            # Create recommendations with similarity scores
            recommendations = list(zip(all_movies_df['movie_id'], similarities))
            recommendations.sort(key=lambda x: x[1], reverse=True)
            
            return recommendations[:n_recommendations]
            
        except Exception as e:
            logger.error(f"Error in content-based filtering: {e}")
            return []
        finally:
            conn.close()
    
    def hybrid_recommendations(self, user_id, n_recommendations=10):
        """Combine collaborative and content-based recommendations"""
        collab_recs = self.collaborative_filtering_recommendations(user_id, n_recommendations)
        content_recs = self.content_based_recommendations(user_id, n_recommendations)
        
        # Combine recommendations with weighted scores
        combined_recs = {}
        
        # Weight collaborative filtering more heavily
        for movie_id, score in collab_recs:
            combined_recs[movie_id] = score * 0.7
        
        # Add content-based recommendations
        for movie_id, score in content_recs:
            if movie_id in combined_recs:
                combined_recs[movie_id] += score * 0.3
            else:
                combined_recs[movie_id] = score * 0.3
        
        # Sort and return top recommendations
        sorted_recs = sorted(combined_recs.items(), key=lambda x: x[1], reverse=True)
        return sorted_recs[:n_recommendations]

# Initialize components
db_manager = DatabaseManager()
recommender = MovieRecommender(db_manager)

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return redirect(url_for('dashboard'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        
        if not username or not email or not password:
            flash('All fields are required', 'error')
            return render_template('register.html')
        
        conn = db_manager.get_connection()
        if not conn:
            flash('Database connection error', 'error')
            return render_template('register.html')
        
        try:
            cur = conn.cursor()
            
            # Check if user already exists
            cur.execute('SELECT user_id FROM users WHERE username = %s OR email = %s', 
                       (username, email))
            if cur.fetchone():
                flash('Username or email already exists', 'error')
                return render_template('register.html')
            
            # Create new user
            password_hash = generate_password_hash(password)
            cur.execute('''
                INSERT INTO users (username, email, password_hash)
                VALUES (%s, %s, %s)
                RETURNING user_id
            ''', (username, email, password_hash))
            
            user_id = cur.fetchone()[0]
            conn.commit()
            
            session['user_id'] = user_id
            session['username'] = username
            flash('Registration successful!', 'success')
            return redirect(url_for('dashboard'))
            
        except Exception as e:
            logger.error(f"Registration error: {e}")
            flash('Registration failed', 'error')
            conn.rollback()
        finally:
            conn.close()
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = db_manager.get_connection()
        if not conn:
            flash('Database connection error', 'error')
            return render_template('login.html')
        
        try:
            cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            cur.execute('SELECT user_id, username, password_hash FROM users WHERE username = %s', 
                       (username,))
            user = cur.fetchone()
            
            if user and check_password_hash(user['password_hash'], password):
                session['user_id'] = user['user_id']
                session['username'] = user['username']
                flash('Login successful!', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid username or password', 'error')
                
        except Exception as e:
            logger.error(f"Login error: {e}")
            flash('Login failed', 'error')
        finally:
            conn.close()
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    conn = db_manager.get_connection()
    
    if not conn:
        flash('Database connection error', 'error')
        return render_template('dashboard.html')
    
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # Get user's recent ratings
        cur.execute('''
            SELECT r.rating, m.title, r.timestamp
            FROM ratings r
            JOIN movies m ON r.movie_id = m.movie_id
            WHERE r.user_id = %s
            ORDER BY r.timestamp DESC
            LIMIT 5
        ''', (user_id,))
        recent_ratings = cur.fetchall()
        
        # Get recommendations
        recommendations = recommender.hybrid_recommendations(user_id, 10)
        
        # Get movie details for recommendations
        rec_movies = []
        if recommendations:
            movie_ids = [str(movie_id) for movie_id, _ in recommendations]
            cur.execute(f'''
                SELECT movie_id, title, release_date
                FROM movies
                WHERE movie_id IN ({','.join(['%s'] * len(movie_ids))})
            ''', movie_ids)
            
            movie_details = {row['movie_id']: row for row in cur.fetchall()}
            
            for movie_id, score in recommendations:
                if movie_id in movie_details:
                    movie = dict(movie_details[movie_id])
                    movie['predicted_rating'] = round(score, 2)
                    rec_movies.append(movie)
        
        return render_template('dashboard.html', 
                             recent_ratings=recent_ratings,
                             recommendations=rec_movies,
                             username=session['username'])
        
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        flash('Error loading dashboard', 'error')
        return render_template('dashboard.html')
    finally:
        conn.close()

@app.route('/movies')
def movies():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = db_manager.get_connection()
    if not conn:
        flash('Database connection error', 'error')
        return render_template('movies.html')
    
    try:
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        
        # Get search parameters
        search = request.args.get('search', '')
        page = int(request.args.get('page', 1))
        per_page = 20
        offset = (page - 1) * per_page
        
        # Build query
        where_clause = ''
        params = []
        
        if search:
            where_clause = 'WHERE LOWER(title) LIKE LOWER(%s)'
            params.append(f'%{search}%')
        
        # Get movies with user ratings
        query = f'''
            SELECT m.movie_id, m.title, m.release_date, r.rating as user_rating
            FROM movies m
            LEFT JOIN ratings r ON m.movie_id = r.movie_id AND r.user_id = %s
            {where_clause}
            ORDER BY m.title
            LIMIT %s OFFSET %s
        '''
        
        params = [session['user_id']] + params + [per_page, offset]
        cur.execute(query, params)
        movies_list = cur.fetchall()
        
        return render_template('movies.html', 
                             movies=movies_list,
                             search=search,
                             page=page)
        
    except Exception as e:
        logger.error(f"Movies page error: {e}")
        flash('Error loading movies', 'error')
        return render_template('movies.html')
    finally:
        conn.close()

@app.route('/rate_movie', methods=['POST'])
def rate_movie():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    user_id = session['user_id']
    movie_id = request.json.get('movie_id')
    rating = request.json.get('rating')
    
    if not movie_id or not rating or rating < 1 or rating > 5:
        return jsonify({'error': 'Invalid data'}), 400
    
    conn = db_manager.get_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    try:
        cur = conn.cursor()
        
        # Insert or update rating
        cur.execute('''
            INSERT INTO ratings (user_id, movie_id, rating)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, movie_id)
            DO UPDATE SET rating = %s, timestamp = CURRENT_TIMESTAMP
        ''', (user_id, movie_id, rating, rating))
        
        conn.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        logger.error(f"Rating error: {e}")
        conn.rollback()
        return jsonify({'error': 'Failed to save rating'}), 500
    finally:
        conn.close()

@app.route('/feedback', methods=['POST'])
def feedback():
    if 'user_id' not in session:
        return jsonify({'error': 'Not logged in'}), 401
    
    user_id = session['user_id']
    movie_id = request.json.get('movie_id')
    feedback_type = request.json.get('feedback')
    
    if not movie_id or feedback_type not in ['like', 'dislike']:
        return jsonify({'error': 'Invalid data'}), 400
    
    conn = db_manager.get_connection()
    if not conn:
        return jsonify({'error': 'Database error'}), 500
    
    try:
        cur = conn.cursor()
        
        # Insert feedback
        cur.execute('''
            INSERT INTO user_feedback (user_id, movie_id, feedback)
            VALUES (%s, %s, %s)
            ON CONFLICT (user_id, movie_id) 
            DO UPDATE SET feedback = %s, timestamp = CURRENT_TIMESTAMP
        ''', (user_id, movie_id, feedback_type, feedback_type))
        
        conn.commit()
        return jsonify({'success': True})
        
    except Exception as e:
        logger.error(f"Feedback error: {e}")
        conn.rollback()
        return jsonify({'error': 'Failed to save feedback'}), 500
    finally:
        conn.close()

@app.route('/init_db')
def init_db():
    """Initialize database tables"""
    if db_manager.create_tables():
        flash('Database initialized successfully', 'success')
    else:
        flash('Database initialization failed', 'error')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)