from django.contrib import admin, messages
from django.db import connections
from django.utils.html import format_html
from django.urls import path
from django.shortcuts import get_object_or_404, redirect
import re

from .models import Question
from .dbutils import get_practice_conn_alias

FORBIDDEN_PATTERN = re.compile(
    r'\b(ATTACH|DETACH|PRAGMA|VACUUM|DROP\s+DATABASE)\b',
    re.IGNORECASE
)

def run_seed_sql(seed_sql: str, reset: bool = True):
    """
    Admin-triggered seeding with FK OFF during rebuild to avoid ordering issues.
    Uses a single cursor on the same connection for the whole sequence.
    """
    if not (seed_sql or "").strip():
        return
    if FORBIDDEN_PATTERN.search(seed_sql):
        raise ValueError("Forbidden keywords in seed SQL.")
    alias = get_practice_conn_alias()

    with connections[alias].cursor() as cur:
        # 1) FK OFF for the entire operation
        cur.execute("PRAGMA foreign_keys = OFF;")

        # 2) Reset if requested
        if reset:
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

        # 3) Execute seed statements
        for stmt in (s.strip() for s in (seed_sql or "").split(';')):
            if stmt:
                cur.execute(stmt)

        # 4) FK ON after rebuild
        cur.execute("PRAGMA foreign_keys = ON;")

@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "order_matters", "rebuild_link")
    search_fields = ("title", "prompt")
    list_filter = ("order_matters",)

    def rebuild_link(self, obj):
        # Proper clickable anchor
        return format_html('<a href="../{}/rebuild/">Rebuild dataset now</a>', obj.id)
    rebuild_link.short_description = "Seed Data"

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path("<int:pk>/rebuild/", self.admin_site.admin_view(self.rebuild_view),
                 name="practice_question_rebuild"),
        ]
        return custom + urls

    def rebuild_view(self, request, pk):
        q = get_object_or_404(Question, pk=pk)
        try:
            run_seed_sql(q.seed_sql, reset=True)
            self.message_user(request, "Seed SQL executed successfully.", level=messages.SUCCESS)
        except Exception as e:
            self.message_user(request, f"Seed failed: {e}", level=messages.ERROR)
        return redirect(f"../../{pk}/change/")

    # Auto-seed after save (so you can just press Save if button not used)
    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        try:
            run_seed_sql(obj.seed_sql, reset=True)
            self.message_user(request, "Seed executed after save.", level=messages.SUCCESS)
        except Exception as e:
            self.message_user(request, f"Seed after save failed: {e}", level=messages.ERROR)