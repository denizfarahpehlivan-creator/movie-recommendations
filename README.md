# Personalized Movie Recommendations

Search for MovieLens films, rate them, and get up to five personalized recommendations. The model ranks unrated films by the estimated probability of receiving at least four stars.

## Stack

React, Vite, FastAPI, PostgreSQL 17 and scikit-learn logistic regression. In Docker Compose, Nginx serves the React build and forwards API requests to `api:8000`. The API connects to PostgreSQL at `db:5432`. Named volumes hold the database and the trained model.

## First run with Docker Compose

Run the following PowerShell commands from the repository root. You need Docker Desktop in Linux-container mode and MovieLens [ml-latest-small](https://grouplens.org/datasets/movielens/latest/). Extract `movies.csv`, `ratings.csv` and `links.csv` into `data/`.

1. Copy `.env.example` to `.env` and fill in a database password and a stable random JWT signing secret. Keep this file local. An optional TMDB Read Access Token enables posters. When reusing an existing PostgreSQL volume, use the password it was initialized with.

2. Start PostgreSQL and create the schema.

   ```powershell
   docker compose up -d --wait db
   Get-Content -Raw .\schema.sql | docker compose exec -T db psql -U movie_app -d movie_recommendations -v ON_ERROR_STOP=1
   ```

3. On a fresh database, copy and import the source files in this order. If the movies table is already populated, skip the movie COPY command. The ratings and links scripts can be rerun.

   ```powershell
   docker compose cp ./data/movies.csv db:/tmp/movies.csv
   docker compose cp ./data/ratings.csv db:/tmp/ratings.csv
   docker compose cp ./data/links.csv db:/tmp/links.csv
   docker compose exec -T db psql -U movie_app -d movie_recommendations -v ON_ERROR_STOP=1 -c "COPY movies (movie_id, title, genres) FROM '/tmp/movies.csv' WITH (FORMAT csv, HEADER true)"
   Get-Content -Raw .\import_ratings.sql | docker compose exec -T db psql -U movie_app -d movie_recommendations -v ON_ERROR_STOP=1
   Get-Content -Raw .\import_movie_links.sql | docker compose exec -T db psql -U movie_app -d movie_recommendations -v ON_ERROR_STOP=1
   ```

4. Train the model once. The `1` also generates example recommendations for MovieLens profile 1. Signed-in users get their own recommendations after saving ratings.

   ```powershell
   docker compose run --rm --build api python prepare_data.py 1
   docker compose up -d --build
   ```

Open [the app](http://localhost:8080/) or [the API documentation](http://localhost:8080/docs). Register, sign in, search for Toy Story, save a rating, check **My Ratings**, and open **Get Recommendations**. Verify the recommendations exclude the rated film and show genres where available.

Use `docker compose down` to stop the stack and retain both volumes. Adding `-v` deletes the database and model volumes.

## Local development

Run only the `db` service for the local-development workflow. Install Python dependencies from `requirements.txt` in a virtual environment, set the backend environment variables, and run `python -m uvicorn api:app --port 8000`. To train a model for the local API, run `python prepare_data.py 1` in the same environment. In `frontend/`, run `npm ci` and `npm run dev`. The Vite proxy forwards API requests to localhost port 8000. The local Python defaults use the database's published port 5433.
