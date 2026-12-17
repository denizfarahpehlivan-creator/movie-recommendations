# Personalized Movie Recommendations

[GitHub Repository](https://github.com/denizfarahpehlivan-creator/movie-recommendations)

Search the MovieLens catalogue, rate films, revisit your rating history, and get up to five personalized recommendations. Saving a rating updates the recommendation list using the model's predictions and your genre preferences.

## Architecture

| Compose service | Responsibility |
| --- | --- |
| `frontend` | Nginx serves the React/Vite production build at `localhost:8080` and forwards API requests to `api:8000`. |
| `api` | FastAPI handles accounts, search, ratings and recommendations. It uses Psycopg to connect to `db:5432` on the Compose network. |
| `db` | PostgreSQL 17 stores movies, accounts, ratings and saved recommendations in the `pgdata` volume. |

The training command runs separately using the API image. It writes the trained model to the `modeldata` volume, which the API reads when it refreshes recommendations.

## First run with Docker Compose

Clone the repository and open PowerShell in the repository root, where `compose.yaml` is located. Start Docker Desktop in Linux-container mode. The Compose workflow installs Python and Node dependencies inside Docker images.

1. Download MovieLens [ml-latest-small](https://grouplens.org/datasets/movielens/latest/) and place the three CSV files at `data/movies.csv`, `data/ratings.csv` and `data/links.csv`. These files are downloaded separately.

   Copy the environment template:

   ```powershell
   Copy-Item .env.example .env
   ```

   | Variable | Local value |
   | --- | --- |
   | `MOVIE_DB_PASSWORD` | Choose a database password for a fresh installation. When reusing a PostgreSQL volume, use its existing password. |
   | `MOVIE_JWT_SECRET` | Use a stable, randomly generated signing secret. Keep it across restarts to preserve valid sessions. |
   | `TMDB_READ_TOKEN` | Optional. Use your TMDB API Read Access Token. An empty value leaves poster placeholders. |

   To generate the JWT secret on Windows, run the following commands and paste the clipboard value after `MOVIE_JWT_SECRET=`:

   ```powershell
   $secretBytes = New-Object byte[] 32
   $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
   $random.GetBytes($secretBytes)
   $random.Dispose()
   [Convert]::ToBase64String($secretBytes) | Set-Clipboard
   ```

   Keep `.env` local. Run `docker compose config --quiet` to check the Compose configuration without printing the resolved values.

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
   docker compose ps
   ```

   The training output should confirm that the model was saved and that five recommendations were saved for MovieLens user 1. In `docker compose ps`, look for a healthy `db` and running `api` and `frontend` services.

Open [the app](http://localhost:8080/) or [the interactive API documentation](http://localhost:8080/docs). On later launches, run `docker compose up -d`. Use `docker compose stop` to stop the running services while retaining the database and model.

## Presentation demo

1. **Register and sign in.** Open **My Ratings** to show the empty history of a fresh account.
2. **Find and rate a film.** Search for Toy Story and save a rating of 4.5. In the browser's **Network → Fetch/XHR** panel, show the rating `PUT` followed by the recommendations `POST`. Use the response status and payload for the demo and keep the Authorization value private.
3. **Show persistence and recommendations.** Open **My Ratings** to show the saved rating, date and genres. Select **Get Recommendations** to show up to five unrated films. Refresh the same browser tab to demonstrate session restoration, then sign out.
4. **Explain the model.** A rating of at least 4.0 is a positive training label. The logistic regression model uses genre indicators and earlier rating history. The training script uses a chronological split and prints accuracy, precision, recall, F1, a confusion matrix and a majority-class baseline. The final ranking combines the model probability with a genre preference derived from the signed-in user's ratings. The card percentage is the model probability. The list order also reflects the genre preference adjustment.

### API and database walkthrough

| Action | API request | Data involved |
| --- | --- | --- |
| Create an account or sign in | `POST /auth/register`, `POST /auth/login` | `users` stores account details and password hashes. |
| Restore a session | `GET /auth/me` | The API verifies the access token and reads the account. |
| Search films and retrieve posters | `GET /movies`, `GET /movies/tmdb/{tmdb_id}/poster` | `movies` stores titles, genres and TMDB IDs. |
| Read or save a film rating | `GET /users/{user_id}/ratings/{movie_id}`, `PUT /users/{user_id}/ratings/{movie_id}` | `ratings` stores one current rating per user and film. |
| Read personal rating history | `GET /users/me/ratings` | The API joins ratings to films for the signed-in account. |
| Generate or read recommendations | `POST /users/{user_id}/recommendations/refresh`, `GET /users/{user_id}/recommendations` | `recommendations` stores the ranked results and probabilities. |

### Where to find the implementation

- `frontend/src/App.jsx` manages authentication, search, rating and recommendation requests. `MyRatings.jsx` renders the history, and `MoviePoster.jsx` loads poster URLs.
- `api.py` defines the FastAPI handlers. `schema.sql` defines the four tables. `import_ratings.sql` and `import_movie_links.sql` load MovieLens ratings and TMDB mappings.
- `prepare_data.py` trains and evaluates the model. `recommendation_scoring.py` scores unrated candidates and adjusts their order by genre preference.
- `compose.yaml`, the Dockerfiles and `frontend/nginx.conf` define the container setup and request routing.

## Design decisions and limitations

- **From proposal to final application.** The proposal used a selector for existing MovieLens profiles. The final application lets viewers create an account, build their own rating history and request recommendations based on that history. MovieLens provides the catalogue and the ratings used to train the model.
- **New accounts.** A new account starts with an empty rating history. Saving the first rating triggers recommendation generation. Additional ratings give the ranking more evidence about the genres the viewer tends to rate highly or poorly.
- **Evaluation scope.** Accuracy, precision, recall and F1 measure how well the classifier predicts whether a rating reaches four stars. The final top-five list also uses a genre preference adjustment. Evaluating the quality of that ranked list would require a separate evaluation with held-out user interactions and a ranking metric such as Precision@5.

## Local development

Run only the `db` service for the local-development workflow. Install Python dependencies from `requirements.txt` in a virtual environment, set the backend environment variables, and run `python -m uvicorn api:app --port 8000`. To train a model for the local API, run `python prepare_data.py 1` in the same environment. In `frontend/`, run `npm ci` and `npm run dev`. The Vite proxy forwards API requests to localhost port 8000. The local Python defaults use the database's published port 5433.
