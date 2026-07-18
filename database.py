import os
import sqlite3
from flask import current_app, g


def get_db_path(config_path=None):
    if config_path:
        return config_path
    return current_app.config.get("DATABASE_PATH") or os.path.join(os.path.dirname(__file__), "app.db")


def get_db():
    if "db" not in g:
        conn = sqlite3.connect(get_db_path())
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        g.db = conn
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(db_path=None):
    path = db_path or get_db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            brand TEXT NOT NULL,
            earnings REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            advance_paid INTEGER NOT NULL DEFAULT 0,
            advance_amount REAL NOT NULL DEFAULT 0,
            final_amount REAL NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS payouts (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          sale_id INTEGER NOT NULL,
          user_id INTEGER NOT NULL,
          amount REAL NOT NULL,
          payout_type TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'Completed',
          
          retry_count INTEGER NOT NULL DEFAULT 0,
          failure_reason TEXT DEFAULT NULL,

          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
          
          FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
          FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
          );
        CREATE TABLE IF NOT EXISTS withdrawals (
         id INTEGER PRIMARY KEY AUTOINCREMENT,
         user_id INTEGER NOT NULL,
         amount REAL NOT NULL,
         status TEXT NOT NULL DEFAULT 'Completed',
        
         last_withdrawal_at TEXT DEFAULT NULL,
        
         requested_at TEXT DEFAULT CURRENT_TIMESTAMP,
         processed_at TEXT DEFAULT CURRENT_TIMESTAMP,
        
         FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
         ); 
        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL,
            message TEXT NOT NULL,
            user_id INTEGER,
            sale_id INTEGER,
            payout_id INTEGER,
            withdrawal_id INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        );
        """

    )
    # Create Indexes
    conn.executescript("""
    CREATE INDEX IF NOT EXISTS idx_sales_status
    ON sales(status);

    CREATE INDEX IF NOT EXISTS idx_sales_user
    ON sales(user_id);

    CREATE INDEX IF NOT EXISTS idx_payout_user
    ON payouts(user_id);

    CREATE INDEX IF NOT EXISTS idx_withdrawal_user
    ON withdrawals(user_id);
    """)

    conn.commit()
    conn.close()
