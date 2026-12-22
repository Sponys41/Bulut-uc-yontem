import os
import threading
import time
from contextlib import contextmanager

import pymssql

# Havuzda en fazla kaç bağlantı açılabileceği
POOL_MAX = int(os.getenv("DB_POOL_MAX", "5"))
# Bu süreden (saniye) uzun boşta kalan bağlantı, kullanılmadan önce denenir
CHECK_AFTER = 60

CREATE_TABLE = """
IF OBJECT_ID(N'dbo.notes', N'U') IS NULL
CREATE TABLE dbo.notes (
    id INT IDENTITY(1,1) PRIMARY KEY,
    title NVARCHAR(200) NOT NULL,
    content NVARCHAR(MAX) NOT NULL,
    created_at DATETIME2(3) NOT NULL DEFAULT SYSUTCDATETIME()
)
"""

_slots = threading.BoundedSemaphore(POOL_MAX)
_idle = []  # (bağlantı, son kullanım zamanı)
_lock = threading.Lock()
_table_ready = False


def _connect():
    return pymssql.connect(
        server=os.environ["DB_SERVER"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        database=os.getenv("DB_NAME", "notlar"),
        as_dict=True,
        login_timeout=30,
        timeout=30,
        tds_version="7.4",
        encryption="require",
    )


def _take():
    """Boşta sağlam bir bağlantı varsa onu, yoksa yenisini verir."""
    while _idle:
        try:
            conn, last_used = _idle.pop()
        except IndexError:
            break
        if time.monotonic() - last_used < CHECK_AFTER:
            return conn
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                cur.fetchall()
            return conn
        except pymssql.Error:
            conn.close()
    return _connect()


def _prepare_table(conn):
    """Tabloyu ilk veritabanı isteğinde bir kez oluşturur."""
    global _table_ready
    if _table_ready:
        return
    with _lock:
        if not _table_ready:
            with conn.cursor() as cur:
                cur.execute(CREATE_TABLE)
            conn.commit()
            _table_ready = True


@contextmanager
def get_cursor():
    """Havuzdan bağlantı alır, iş başarılıysa kaydeder ve bağlantıyı geri koyar."""
    with _slots:
        conn = _take()
        try:
            _prepare_table(conn)
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except BaseException:
            conn.close()
            raise
        _idle.append((conn, time.monotonic()))