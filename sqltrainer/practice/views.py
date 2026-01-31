from django.shortcuts import render
from django.core.paginator import Paginator, EmptyPage
from django.db import connections
from django.utils.html import escape
from .models import Question
import re

from .dbutils import (
    get_practice_conn_alias, list_user_tables, preview_table, get_db_path
)

# ---------- Safety: allow only read-only (SELECT/CTE) ----------
FORBIDDEN_IN_RUN = re.compile(
    r'(?i)\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|ATTACH|DETACH|PRAGMA|VACUUM|REPLACE|TRIGGER)\b'
)

# Accept queries that start with SELECT or WITH, allowing leading comments/whitespace/parentheses
READONLY_START = re.compile(
    r"""(?isx)
    ^\s*
    (?:--[^\n]*\n|\s|/\*.*?\*/)*   # optional comments/whitespace
    (?:\(+\s*)*                    # optional leading parentheses
    (?:
        select\b
      | with\b
    )
    """,
)

def is_safe_select(sql: str) -> bool:
    s = (sql or "").strip()
    if not s:
        return False

    if not READONLY_START.search(s):
        return False

    if FORBIDDEN_IN_RUN.search(s):
        return False

    # Allow at most one trailing semicolon at end; block multiple statements
    tmp = s.rstrip()
    if ";" in tmp[:-1]:
        return False

    return True

def execute_select(sql: str, max_rows: int):
    alias = get_practice_conn_alias()
    with connections[alias].cursor() as cur:
        cur.execute("PRAGMA query_only = ON;")
        cur.execute(sql)
        columns = [c[0] for c in (cur.description or [])]
        rows = cur.fetchmany(max_rows + 1)
        too_many = len(rows) > max_rows
        rows = rows[:max_rows]
        return columns, rows, too_many

def normalize_result(columns, rows, order_matters: bool):
    data = [tuple(r) for r in rows]
    if order_matters:
        return ("ordered", columns, data)
    else:
        return ("unordered", columns, frozenset(data))

# ---------- Manage practice DB per question ----------
CREATE_TABLE_RE = re.compile(
    r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(".*?"|`.*?`|\[.*?\]|[A-Za-z_][A-Za-z0-9_]*)',
    re.IGNORECASE | re.DOTALL
)

def extract_create_table_names(seed_sql: str):
    names = []
    for m in CREATE_TABLE_RE.finditer(seed_sql or ""):
        raw = m.group(1).strip()
        if (raw.startswith('"') and raw.endswith('"')) or \
           (raw.startswith('`') and raw.endswith('`')) or \
           (raw.startswith('[') and raw.endswith(']')):
            raw = raw[1:-1]
        names.append(raw)
    seen, out = set(), []
    for n in names:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out

def wipe_and_seed_single_cursor(seed_sql: str):
    """
    Do a full reset+seed using a single cursor on the same connection:
      - foreign_keys OFF
      - drop all user tables/views
      - execute all seed statements in order
      - foreign_keys ON
    This avoids FK failures caused by PRAGMA scope or implicit commits.
    """
    alias = get_practice_conn_alias()
    with connections[alias].cursor() as cur:
        # 1) Turn off FK checks for the entire sequence
        cur.execute("PRAGMA foreign_keys = OFF;")

        # 2) Drop all user tables/views
        cur.execute("""
            SELECT name, type FROM sqlite_master
            WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%';
        """)
        objs = cur.fetchall()
        for name, typ in objs:
            if typ == 'table':
                cur.execute(f'DROP TABLE IF EXISTS "{name}";')
            elif typ == 'view':
                cur.execute(f'DROP VIEW IF EXISTS "{name}";')

        # 3) Run seed statements (if any)
        if (seed_sql or "").strip():
            for stmt in (s.strip() for s in (seed_sql or "").split(';')):
                if stmt:
                    cur.execute(stmt)

        # 4) Re-enable FK checks
        cur.execute("PRAGMA foreign_keys = ON;")

def reset_and_seed(seed_sql: str):
    """Wrapper used by the view on GET (per-question reseed)."""
    wipe_and_seed_single_cursor(seed_sql)

def get_dataset_preview_for_question(question, max_rows_per_table: int = 10):
    alias = get_practice_conn_alias()
    all_tables = list_user_tables(alias)
    expected = extract_create_table_names(question.seed_sql) if question else []
    tables = [t for t in all_tables if not expected or t in expected]

    out = []
    for t in tables:
        cols, rows, too_many = preview_table(alias, t, max_rows=max_rows_per_table)
        out.append({
            "name": t,
            "columns": cols,
            "rows": rows,
            "too_many": too_many,
        })
    return out

# ---------- View ----------
def practice_page(request):
    qs = Question.objects.all()
    page_number = request.GET.get("page", "1")
    paginator = Paginator(qs, 1)  # one question per page

    try:
        page_obj = paginator.page(page_number)
    except EmptyPage:
        page_obj = paginator.page(paginator.num_pages)

    question = page_obj.object_list[0] if page_obj.object_list else None
    alias = get_practice_conn_alias()

    # Reseed on GET so each question page shows its own tables
    if request.method == "GET" and question:
        reset_and_seed(question.seed_sql)

    ctx = {
        "page_obj": page_obj,
        "question": question,
        "run_result": None,
        "run_error": None,
        "submit_result": None,
        "answer_preview": None,    # ✅ added for Answer modal
        "too_many": False,
        "user_sql": request.POST.get("user_sql", "").strip() if request.method == "POST" else "",
        "dataset_tables": get_dataset_preview_for_question(question, max_rows_per_table=10) if question else [],
        "debug_db_alias": alias,
        "debug_db_path": get_db_path(alias),
    }

    if request.method == "POST" and question:
        user_sql = request.POST.get("user_sql", "").strip()
        action = request.POST.get("action")

        try:
            # Validate user SQL only for actions that execute user-supplied SQL
            if action in ("run", "submit") and not is_safe_select(user_sql):
                ctx["run_error"] = "Only read-only SELECT statements are allowed."
                return render(request, "practice/practice.html", ctx)

            if action == "run":
                cols, rows, too_many = execute_select(user_sql, question.max_rows)
                ctx["run_result"] = (cols, rows)
                ctx["too_many"] = too_many

            elif action == "submit":
                u_cols, u_rows, _ = execute_select(user_sql, question.max_rows * 10)
                s_cols, s_rows, _ = execute_select(question.solution_sql, question.max_rows * 10)

                user_norm = normalize_result(u_cols, u_rows, question.order_matters)
                sol_norm = normalize_result(s_cols, s_rows, question.order_matters)

                if question.order_matters:
                    correct = (u_cols == s_cols and user_norm == sol_norm)
                else:
                    correct = (len(u_cols) == len(s_cols) and user_norm == sol_norm)

                ctx["submit_result"] = {
                    "correct": correct,
                    "expected_columns": s_cols,
                    "expected_rows_sample": s_rows[:5],
                }

            elif action == "answer":
                # ✅ Execute only the trusted solution SQL and show result table in a modal
                s_cols, s_rows, _ = execute_select(question.solution_sql, question.max_rows * 10)
                ctx["answer_preview"] = {
                    "columns": s_cols,
                    "rows": s_rows[:question.max_rows],
                    "truncated": len(s_rows) > question.max_rows,
                }

            else:
                ctx["run_error"] = "Unknown action."
        except Exception as e:
            ctx["run_error"] = f"Execution error: {escape(str(e))}"

    return render(request, "practice/practice.html", ctx)