import pandas as pd
from pymongo import MongoClient, UpdateOne
from collections import defaultdict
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

# --- Build User Map (userId -> name) ---
print("Loading users from MongoDB...")
user_docs = users_collection.find({}, {"user_id_num": 1, "name": 1, "_id": 1})
# We need to map the numeric user ID to their name and their MongoDB _id
user_id_to_info_map = {
    user['user_id_num']: {
        "name": user['name'],
        "_id": user['_id']
    }
    for user in user_docs
}

print(f"Loaded {len(user_id_to_info_map)} users from DB.")
print(f"Loaded {len(movie_id_to_tmdb_id_map)} movie links.")

# --- 3. Transform (Group ratings into reviews) ---
print("Processing ratings into reviews...")
# Use defaultdict to automatically create an empty list for new keys
reviews_map = defaultdict(list)
processed_count = 0

start_time = time.time()

for row in df_ratings.itertuples():
    user_id_num = row.userId
    movie_id = row.movieId

    # 1. Find the tmdbId from the movieId
    tmdb_id_str = movie_id_to_tmdb_id_map.get(movie_id)

    # 2. Find the user info from the user_id
    user_info = user_id_to_info_map.get(user_id_num)

    if tmdb_id_str and user_info:
        # 3. Create the review object
        review_object = {
            "user_id": user_info['_id'],  # The MongoDB ObjectId
            "user_name": user_info['name'],  # Denormalized name
            "rating": row.rating,
            "text": ""  # The CSV has no review text, so we leave it blank
        }

        # 4. Add it to our map
        reviews_map[tmdb_id_str].append(review_object)
        processed_count += 1

print(f"Processed {processed_count} ratings into reviews.")

# --- 4. Load (Update Movies in Bulk) ---
if not reviews_map:
    print("No reviews were created. Check your data.")
    exit()

print("Preparing to update movies in MongoDB...")

# First, clear all old reviews to avoid duplicates
print("Clearing old reviews from all movies...")
movies_collection.update_many(
    {},  # Match all documents
    {"$set": {"reviews": []}}  # Set 'reviews' to an empty array
)

# Now, create a list of bulk update operations
operations = []
for tmdb_id, reviews_list in reviews_map.items():
    # We need to find the movie by its 'id' field,
    # which we set as the tmdbId in the first ETL script
    operations.append(
        UpdateOne(
            {"id": tmdb_id},  # Find the movie with this 'id'
            {"$set": {"reviews": reviews_list}}  # Set its 'reviews' array
        )
    )

print(f"Applying {len(operations)} bulk updates...")
# Execute the bulk operation
result = movies_collection.bulk_write(operations)

end_time = time.time()

print("\n--- SUCCESS! ---")
print(f"Updated {result.modified_count} movies with new review arrays.")
print(f"Total time: {end_time - start_time:.2f} seconds.")
print("Your data is now fully loaded!")