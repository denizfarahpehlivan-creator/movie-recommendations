BEGIN;

--we create that table because in rating.cvs file we keep time data as seconds but in our table we need it as date and hour 
CREATE TEMP TABLE ratings_import (
    user_id INTEGER,
    movie_id INTEGER,
    rating NUMERIC(2, 1),
    --here we keep the time data which comming from ratings.csv as second (unix olarak)
    rated_epoch BIGINT
) ON COMMIT DROP;
--since this table is temp table, after commit psql will delete this temp table 



COPY ratings_import (user_id, movie_id, rating, rated_epoch)
FROM '/tmp/ratings.csv'
WITH (FORMAT csv, HEADER true);


--and here we covert it from second into hour and date 
INSERT INTO ratings (user_id, movie_id, rating, rated_at)
SELECT user_id, movie_id, rating, to_timestamp(rated_epoch)
FROM ratings_import
ON CONFLICT (user_id, movie_id) DO NOTHING;

COMMIT;

SELECT COUNT(*) AS total_ratings FROM ratings;