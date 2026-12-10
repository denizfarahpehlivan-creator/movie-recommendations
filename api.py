import os
import psycopg
#to make the rating type suitable tp psql as numeric
from decimal import Decimal
from fastapi import FastAPI, HTTPException
from psycopg.errors import ForeignKeyViolation
#cheaking the ratings if it true
from pydantic import BaseModel, Field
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

class RatingInput(BaseModel):
    rating: Decimal = Field(ge=Decimal("0.5"), le=Decimal("5"), multiple_of=Decimal("0.5"))


@app.put("/users/{user_id}/ratings/{movie_id}")
def save_rating(user_id: int, movie_id: int, data: RatingInput):
    if user_id < 1 or movie_id < 1:
        raise HTTPException(status_code=422, detail="IDs must be positive.")

    try:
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
                    INSERT INTO ratings (user_id, movie_id, rating, rated_at)
                    VALUES (%s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (user_id, movie_id) DO UPDATE
                    SET rating = EXCLUDED.rating,
                        rated_at = EXCLUDED.rated_at
                    RETURNING user_id, movie_id, rating, rated_at
                    """,
                    (user_id, movie_id, data.rating),
                )
                saved_rating = cur.fetchone()
    except ForeignKeyViolation as exc:
        raise HTTPException(status_code=404, detail="Movie not found.") from exc

    return saved_rating


@app.get("/users/{user_id}/ratings/{movie_id}")
def get_rating(user_id: int, movie_id: int):
    if user_id < 1 or movie_id < 1:
        raise HTTPException(status_code=422, detail="IDs must be positive.")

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
                select rating
                from ratings
                where user_id = %s and movie_id = %s
                """,
                (user_id, movie_id),
            )
            saved_rating = cur.fetchone()

    if saved_rating is None:
        return {"rating": None}

    return saved_rating
 