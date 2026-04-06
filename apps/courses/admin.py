from django.contrib import admin
from django.utils.html import format_html
from .models import Category, Course, Lesson, Enrollment, Progress


# ── Inlines ──────────────────────────────────────────────────────────────────

class LessonInline(admin.TabularInline):
    model          = Lesson
    extra          = 1
    fields         = ('order', 'title', 'content_type', 'duration', 'is_free')
    ordering       = ('order',)
    show_change_link = True


class ProgressInline(admin.TabularInline):
    model          = Progress
    extra          = 0
    readonly_fields = ('student', 'lesson', 'is_completed', 'completed_at', 'last_accessed')
    can_delete     = False


# ── Category ─────────────────────────────────────────────────────────────────

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display   = ('name', 'parent', 'course_count', 'created_at')
    list_filter    = ('parent',)
    search_fields  = ('name',)
    prepopulated_fields = {'slug': ('name',)}
    ordering       = ('name',)

    @admin.display(description='# Courses')
    def course_count(self, obj):
        return obj.courses.count()


# ── Course ────────────────────────────────────────────────────────────────────

@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display   = (
        'title', 'instructor', 'category', 'level',
        'lesson_count', 'enrollment_count',
        'price_display', 'is_published', 'created_at',
    )
    list_filter    = ('is_published', 'level', 'category', 'instructor')
    search_fields  = ('title', 'description', 'instructor__username')
    prepopulated_fields = {'slug': ('title',)}
    list_editable  = ('is_published',)
    ordering       = ('-created_at',)
    date_hierarchy = 'created_at'
    inlines        = [LessonInline]

    fieldsets = (
        ('Basic Info', {
            'fields': ('title', 'slug', 'description', 'thumbnail')
        }),
        ('Classification', {
            'fields': ('instructor', 'category', 'level', 'price')
        }),
        ('Publishing', {
            'fields': ('is_published',)
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'instructor', 'category'
        ).prefetch_related('lessons', 'enrollments')

    @admin.display(description='Lessons')
    def lesson_count(self, obj):
        return obj.lessons.count()

    @admin.display(description='Enrolled')
    def enrollment_count(self, obj):
        return obj.enrollments.count()

    @admin.display(description='Price')
    def price_display(self, obj):
        if obj.price == 0:
            return format_html('<span style="color:green">Free</span>')
        return f'Rp {obj.price:,.0f}'


# ── Lesson ────────────────────────────────────────────────────────────────────

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display   = ('title', 'course', 'content_type', 'order', 'duration', 'is_free')
    list_filter    = ('content_type', 'is_free', 'course')
    search_fields  = ('title', 'course__title')
    ordering       = ('course', 'order')

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('course')


# ── Enrollment ────────────────────────────────────────────────────────────────

@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display   = ('student', 'course', 'status', 'progress_bar', 'enrolled_at')
    list_filter    = ('status', 'course', 'enrolled_at')
    search_fields  = ('student__username', 'course__title')
    readonly_fields = ('enrolled_at', 'completed_at')
    ordering       = ('-enrolled_at',)
    inlines        = [ProgressInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'student', 'course'
        ).prefetch_related('progresses')

    @admin.display(description='Progress')
    def progress_bar(self, obj):
        pct = obj.progress_percentage
        color = 'green' if pct == 100 else 'steelblue'
        return format_html(
            '<div style="width:100px;background:#eee;border-radius:4px">'
            '<div style="width:{pct}%;background:{color};height:12px;'
            'border-radius:4px;text-align:center;font-size:10px;color:white">'
            '{pct}%</div></div>',
            pct=pct, color=color,
        )


# ── Progress ──────────────────────────────────────────────────────────────────

@admin.register(Progress)
class ProgressAdmin(admin.ModelAdmin):
    list_display   = ('student', 'lesson', 'is_completed', 'completed_at', 'last_accessed')
    list_filter    = ('is_completed', 'lesson__course')
    search_fields  = ('student__username', 'lesson__title')
    readonly_fields = ('last_accessed',)

    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'student', 'lesson', 'lesson__course', 'enrollment'
        )
