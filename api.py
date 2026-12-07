import os
import psycopg
from fastapi import FastAPI
from psycopg.rows import dict_row

app = FastAPI()

#{user_id} acording to user from the database 
#%s = python parameter and placeholder, prevent sql injection
@app.get("/users/{user_id}/recommendations")
def get_recommendations(user_id: int):
    with psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.rank, r.movie_id, m.title,
                       r.probability AS like_probability
                FROM recommendations AS r
                JOIN movies AS m 
                using (movie_id)
                WHERE r.user_id = %s
                ORDER BY r.rank
            """, (user_id,))
            #return as json
            return cur.fetchall()

@app.get("/movies")
def search_movies(q: str = ""):
    with psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT movie_id, title, genres
                FROM movies
                WHERE strpos(lower(title), lower(%s)) > 0
                ORDER BY title, movie_id
                LIMIT 20
                """,
                (q.strip(),),
            )
            return cur.fetchall()
 