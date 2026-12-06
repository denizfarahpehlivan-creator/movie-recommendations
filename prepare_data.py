from getpass import getpass
#pandas used to read, clean , convert and analys all datas in table form 
import pandas as pd
import psycopg
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
import argparse#for reading values from terminal it is an modul

password = getpass("PostgreSQL password :")

with psycopg.connect(
    host= "127.0.0.1",
    port = 5433,
    dbname= "movie_recommendations",
    user= "movie_app",
    password=password,
) as connection:
    with connection.cursor() as cursor:
        cursor.execute("""
            select r.user_id, r.movie_id , m.genres, r.rating ,r.rated_at
            from ratings r
            join movies m
            using (movie_id)
            order by r.rated_at , r.user_id,r.movie_id
        """)
        rows = cursor.fetchall()
        columns = [column.name for column in cursor.description]   

ratings_df = pd.DataFrame(rows,columns=columns) 
ratings_df["rating"] = ratings_df["rating"].astype(float) 
ratings_df["liked"] = (ratings_df["rating"] >= 4.0).astype(int)  

print(ratings_df[["rating", "liked"]].head(10))
print(ratings_df["liked"].value_counts().sort_index())

print (ratings_df.head())
print ("Dataframe shape :", ratings_df.shape)

#make column frrom  0/1 for every gener
genre_features = ratings_df["genres"].str.get_dummies(sep="|")
genre_features = genre_features.add_prefix("genre_")

print(genre_features[["genre_Action", "genre_Comedy", "genre_Romance"]].head())
print("Genre features shape:", genre_features.shape)

#prior_rating_count for how many film rated,prior_rating_mean avrage rate
history = (
    ratings_df.groupby(["user_id", "rated_at"], as_index=False)
    .agg(rating_count=("rating", "size"), rating_sum=("rating", "sum"))
    .sort_values(["user_id", "rated_at"])
)

by_user = history.groupby("user_id")

history["prior_rating_count"] = (
    by_user["rating_count"].cumsum() - history["rating_count"]
)
history["prior_rating_sum"] = (
    by_user["rating_sum"].cumsum() - history["rating_sum"]
)
history["prior_rating_mean"] = (
    history["prior_rating_sum"]
    / history["prior_rating_count"].replace(0, float("nan"))
)

ratings_df = ratings_df.merge(
    history[["user_id", "rated_at", "prior_rating_count", "prior_rating_mean"]],
    on=["user_id", "rated_at"],
    how="left",
    validate="many_to_one",
)

print(ratings_df[
    ["user_id", "rated_at", "rating", "prior_rating_count", "prior_rating_mean"]
].head(10).to_string(index=False))

#pd.concat=connect tables, x=dataframe
X = pd.concat(
    [
        genre_features,
        ratings_df[["prior_rating_count", "prior_rating_mean"]],
    ],
    axis=1,
)

#y=seires , selecting the true answer of every row
y = ratings_df["liked"]

split_index = int(len(ratings_df) * 0.8)
cutoff = ratings_df["rated_at"].iloc[split_index]
is_train = ratings_df["rated_at"] < cutoff #true or false

#choosed when is_train return True
#old records
X_train = X.loc[is_train]
y_train = y.loc[is_train]#liked values for old records
#new records
X_test = X.loc[~is_train]
y_test = y.loc[~is_train]

print("Cutoff:", cutoff)
print("Train shape:", X_train.shape)
print("Test shape:", X_test.shape)

#find the midel avrage according to previus avrage datas 
fill_value = X_train["prior_rating_mean"].median()

X_train = X_train.fillna({"prior_rating_mean": fill_value})
X_test = X_test.fillna({"prior_rating_mean": fill_value})

print("Replacement value:", fill_value)
"""counting all missing values in the table, isna()mark every cell if it is empty or not,
 first sum for every column the secon sum count for all the table"""
print("Missing values in training:", X_train.isna().sum().sum())
print("Missing values in test:", X_test.isna().sum().sum())


#teacging the model and taking the estimates
model = make_pipeline(
    StandardScaler(),#scaling inputs
    LogisticRegression(max_iter=1000),#prop of being liked
)

model.fit(X_train, y_train)

predictions = model.predict(X_test)
probabilities = model.predict_proba(X_test)[:, 1]

results = pd.DataFrame({
    "actual": y_test,
    "predicted": predictions,
    "like_probability": probabilities,
})

print(results.head(10).round({"like_probability": 3}).to_string(index=False))


print("\nModel evaluation")
#doğru tahmin oranı
print(f"Accuracy:  {accuracy_score(y_test, predictions):.3f}")
#"Beğenir" dediklerimizin ne kadarı gerçekten beğenild
print(f"Precision: {precision_score(y_test, predictions, zero_division=0):.3f}")
#Gerçekten beğenilenlerin ne kadarını yakaladık.
print(f"Recall:    {recall_score(y_test, predictions, zero_division=0):.3f}")
#F1: Precision ve recall'un harmonik ortalamas
print(f"F1-score:  {f1_score(y_test, predictions, zero_division=0):.3f}")

print("\nConfusion matrix (rows: actual, columns: predicted)")
print(confusion_matrix(y_test, predictions, labels=[0, 1]))

print(f"\nMajority-class baseline: {y_test.value_counts(normalize=True).max():.3f}")



def rank_candidate_movies(candidates, user_ratings, model, feature_columns, fill_value):
    candidate_features = (
        candidates["genres"]
        .str.get_dummies(sep="|")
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

def generate_recommendations(user_id):

    with psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="movie_recommendations",
        user="movie_app",
        password=password,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute("""
                select m.movie_id, m.title, m.genres
                from movies as m
                where not exists(
                    select 1 from ratings as r
                    where r.user_id =%s
                        and r.movie_id = m.movie_id
                )
                order by m.movie_id
            """,(user_id,))

            candidates = pd.DataFrame(
                cur.fetchall(),
                columns=["movie_id", "title", "genres"],
            )

    print(f"\nCandidate movies for user {user_id}: {len(candidates)}")     

    if candidates.empty:
        print(f"No unrated movies found for user {user_id}.")
        return

    user_ratings = ratings_df.loc[ratings_df["user_id"] == user_id, "rating"]

    top_5 = rank_candidate_movies(
        candidates,
        user_ratings,
        model,
        X_train.columns,
        fill_value,
    )

    print(f"\nTop 5 recommendations for user {user_id}")
    print(
        top_5[["movie_id", "title", "like_probability"]]
        .round({"like_probability": 3})
        .to_string(index=False)
    )

    recommendation_rows = [
        (user_id, int(movie_id), rank, float(probability))
        for rank, (movie_id, probability) in enumerate(
            top_5[["movie_id", "like_probability"]].itertuples(index=False, name=None),
            start=1,
        )
    ]

    with psycopg.connect(
        host="127.0.0.1",
        port=5433,
        dbname="movie_recommendations",
        user="movie_app",
        password=password,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM recommendations WHERE user_id = %s",
                (user_id,),
            )
            cur.executemany("""
                INSERT INTO recommendations (user_id, movie_id, rank, probability)
                VALUES (%s, %s, %s, %s)
            """, recommendation_rows)

    print(f"Saved {len(recommendation_rows)} recommendations for user {user_id}.")

parser = argparse.ArgumentParser()
parser.add_argument("user_id", nargs="?", type=int, help="MovieLens user ID")
parser.add_argument("--all", action="store_true", help="Generate for all rated users")
args = parser.parse_args()

if args.all and args.user_id is not None:
    parser.error("Choose a user ID or --all.")

if args.all:
    user_ids = sorted(ratings_df["user_id"].unique())
    for user_id in user_ids:
        generate_recommendations(int(user_id))
elif args.user_id is not None:
    generate_recommendations(args.user_id)
else:
    parser.error("Provide a user ID or --all.")