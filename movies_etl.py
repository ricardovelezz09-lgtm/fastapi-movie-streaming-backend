import pandas as pd
from pymongo import MongoClient
import ast

# --- 1. Helper Functions ---

def parse_json_string(data):
    if pd.isna(data):
        return []
    try:
        return ast.literal_eval(data)
    except (ValueError, SyntaxError):
        return []

def get_director(crew_list):
    for member in crew_list:
        if member.get('job') == 'Director':
            return member.get('name')
    return None

# --- 2. MongoDB Connection ---
CLIENT_URL = "mongodb://localhost:27017/"
DB_NAME = "moviePlatform"

print("Connecting to MongoDB...")
client = MongoClient(CLIENT_URL)
db = client[DB_NAME]
collection = db.movies

# --- 3. Extract (Read CSVs) ---
print("Reading CSV files...")
try:
    df_meta = pd.read_csv('movies_metadata.csv', low_memory=False)
    df_credits = pd.read_csv('credits.csv')
except FileNotFoundError:
    print("ERROR: Make sure 'movies_metadata.csv' and 'credits.csv' are in the same folder.")
    exit()

# --- 4. Transform (Clean & Merge) ---
print("Transforming data...")

df_meta = df_meta[pd.to_numeric(df_meta['id'], errors='coerce').notna()]
df_meta['id'] = df_meta['id'].astype(str)
df_credits['id'] = df_credits['id'].astype(str)

print("Merging metadata and credits...")
df = pd.merge(df_meta, df_credits, on='id')

print("Parsing 'genres', 'cast', and 'crew'...")
df['genres'] = df['genres'].apply(parse_json_string)
df['cast'] = df['cast'].apply(parse_json_string)
df['crew'] = df['crew'].apply(parse_json_string)

print("Creating final schema...")
df['director'] = df['crew'].apply(get_director)
df['release_year'] = pd.to_datetime(df['release_date'], errors='coerce').dt.year
df['release_year'] = df['release_year'].fillna(0).astype(int)

# --- THIS IS THE FIX ---
# We are now including the 'id' field
df_final = df[[
    'id',  # <-- THE NEWLY ADDED FIELD
    'title',
    'release_year',
    'genres',
    'cast',
    'director',
    'vote_average',
    'popularity'
]].rename(columns={
    'vote_average': 'rating',
})
# ----------------------

df_final = df_final.dropna(subset=['title', 'director'])
movies_data = df_final.to_dict('records')
print(f"Prepared {len(movies_data)} movies for import.")

# --- 5. Load (Insert into DB) ---
if movies_data:
    print("Clearing old 'movies' collection...")
    collection.delete_many({})
    print(f"Inserting {len(movies_data)} movies into MongoDB...")
    collection.insert_many(movies_data)
    print("\n--- SUCCESS! (v2) ---")
    print("Movies collection is now loaded correctly with the 'id' field.")
else:
    print("No movie data was prepared. Check your CSV files.")