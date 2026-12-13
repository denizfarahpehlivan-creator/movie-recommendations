import os
import psycopg
#to make the rating type suitable tp psql as numeric
from decimal import Decimal
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg.errors import ForeignKeyViolation
#cheaking the ratings if it true
from pydantic import BaseModel, EmailStr ,Field
from psycopg.rows import dict_row
from pathlib import Path
import pandas as pd
from joblib import load
from recommendation_scoring import rank_candidate_movies
from pwdlib import PasswordHash
from datetime import UTC, datetime, timedelta
import jwt # for tokens
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

app = FastAPI()
db_host = os.environ.get("MOVIE_DB_HOST", "127.0.0.1")
db_port = int(os.environ.get("MOVIE_DB_PORT", "5433"))

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> int:
    unauthorized = HTTPException(
        status_code=401,
        detail="Invalid or missing access token.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized

    secret = os.environ.get("MOVIE_JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="Login is not configured.")

    try:
        payload = jwt.decode(
            credentials.credentials,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )
        user_id = int(payload["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise unauthorized from exc

    return user_id

FIRST_ACCOUNT_ID = 1_000_000


def require_account_owner(
    user_id: int,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> None:
    if user_id < FIRST_ACCOUNT_ID:
        return

    signed_in_user_id = get_current_user_id(credentials)
    if signed_in_user_id != user_id:
        raise HTTPException(status_code=403, detail="You can only access your own account.")



#{user_id} acording to user from the database 
#%s = python parameter and placeholder, prevent sql injection
@app.get("/users/{user_id}/recommendations", dependencies=[Depends(require_account_owner)])
def get_recommendations(user_id: int):
    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT r.rank, r.movie_id, m.title, m.tmdb_id, m.genres,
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
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT movie_id, title, genres, tmdb_id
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


@app.put("/users/{user_id}/ratings/{movie_id}", dependencies=[Depends(require_account_owner)])
def save_rating(user_id: int, movie_id: int, data: RatingInput):
    if user_id < 1 or movie_id < 1:
        raise HTTPException(status_code=422, detail="IDs must be positive.")

    try:
        with psycopg.connect(
            host=db_host,
            port=db_port,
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


@app.get("/users/{user_id}/ratings/{movie_id}", dependencies=[Depends(require_account_owner)])
def get_rating(user_id: int, movie_id: int):
    if user_id < 1 or movie_id < 1:
        raise HTTPException(status_code=422, detail="IDs must be positive.")

    with psycopg.connect(
        host=db_host,
        port=db_port,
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


@app.post("/users/{user_id}/recommendations/refresh", dependencies=[Depends(require_account_owner)])
def refresh_recommendations(user_id: int):
    if user_id < 1:
        raise HTTPException(status_code=422, detail="User ID must be positive.")

    model_path = Path(os.environ.get("MOVIE_MODEL_PATH", Path(__file__).with_name("recommendation_model.joblib")))
    if not model_path.is_file():
        raise HTTPException(status_code=503, detail="Recommendation model is unavailable.")

    model_data = load(model_path)

    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.rating, m.genres
                FROM ratings AS r
                JOIN movies AS m ON m.movie_id = r.movie_id
                WHERE r.user_id = %s
                """,
                (user_id,),
)
            rating_rows = cur.fetchall()

            if not rating_rows:
                raise HTTPException(status_code=404, detail="No ratings found for this user.")

            user_ratings = pd.DataFrame(rating_rows, columns=["rating", "genres"])
            user_ratings["rating"] = user_ratings["rating"].astype(float)

            cur.execute(
                """
                select m.movie_id, m.title, m.genres
                from movies as m
                where not exists (
                    select 1
                    from ratings AS r
                    where r.user_id = %s and r.movie_id = m.movie_id
                )
                """,
                (user_id,),
            )
            candidates = pd.DataFrame(cur.fetchall())

            rows = []
            if not candidates.empty:
                ranked = rank_candidate_movies(
                    candidates,
                    user_ratings,
                    model_data["model"],
                    model_data["feature_columns"],
                    model_data["fill_value"],
                )
                rows = [
                    (user_id, int(movie.movie_id), rank, float(movie.like_probability))
                    for rank, movie in enumerate(ranked.itertuples(index=False), start=1)
                ]

            cur.execute("delete from recommendations where user_id = %s", (user_id,))
            if rows:
                cur.executemany(
                    """
                    insert into recommendations (user_id, movie_id, rank, probability)
                    values (%s, %s, %s, %s)
                    """,
                    rows,
                )

    return {"user_id": user_id, "recommendations_saved": len(rows)} 


password_hasher = PasswordHash.recommended()


class RegisterInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

#http://127.0.0.1:8000/docs#/ to try api(swagger UI)
@app.post("/auth/register", status_code=201)
def register_user(data: RegisterInput):
    email = data.email.lower()
    password_hash = password_hasher.hash(data.password)

    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                insert into users (email, password_hash)
                values (%s, %s)
                on conflict (email) do nothing
                returning user_id, email, created_at
                """,
                (email, password_hash),
            )
            new_user = cur.fetchone()

    if new_user is None:
        raise HTTPException(status_code=409, detail="Email is already registered.")

    return new_user


dummy_password_hash = password_hasher.hash("unused-login-placeholder")


@app.post("/auth/login")
def login_user(data: RegisterInput):
    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT user_id, password_hash FROM users WHERE email = %s",
                (data.email.lower(),),
            )
            user = cur.fetchone()

    stored_hash = user["password_hash"] if user else dummy_password_hash
    password_matches = password_hasher.verify(data.password, stored_hash)

    if user is None or not password_matches:
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    secret = os.environ.get("MOVIE_JWT_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="Login is not configured.")

    access_token = jwt.encode(
        {
            "sub": str(user["user_id"]),
            "exp": datetime.now(UTC) + timedelta(minutes=30),
        },
        secret,
        algorithm="HS256",
    )

    return {"access_token": access_token, "token_type": "bearer"}


@app.get("/auth/me")
def get_me(user_id: int = Depends(get_current_user_id)):
    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT user_id, email, created_at FROM users WHERE user_id = %s",
                (user_id,),
            )
            user = cur.fetchone()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User account was not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user

@app.get("/users/me/ratings")
def list_my_ratings(user_id: int = Depends(get_current_user_id)):
    with psycopg.connect(
        host=db_host,
        port=db_port,
        dbname="movie_recommendations",
        user="movie_app",
        password=os.environ["MOVIE_DB_PASSWORD"],
        row_factory=dict_row,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.movie_id, m.title, r.rating, r.rated_at, m.tmdb_id, m.genres
                FROM ratings AS r
                JOIN movies AS m 
                using (movie_id)
                WHERE r.user_id = %s
                ORDER BY r.rated_at DESC, r.movie_id ASC
                """,
                (user_id,),
            )
            return cur.fetchall()
        

@app.get("/movies/tmdb/{tmdb_id}/poster")
def get_movie_poster(tmdb_id: int):
    if tmdb_id < 1:
        raise HTTPException(status_code=422, detail="TMDB ID must be positive.")

    token = os.environ.get("TMDB_READ_TOKEN")
    if not token:
        raise HTTPException(status_code=503, detail="Poster lookup is not configured.")

    request = Request(
        f"https://api.themoviedb.org/3/movie/{tmdb_id}",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )

    try:
        with urlopen(request, timeout=5) as response:
            movie = json.load(response)
    except HTTPError as exc:
        if exc.code == 404:
            return {"poster_url": None}
        raise HTTPException(status_code=502, detail="TMDB request failed.") from exc
    except (URLError, TimeoutError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Could not read the TMDB response.") from exc

    poster_path = movie.get("poster_path")
    return {
        "poster_url": f"https://image.tmdb.org/t/p/w342{poster_path}" if poster_path else None,
    }
