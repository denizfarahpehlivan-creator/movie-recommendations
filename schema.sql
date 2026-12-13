--movies table
CREATE TABLE IF NOT EXISTS movies (
    movie_id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    genres TEXT NOT NULL,
    tmdb_id INTEGER
);

--rating table
CREATE TABLE IF NOT EXISTS ratings (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    rating NUMERIC(2, 1) NOT NULL CHECK (rating BETWEEN 0.5 AND 5.0),
    -- we will use TIMESTAMPTZ to teach the model in ml 
    rated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (user_id, movie_id)
);

--recommendations table
CREATE TABLE IF NOT EXISTS recommendations (
    user_id INTEGER NOT NULL,
    movie_id INTEGER NOT NULL REFERENCES movies(movie_id),
    rank INTEGER NOT NULL CHECK (rank BETWEEN 1 AND 5),
    -- Estimated probability that the user would rate this movie at least 4 stars.
    probability DOUBLE PRECISION NOT NULL CHECK (probability BETWEEN 0 AND 1),
    PRIMARY KEY (user_id, movie_id),
    UNIQUE (user_id, rank)
);

--user table, will be effective while login 
--created_at=records the time when a new record is inserted into a table
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER GENERATED ALWAYS AS IDENTITY (START WITH 1000000) PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);