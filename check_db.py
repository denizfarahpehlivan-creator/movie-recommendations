#we only get getpass.getpass func from getpass modul
from getpass import getpass
#psycopge help us to to connect python with psql
import psycopg

#we actually import getpass func so need to write it as getpass.getpass() 
#this func make us able to write the password witout any shown character while typing
password = getpass("PostgresSQL password: ")

with psycopg.connect(
    host= "127.0.0.1",
    port= 5433,
    dbname= "movie_recommendations",
    user= "movie_app",
    password= password,
)  as connection:# the link that open in psql
    
    #cursor object make us able to read sql queries(instruction) and results
    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM ratings")
        total_ratings = cursor.fetchone()[0]#satrı dödürür 
        print(f"Total rating rcord:{total_ratings}")

        cursor.execute("""
             select r.user_id , m.title , m.genres , r.rating , r.rated_at
             from ratings as r
              join movies as m 
             using (movie_id)
             where r.user_id = 1
             order by r.rated_at desc , r.movie_id
             limit 5 
         """)
        for row in cursor.fetchall():
            print(row)
