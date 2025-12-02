import uvicorn  # The server that runs FastAPI
from fastapi import FastAPI, HTTPException
from pymongo import MongoClient
from bson import ObjectId  # <-- CRITICAL: To convert string IDs to Mongo's _id
from bson.errors import InvalidId  # <-- To handle bad ID errors
from datetime import datetime, timedelta
# --- 1. Create FastAPI App ---
app = FastAPI(
    title="Movie Streaming Platform API",
    description="API for managing movies, users, and watch history."
)

# --- 2. Connect to MongoDB ---
CLIENT_URL = "mongodb://localhost:27017/"
DB_NAME = "moviePlatform"

try:
    client = MongoClient(CLIENT_URL)
    db = client[DB_NAME]
    users_collection = db.users
    movies_collection = db.movies
    print("Connected to MongoDB successfully!")
except Exception as e:
    print(f"Error connecting to MongoDB: {e}")
    # In a real app, you might exit or have retry logic
    exit()


# --- 3. Implement API 1: User's Watch History ---
# We define the API path and the HTTP method (GET)
@app.get("/users/{user_id}/history")
async def get_user_history(user_id: str):
    """
    Fetches a user's complete document, including their watch history.
    """
    try:
        # Convert the user_id string from the URL into a MongoDB ObjectId
        obj_id = ObjectId(user_id)
    except InvalidId:
        # If the string is not a valid ObjectId, raise a 400 error
        raise HTTPException(status_code=400, detail=f"Invalid user ID format: {user_id}")

    # Find one user in the collection that matches the _id
    user = users_collection.find_one({"_id": obj_id})

    if user:
        # --- IMPORTANT ---
        # MongoDB's _id (ObjectId) and dates are not default JSON serializable.
        # We must convert the _id to a string before sending it back.
        user["_id"] = str(user["_id"])

        # FastAPI is smart enough to convert the 'timestamp' datetime objects
        # in watch_history into standard ISO date strings automatically.

        return user
    else:
        # If 'user' is None (not found), raise a 404 error
        raise HTTPException(status_code=404, detail=f"User not found with id: {user_id}")





# --- 5. Implement API 2: Movie Reviews ---
@app.get("/movies/{movie_id}/reviews")
async def get_movie_reviews(movie_id: str):
    """
    Fetches a movie's details, focusing on its nested 'reviews' array.

    NOTE: In our ETL, the movie 'id' (tmdbId) was stored as a string.
    We are NOT querying by the MongoDB '_id' field here, but by the 'id' field
    we imported from the CSV.
    """

    # We query by the 'id' field, which is the string tmdbId.
    # No ObjectId conversion is needed here.
    movie = movies_collection.find_one(
        {"id": movie_id},
        {"title": 1, "reviews": 1}  # <-- This is a 'projection'
    )

    # A projection tells Mongo to ONLY return the 'title' and 'reviews' fields.
    # This is much more efficient than sending the entire, large movie doc.

    if movie:
        # Convert the document's _id to a string so it's JSON serializable
        movie["_id"] = str(movie["_id"])

        # FastAPI will handle the nested 'user_id' (ObjectId) in the
        # reviews array, but it's good practice to handle it ourselves.
        if "reviews" in movie:
            for review in movie["reviews"]:
                review["user_id"] = str(review["user_id"])

        return movie
    else:
        # If 'movie' is None (not found), raise a 404 error
        raise HTTPException(status_code=404, detail=f"Movie not found with id: {movie_id}")


# --- 6. Implement API 3: Hybrid Search (CORRECTED) ---
@app.get("/movies/search")
async def search_movies(query: str):
    """
    Performs a hybrid search for movies based on a query.

    Ranks results by a weighted formula:
    - 50% Text Search Similarity
    - 30% Rating
    - 20% Popularity
    """
    if not query:
        raise HTTPException(status_code=400, detail="Query parameter 'query' is required.")

    # --- This is the Aggregation Pipeline ---
    pipeline = [
        {
            # 1. Perform the text search
            "$match": {
                "$text": {
                    "$search": query
                }
            }
        },
        {
            # 2. Add new fields to the document
            "$addFields": {
                "similarity_score": {"$meta": "textScore"},

                # --- FIX 1: Convert 'rating' from string to number ---
                "normalized_rating": {
                    "$divide": [{"$toDouble": "$rating"}, 10]
                },

                # --- FIX 2: Convert 'popularity' from string to number ---
                "normalized_popularity": {
                    "$log10": {
                        "$add": [
                            {"$toDouble": "$popularity"},  # Convert to number
                            1
                        ]
                    }
                }
            }
        },
        {
            # 3. Apply the Hybrid Score formula
            "$addFields": {
                "hybrid_score": {
                    "$add": [
                        {"$multiply": ["$similarity_score", 0.5]},  # 50%
                        {"$multiply": ["$normalized_rating", 0.3]},  # 30%
                        {"$multiply": [
                            {"$divide": ["$normalized_popularity", 4]},  # Simple re-scale
                            0.2  # 20%
                        ]}
                    ]
                }
            }
        },
        {
            # 4. Sort by the new hybrid_score (highest first)
            "$sort": {
                "hybrid_score": -1
            }
        },
        {
            # 5. Limit to the top 20 results
            "$limit": 20
        },
        {
            # 6. Project only the fields we care about
            "$project": {
                "_id": 1,
                "title": 1,
                "director": 1,
                "rating": 1,
                "popularity": 1,
                "similarity_score": 1,
                "hybrid_score": 1
            }
        }
    ]

    # --- Run the pipeline ---
    try:
        results = list(movies_collection.aggregate(pipeline))

        # Convert all _id fields to strings for JSON
        for movie in results:
            movie["_id"] = str(movie["_id"])

        return results
    except Exception as e:
        # This can happen if the text index doesn't exist yet
        raise HTTPException(status_code=500, detail=f"Database query error: {e}")


# --- 7. Implement Aggregation API: Top 5 Movies ---
#
#  VVV  PASTE THE NEW FUNCTION HERE  VVV
#
@app.get("/reports/top-movies/monthly")
async def get_top_5_monthly():
    """
    Aggregation query: "Top 5 most-watched movies in the last month."

    This query runs on the 'users' collection.
    """

    # 1. Define "one month ago"
    one_month_ago = datetime.now() - timedelta(days=30)

    # 2. Define the aggregation pipeline
    pipeline = [
        {
            "$unwind": "$watch_history"  # <-- Here is the $unwind part
        },
        {
            "$group": {
                "_id": "$watch_history.movie_id",
                "movie_title": {"$first": "$watch_history.movie_title"},
                "watch_count": {"$sum": 1}
            }
        },
        {
            "$sort": {
                "watch_count": -1
            }
        },
        {
            "$limit": 5
        },
        {
            "$project": {
                "_id": 0,
                "movie_id": "$_id",
                "movie_title": 1,
                "watch_count": 1
            }
        }
    ]

    # 3. Run the aggregation
    try:
        results = list(users_collection.aggregate(pipeline))
        return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database query error: {e}")


# --- 4. Run the API Server ---
if __name__ == "__main__":
    # This block allows you to run the app by just pressing "Run" in PyCharm
    uvicorn.run(
        "main:app",  # 'main' is the filename (main.py), 'app' is the object (app = FastAPI())
        host="127.0.0.1",  # Run locally
        port=8000,  # On port 8000
        reload=True  # Server will auto-restart when you save changes
    )