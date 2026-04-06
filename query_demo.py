"""
Query Optimization Demo - Simple LMS
=====================================
Menunjukkan N+1 problem dan solusinya dengan select_related / prefetch_related.

Cara menjalankan:
    docker compose exec web python query_demo.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from django.db import connection, reset_queries
from django.conf import settings

settings.DEBUG = True  # Aktifkan query logging

from apps.courses.models import Course, Enrollment
from apps.users.models import User


def count_queries(func):
    """Decorator: print jumlah query SQL yang dieksekusi."""
    def wrapper(*args, **kwargs):
        reset_queries()
        result = func(*args, **kwargs)
        total = len(connection.queries)
        print(f"  → Total queries: {total}\n")
        return result
    return wrapper


# ─────────────────────────────────────────
# DEMO 1 — N+1 Problem (BAD)
# ─────────────────────────────────────────

@count_queries
def demo_n_plus_1():
    print("=" * 55)
    print("❌  DEMO 1: N+1 Problem (tanpa optimasi)")
    print("=" * 55)
    print("  courses = Course.objects.all()")
    print("  for c in courses:")
    print("      print(c.instructor.username)  ← query per kursus!\n")

    courses = Course.objects.all()           # Query 1: ambil semua course
    for course in courses:
        # Setiap akses .instructor memicu 1 query tambahan → N queries
        _ = course.instructor.username
        _ = course.category


# ─────────────────────────────────────────
# DEMO 2 — Optimized dengan select_related (GOOD)
# ─────────────────────────────────────────

@count_queries
def demo_select_related():
    print("=" * 55)
    print("✅  DEMO 2: select_related (JOIN untuk FK/OneToOne)")
    print("=" * 55)
    print("  courses = Course.objects.select_related(")
    print("      'instructor', 'category', 'category__parent')")
    print("  → Hanya 1 query dengan JOIN\n")

    courses = Course.objects.select_related(
        'instructor',
        'category',
        'category__parent',     # Traversal ke parent category
    )
    for course in courses:
        _ = course.instructor.username   # Tidak ada query tambahan
        _ = course.category


# ─────────────────────────────────────────
# DEMO 3 — Optimized dengan prefetch_related (GOOD)
# ─────────────────────────────────────────

@count_queries
def demo_prefetch_related():
    print("=" * 55)
    print("✅  DEMO 3: prefetch_related (untuk ManyToMany / reverse FK)")
    print("=" * 55)
    print("  courses = Course.objects.prefetch_related('lessons')")
    print("  → 2 queries total (1 course + 1 lessons), bukan N+1\n")

    courses = Course.objects.prefetch_related('lessons')
    for course in courses:
        # lessons sudah di-prefetch, tidak ada query tambahan
        lesson_titles = [l.title for l in course.lessons.all()]


# ─────────────────────────────────────────
# DEMO 4 — for_listing() Custom Manager (BEST)
# ─────────────────────────────────────────

@count_queries
def demo_for_listing():
    print("=" * 55)
    print("✅  DEMO 4: Course.objects.for_listing() — Custom Manager")
    print("=" * 55)
    print("  Menggabungkan select_related + prefetch_related + annotate")
    print("  dalam satu method yang reusable\n")

    courses = Course.objects.for_listing()
    for course in courses:
        _ = course.instructor.username
        _ = course.category
        _ = course.lesson_count        # Dari annotate, bukan query baru
        _ = course.enrollment_count    # Dari annotate, bukan query baru


# ─────────────────────────────────────────
# DEMO 5 — Student Dashboard (for_student_dashboard)
# ─────────────────────────────────────────

@count_queries
def demo_student_dashboard():
    print("=" * 55)
    print("✅  DEMO 5: Enrollment.objects.for_student_dashboard()")
    print("=" * 55)
    print("  Prefetch enrollments + lessons + progress sekaligus\n")

    student = User.objects.filter(role='student').first()
    if not student:
        print("  (Tidak ada student di database, skip demo ini)\n")
        return

    enrollments = Enrollment.objects.for_student_dashboard(student)
    for enrollment in enrollments:
        course   = enrollment.course
        lessons  = list(course.lessons.all())        # Sudah di-prefetch
        progress = list(enrollment.progresses.all()) # Sudah di-prefetch
        pct      = enrollment.progress_percentage
        print(f"  Course: {course.title} | Progress: {pct}%")


# ─────────────────────────────────────────
# DEMO 6 — Print actual SQL queries
# ─────────────────────────────────────────

def demo_show_sql():
    print("=" * 55)
    print("🔍  DEMO 6: Lihat SQL yang dihasilkan")
    print("=" * 55)

    reset_queries()
    list(Course.objects.for_listing())
    print(f"\n  Total queries: {len(connection.queries)}")
    for i, q in enumerate(connection.queries, 1):
        sql_preview = q['sql'][:120].replace('\n', ' ')
        print(f"\n  Query {i} ({q['time']}s):")
        print(f"  {sql_preview}...")


# ─────────────────────────────────────────
# Run all demos
# ─────────────────────────────────────────

if __name__ == '__main__':
    print("\n" + "━" * 55)
    print("  QUERY OPTIMIZATION DEMO — Simple LMS")
    print("━" * 55 + "\n")

    demo_n_plus_1()
    demo_select_related()
    demo_prefetch_related()
    demo_for_listing()
    demo_student_dashboard()
    demo_show_sql()

    print("\n" + "━" * 55)
    print("  RINGKASAN")
    print("━" * 55)
    print("""
  | Teknik                 | Kapan dipakai                        |
  |------------------------|--------------------------------------|
  | select_related         | ForeignKey & OneToOne (JOIN SQL)     |
  | prefetch_related       | ManyToMany & reverse FK              |
  | annotate + Count       | Hitung agregasi tanpa loop Python    |
  | Custom Manager/QS      | Reuse query logic di seluruh project |
  | Prefetch(queryset=...) | Prefetch dengan filter/ordering      |
    """)
