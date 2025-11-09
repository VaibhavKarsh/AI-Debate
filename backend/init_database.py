"""
Initialize database with all tables including tournament support.
"""

import logging
logging.basicConfig(level=logging.INFO)

# Import database initialization
from database.db import init_db

if __name__ == "__main__":
    print("=" * 60)
    print("INITIALIZING DATABASE")
    print("=" * 60)
    init_db()
    print("=" * 60)
    print("✅ Database initialized successfully!")
    print("=" * 60)
