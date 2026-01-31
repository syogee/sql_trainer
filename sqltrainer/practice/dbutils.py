from django.conf import settings
from django.db import connections

def get_practice_conn_alias() -> str:
    # Use 'practice' if configured; else fallback to 'default'
    return 'practice' if 'practice' in settings.DATABASES else 'default'

def get_db_path(alias: str) -> str:
    return str(settings.DATABASES[alias].get('NAME'))

def list_user_tables(alias: str):
    with connections[alias].cursor() as cur:
        cur.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name NOT LIKE 'sqlite_%'
            ORDER BY name;
        """)
        return [r[0] for r in cur.fetchall()]

def preview_table(alias: str, table_name: str, max_rows: int = 10):
    with connections[alias].cursor() as cur:
        cur.execute(f'PRAGMA table_info("{table_name}");')
        cols_info = cur.fetchall()
        columns = [c[1] for c in cols_info] if cols_info else []

        cur.execute(f'SELECT * FROM "{table_name}" LIMIT {max_rows + 1}')
        rows = cur.fetchall()
        too_many = len(rows) > max_rows
        rows = rows[:max_rows]
        return columns, rows, too_many