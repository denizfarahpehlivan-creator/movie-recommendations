CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    genres TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    rating NUMERIC(2, 1) NOT NULL CHECK (rating BETWEEN 0.5 AND 5.0),
    -- we will use TIMESTAMPTZ to teach the model in ml 
    rated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);

CREATE TABLE IF NOT EXISTS recommendations (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    rank INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 5),
    --0 for ratings under 4 , and 1 for ratings higher then 4
    probability DOUBLE PRECISION NOT NULL CHECK (probability BETWEEN 0 AND 1),
    PRIMARY KEY (user_id, movie_id),
    UNIQUE (user_id, rank)
);

