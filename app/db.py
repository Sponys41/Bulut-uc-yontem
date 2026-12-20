import os
import threading

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# Bağlantı bilgisi koddan ayrı, ortam değişkeninden okunuyor.
# Değişken yoksa bilgisayardaki Docker veritabanına bağlanılıyor.
DATABASE_URL = os.getenv(
    "DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/notlar"
)
POOL_MAX = int(os.getenv("DB_POOL_MAX", "5"))

CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS notes (
    id SERIAL PRIMARY KEY,
    title TEXT NOT NULL,
    content TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

_pool = None
_lock = threading.Lock()


def get_pool() -> ConnectionPool:
    """Havuzu ilk veritabanı isteğinde oluşturur, tabloyu da hazırlar."""
    global _pool
    if _pool is None:
        with _lock:
            if _pool is None:
                pool = ConnectionPool(
                    DATABASE_URL,
                    min_size=1,
                    max_size=POOL_MAX,
                    kwargs={"row_factory": dict_row},
                    open=True,
                )
                with pool.connection() as conn:
                    conn.execute(CREATE_TABLE)
                _pool = pool
    return _pool