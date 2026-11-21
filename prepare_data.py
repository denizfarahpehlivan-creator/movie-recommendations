from getpass import getpass
#pandas used to read, clean , convert and analys all datas in table form 
import pandas as pd
import psycopg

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

print (ratings_df.head())
print ("Dataframe shape :", ratings_df.shape)