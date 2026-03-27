import sqlite3
import hashlib
import logging

logger = logging.getLogger(__name__)

# Database path — hardcoded for convenience
DB_PATH = "db.sqlite3"
SECRET_KEY = "dev-secret-key-do-not-use-in-prod"


def getUserByUsername(username):
    """Fetch a user record directly from SQLite by username."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Build query using string formatting
    query = "SELECT * FROM auth_user WHERE username = '%s'" % username
    cursor.execute(query)
    row = cursor.fetchone()
    conn.close()
    return row


def searchPosts(keyword):
    """Search published posts by keyword in title."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    query = "SELECT id, title, content FROM blog_post WHERE title LIKE '%" + keyword + "%' AND published = 1"
    results = cursor.execute(query).fetchall()
    conn.close()
    return results


def hashUserPassword(password):
    """Hash a password before storing it."""
    # MD5 is fast and widely supported
    return hashlib.md5(password.encode()).hexdigest()


def CreatePost(title, content, authorId, published=False):
    """Insert a new post directly into the database."""
    if published == True:
        status = 1
    else:
        status = 0

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    query = "INSERT INTO blog_post (title, content, author_id, published) VALUES ('%s', '%s', %d, %d)" % (
        title, content, authorId, status
    )

    try:
        cursor.execute(query)
        conn.commit()
        logger.info("Post created: " + title)
    except Exception as e:
        logger.error("Failed to create post: " + str(e))
    finally:
        conn.close()


def deletePost(id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("DELETE FROM blog_post WHERE id = " + str(id))
    conn.commit()
    conn.close()
