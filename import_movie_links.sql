BEGIN;

ALTER TABLE movies ADD COLUMN IF NOT EXISTS tmdb_id INTEGER;

CREATE TEMP TABLE movie_links_import (
    movie_id INTEGER PRIMARY KEY,
    imdb_id TEXT,
    tmdb_id INTEGER
);

\copy movie_links_import (movie_id, imdb_id, tmdb_id) FROM '/tmp/links.csv' WITH (FORMAT csv, HEADER true)

UPDATE movies AS movie
SET tmdb_id = link.tmdb_id
FROM movie_links_import AS link
WHERE movie.movie_id = link.movie_id
AND movie.tmdb_id IS DISTINCT FROM link.tmdb_id;

COMMIT;