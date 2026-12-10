def rank_candidate_movies(candidates, user_ratings, model, feature_columns, fill_value):
    candidate_features = (
        candidates["genres"]
        .str.get_dummies(sep="|") # sprest by | and make it boolean since the model dosent understand str
        .add_prefix("genre_")
    )

    candidate_features["prior_rating_count"] = len(user_ratings)
    candidate_features["prior_rating_mean"] = user_ratings.mean()

    candidate_features = candidate_features.reindex(
        columns=feature_columns,
        fill_value=0,
    )
    candidate_features = candidate_features.fillna({
        "prior_rating_mean": fill_value,
    })

    probabilities = model.predict_proba(candidate_features)[:, 1]
    scored_movies = candidates.assign(like_probability=probabilities)

    return scored_movies.sort_values(
        ["like_probability", "movie_id"],
        ascending=[False, True],
    ).head(5)