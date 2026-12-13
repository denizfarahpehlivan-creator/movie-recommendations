def rank_candidate_movies(candidates, user_ratings, model, feature_columns, fill_value):
    candidate_features = (
        candidates["genres"]
        .str.get_dummies(sep="|") # sprest by | and make it boolean since the model dosent understand str
        .add_prefix("genre_")
    )

    candidate_features["prior_rating_count"] = len(user_ratings)
    candidate_features["prior_rating_mean"] = user_ratings["rating"].mean()

    candidate_features = candidate_features.reindex(
        columns=feature_columns,
        fill_value=0,
    )
    candidate_features = candidate_features.fillna({
        "prior_rating_mean": fill_value,
    })

    probabilities = model.predict_proba(candidate_features)[:, 1]

    genre_ratings = user_ratings.assign(
        genre=user_ratings["genres"].str.split("|"),
        preference=(user_ratings["rating"] - 2.75) / 2.25,
    ).explode("genre")
    genre_ratings = genre_ratings[
        genre_ratings["genre"] != "(no genres listed)"
    ]

    genre_stats = genre_ratings.groupby("genre")["preference"].agg(["sum", "count"])
    genre_preferences = genre_stats["sum"] / (genre_stats["count"] + 2)

    candidate_genres = candidates["genres"].str.split("|").explode()
    candidate_preferences = (
        candidate_genres.map(genre_preferences)
        .fillna(0)
        .groupby(level=0)
        .mean()
        .reindex(candidates.index, fill_value=0)
    )

    scored_movies = candidates.assign(
        like_probability=probabilities,
        ranking_score=probabilities + 0.25 * candidate_preferences,
    )

    return scored_movies.sort_values(
        ["ranking_score", "movie_id"],
        ascending=[False, True],
    ).head(5)