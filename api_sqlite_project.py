import requests
import sqlite3
import time
from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).parent
DB_NAME = BASE_DIR / "api_database.db"

BASE_URL = "https://jsonplaceholder.typicode.com"
USERS_URL = f"{BASE_URL}/users"
POSTS_URL = f"{BASE_URL}/posts"


def fetch_data(url):
    response = requests.get(url, timeout=20)
    response.raise_for_status()
    data = response.json()

    if not isinstance(data, list):
        raise ValueError("Unexpected API response format")

    return data


def create_database():
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                name TEXT,
                email TEXT,
                city TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY,
                user_id INTEGER,
                title TEXT,
                body TEXT,
                FOREIGN KEY (user_id)
                REFERENCES users(id)
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sync_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_at TEXT,
                completed_at TEXT,
                duration_seconds REAL,
                users_count INTEGER,
                posts_count INTEGER
            )
        """)

        # Check existing columns
        columns = [
            row[1]
            for row in cursor.execute(
                "PRAGMA table_info(sync_history)"
            )
        ]

        if "started_at" not in columns:
            cursor.execute("""
                ALTER TABLE sync_history
                ADD COLUMN started_at TEXT
            """)

        if "duration_seconds" not in columns:
            cursor.execute("""
                ALTER TABLE sync_history
                ADD COLUMN duration_seconds REAL
            """)


def save_users(users):
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()

        for user in users:
            cursor.execute("""
                INSERT INTO users (id, name, email, city)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    name = excluded.name,
                    email = excluded.email,
                    city = excluded.city
            """, (
                user["id"],
                user["name"],
                user["email"],
                user["address"]["city"]
            ))


def save_posts(posts):
    with sqlite3.connect(DB_NAME) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        cursor = conn.cursor()

        for post in posts:
            cursor.execute("""
                INSERT INTO posts (id, user_id, title, body)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    user_id = excluded.user_id,
                    title = excluded.title,
                    body = excluded.body
            """, (
                post["id"],
                post["userId"],
                post["title"],
                post["body"]
            ))


def get_statistics():
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*) AS total_users
            FROM users
        """)
        users_count = cursor.fetchone()["total_users"]

        cursor.execute("""
            SELECT COUNT(*) AS total_posts
            FROM posts
        """)
        posts_count = cursor.fetchone()["total_posts"]

        return users_count, posts_count


def get_user_report():
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                users.id,
                users.name,
                users.email,
                COUNT(posts.id) AS posts_count
            FROM users
            LEFT JOIN posts
            ON users.id = posts.user_id
            GROUP BY users.id, users.name, users.email
            ORDER BY posts_count DESC
        """)

        return cursor.fetchall()


def get_user_posts(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                posts.id,
                posts.title,
                users.name
            FROM posts
            JOIN users
            ON posts.user_id = users.id
            WHERE users.id = ?
        """, (user_id,))

        return cursor.fetchall()


def record_sync(
    started_at,
    completed_at,
    users_count,
    posts_count,
    duration
):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO sync_history (
                started_at,
                completed_at,
                users_count,
                posts_count,
                duration_seconds
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            started_at,
            completed_at,
            users_count,
            posts_count,
            duration
        ))


def main():
    try:
        print("Starting data collection...")

        started_at = datetime.now().isoformat(
            timespec="seconds"
        )

        start_time = time.perf_counter()

        users_data = fetch_data(USERS_URL)
        posts_data = fetch_data(POSTS_URL)

        print("API data received successfully!")

        create_database()
        save_users(users_data)
        save_posts(posts_data)

        print("Database updated successfully!")

        users_count, posts_count = get_statistics()

        end_time = time.perf_counter()

        completed_at = datetime.now().isoformat(
            timespec="seconds"
        )

        duration = end_time - start_time

        record_sync(
            started_at,
            completed_at,
            users_count,
            posts_count,
            duration
        )

        print("\nDatabase Statistics")
        print("Total users:", users_count)
        print("Total posts:", posts_count)
        print("Sync duration:", round(duration, 2), "seconds")

        print("\nUser Report")
        report = get_user_report()

        for row in report:
            print(row["name"], "| Posts:", row["posts_count"])

        print("\nSearch posts for user 2")
        user_posts = get_user_posts(2)

        for post in user_posts:
            print(post["title"])

        print("\nProcess completed successfully!")

    except requests.exceptions.RequestException as error:
        print("API connection error:", error)

    except sqlite3.Error as error:
        print("Database error:", error)

    except (KeyError, ValueError, TypeError) as error:
        print("Data processing error:", error)


if __name__ == "__main__":
    main()
  
  
  
