# Movie Streaming Platform Backend

This project is a complete backend for a movie streaming platform, built with Python, FastAPI, and MongoDB. It fulfills all requirements of the design and implementation scenario, including data ingestion from CSVs, a nested-document schema, and a hybrid search API.

## 🚀 Features

* **FastAPI Backend:** A high-performance API server.
* **MongoDB Schema:** A non-relational schema designed for performance, using embedded documents for reviews and watch history.
* **ETL Pipeline:** A set of Python scripts to extract, transform, and load data from multiple CSV files into the database.
* **Hybrid Search:** A powerful search endpoint (`/movies/search`) that ranks results using a weighted formula (50% text similarity, 30% rating, 20% popularity).
* **Aggregation Reporting:** An endpoint to calculate and return the "Top 5 Most-Watched Movies of All Time."

## 💻 Tech Stack

* **Database:** MongoDB
* **Backend:** Python 3, FastAPI
* **Server:** Uvicorn
* **Data Processing:** Pandas
* **MongoDB Driver:** Pymongo

---

## 🏛️ Database Schema

The database (`moviePlatform`) consists of two main collections: `movies` and `users`.

### 1. `movies` Collection

This collection stores all movie-specific details. `genres` and `cast` are nested as arrays. The `reviews` array is also nested, with each review object referencing a `user_id`.

**Sample `movies` Document:**
```json
{
  "_id": ObjectId("68f8ea531d9421a715f04fb4"),
  "id": "680",
  "title": "Pulp Fiction",
  "release_year": 1994,
  "genres": [
    { "id": 53, "name": "Thriller" },
    { "id": 80, "name": "Crime" }
  ],
  "cast": [
    {
      "name": "John Travolta",
      "character": "Vincent Vega"
    },
    {
      "name": "Samuel L. Jackson",
      "character": "Jules Winnfield"
    }
  ],
  "director": "Quentin Tarantino",
  "rating": "8.3",
  "popularity": "48.272",
  "reviews": [
    {
      "user_id": ObjectId("6536b3f960f212239638c44c"),
      "user_name": "User 1",
      "rating": 5.0,
      "text": ""
    }
  ]
}
```
### 2. `users` Collection

This collection stores user data. The user's `watch_history` is embedded as an array, which is ideal for efficiently fetching a specific user's history.

**Sample `users` Document:**
```json
{
  "_id": ObjectId("6536b3f960f212239638c44c"),
  "user_id_num": 1,
  "name": "User 1",
  "email": "user1@example.com",
  "subscription_type": "Premium",
  "watch_history": [
    {
      "movie_id": "680",
      "movie_title": "Pulp Fiction",
      "user_rating": 5.0,
      "timestamp": "2015-02-24T18:49:14Z",
      "watch_duration": 0
    },
    {
      "movie_id": "550",
      "movie_title": "Fight Club",
      "user_rating": 4.0,
      "timestamp": "2015-02-24T18:49:20Z",
      "watch_duration": 0
    }
  ]
}
```
