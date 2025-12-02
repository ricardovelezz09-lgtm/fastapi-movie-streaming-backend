import pandas as pd
from pymongo import MongoClient
from datetime import datetime
import time

# --- 1. MongoDB Connection ---
CLIENT_URL = "mongodb://localhost:27017/"
DB_NAME = "moviePlatform"

print("Connecting to MongoDB...")
client = MongoClient(CLIENT_URL)
db = client[DB_NAME]
users_collection = db.users
movies_collection = db.movies

# --- 2. Load Helper Data ---
print("Loading data... (This may take a moment)")
try:
    df_ratings = pd.read_csv('ratings_small.csv')
    df_links = pd.read_csv('links_small.csv')
except FileNotFoundError:
    print("ERROR: Make sure 'ratings_small.csv' and 'links_small.csv' are in the same folder.")
    exit()

# --- Build Link Map (movieId -> tmdbId) ---
# Clean tmdbId, drop rows where it's missing, convert to string
df_links = df_links.dropna(subset=['tmdbId'])
df_links['tmdbId'] = df_links['tmdbId'].astype(int).astype(str)
movie_id_to_tmdb_id_map = pd.Series(df_links.tmdbId.values, index=df_links.movieId).to_dict()

# --- Build Title Map (tmdbId -> title) ---
# In our first script, we saved the 'id' from movies_metadata.csv.
# This ID is the tmdbId.
movie_docs = movies_collection.find({}, {"id": 1, "title": 1})
# We must assume the 'id' field was stored as a string by our first script
# Let's check a sample...
sample_movie = movies_collection.find_one({}, {"id": 1})
if sample_movie and 'id' in sample_movie and not isinstance(sample_movie['id'], str):
    print("Fixing 'id' field in 'movies' to be a string...")
    # This is a one-time migration to ensure 'id' is a string
    for movie in movies_collection.find({"id": {"$exists": True}}):
        movies_collection.update_one(
            {"_id": movie["_id"]},
            {"$set": {"id_str_key": str(movie["id"])}}  # Use a new field name
        )
    # Re-fetch using the new field
    movie_docs = movies_collection.find({}, {"id_str_key": 1, "title": 1})
    tmdb_id_to_title_map = {movie.get('id_str_key'): movie.get('title', 'Unknown Title') for movie in movie_docs if
                            movie.get('id_str_key')}
    print("Fixed 'id' field and built title map.")
else:
    # 'id' is already a string or doesn't exist, build map normally
    # (Assuming the 'id' field from the first script *is* the string tmdbId)
    tmdb_id_to_title_map = {movie.get('id'): movie.get('title', 'Unknown Title') for movie in movie_docs if
                            movie.get('id')}
    print("Built title map successfully.")

print(f"Loaded {len(tmdb_id_to_title_map)} movies from DB.")
print(f"Loaded {len(movie_id_to_tmdb_id_map)} movie links.")

# --- 3. Transform (Group ratings by user) ---
print("Grouping ratings by user...")
grouped_ratings = df_ratings.groupby('userId')
new_users = []
processed_count = 0
start_time = time.time()

print(f"Found {len(grouped_ratings)} unique users. Starting processing...")

# --- 4. Load (Create User Documents) ---
for user_id, ratings in grouped_ratings:
    watch_history = []

    for row in ratings.itertuples():
        movie_id = row.movieId

        # 1. Find the tmdbId from the movieId
        tmdb_id_str = movie_id_to_tmdb_id_map.get(movie_id)

        if tmdb_id_str:
            # 2. Find the movie title from the tmdbId
            movie_title = tmdb_id_to_title_map.get(tmdb_id_str)

            if movie_title:
                # 3. Create the watch history entry
                watch_history.append({
                    "movie_id": tmdb_id_str,  # Store the tmdbId
                    "movie_title": movie_title,  # Denormalized title
                    "user_rating": row.rating,
                    "timestamp": datetime.fromtimestamp(row.timestamp),
                    "watch_duration": 0  # Mock data
                })

    # Create the new user document
    new_users.append({
        "user_id_num": int(user_id),  # Keep the original numeric ID
        "name": f"User {user_id}",
        "email": f"user{user_id}@example.com",
        "subscription_type": "Premium",  # Mock data
        "watch_history": watch_history
    })

    processed_count += 1
    if processed_count % 100 == 0:
        print(f"Processed {processed_count}/{len(grouped_ratings)} users...")

# --- 5. Insert into MongoDB ---
print("\nClearing old 'users' collection...")
users_collection.delete_many({})

print(f"Inserting {len(new_users)} new users into MongoDB...")
if new_users:
    users_collection.insert_many(new_users)
    end_time = time.time()
    print("\n--- SUCCESS! ---")
    print(f"Created and inserted {len(new_users)} users with their watch histories.")
    print(f"Total time: {end_time - start_time:.2f} seconds.")
else:
    print("No users were processed. Check your data.")