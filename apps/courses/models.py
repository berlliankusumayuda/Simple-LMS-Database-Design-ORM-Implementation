from django.db import models
from django.conf import settings
from django.utils.text import slugify


# ─────────────────────────────────────────
# Custom QuerySets & Managers
# ─────────────────────────────────────────

class CourseQuerySet(models.QuerySet):
    def published(self):
        return self.filter(is_published=True)

    def for_listing(self):
        """
        Optimized for list view.
        Uses select_related  → instructor (1 JOIN)
        Uses prefetch_related → category, enrollments count
        Avoids N+1 problem.
        """
        return (
            self.published()
                .select_related('instructor', 'category', 'category__parent')
                .prefetch_related('lessons')
                .annotate(
                    enrollment_count=models.Count('enrollments', distinct=True),
                    lesson_count=models.Count('lessons', distinct=True),
                )
        )


class CourseManager(models.Manager):
    def get_queryset(self):
        return CourseQuerySet(self.model, using=self._db)

    def for_listing(self):
        return self.get_queryset().for_listing()

    def published(self):
        return self.get_queryset().published()


class EnrollmentQuerySet(models.QuerySet):
    def for_student_dashboard(self, student):
        """
        Optimized enrollment list with progress info.
        Prefetches course lessons and student progress in one go.
        """
        return (
            self.filter(student=student)
                .select_related('course', 'course__instructor', 'course__category')
                .prefetch_related(
                    models.Prefetch(
                        'course__lessons',
                        queryset=Lesson.objects.order_by('order'),
                    ),
                    models.Prefetch(
                        'progresses',
                        queryset=Progress.objects.filter(student=student),
                    ),
                )
                .order_by('-enrolled_at')
        )


class EnrollmentManager(models.Manager):
    def get_queryset(self):
        return EnrollmentQuerySet(self.model, using=self._db)

    def for_student_dashboard(self, student):
        return self.get_queryset().for_student_dashboard(student)


# ─────────────────────────────────────────
# Models
# ─────────────────────────────────────────

class Category(models.Model):
    """Self-referencing category for hierarchical structure."""
    name        = models.CharField(max_length=100, unique=True)
    slug        = models.SlugField(max_length=120, unique=True, blank=True)
    description = models.TextField(blank=True)
    parent      = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='children',
    )
    created_at  = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        if self.parent:
            return f"{self.parent.name} › {self.name}"
        return self.name

    class Meta:
        verbose_name        = 'Category'
        verbose_name_plural = 'Categories'
        ordering            = ['name']


class Course(models.Model):
    class Level(models.TextChoices):
        BEGINNER     = 'beginner',     'Beginner'
        INTERMEDIATE = 'intermediate', 'Intermediate'
        ADVANCED     = 'advanced',     'Advanced'

    title        = models.CharField(max_length=200)
    slug         = models.SlugField(max_length=220, unique=True, blank=True)
    description  = models.TextField()
    thumbnail    = models.ImageField(upload_to='courses/thumbnails/', blank=True, null=True)
    instructor   = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='courses_taught',
        limit_choices_to={'role': 'instructor'},
    )
    category     = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='courses',
    )
    level        = models.CharField(max_length=20, choices=Level.choices, default=Level.BEGINNER)
    is_published = models.BooleanField(default=False)
    price        = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    # Custom manager
    objects = CourseManager()

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    @property
    def is_free(self):
        return self.price == 0

    def __str__(self):
        return self.title

    class Meta:
        ordering = ['-created_at']


class Lesson(models.Model):
    class ContentType(models.TextChoices):
        VIDEO    = 'video',    'Video'
        ARTICLE  = 'article',  'Article'
        QUIZ     = 'quiz',     'Quiz'

    course       = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='lessons',
    )
    title        = models.CharField(max_length=200)
    content_type = models.CharField(max_length=20, choices=ContentType.choices, default=ContentType.VIDEO)
    content      = models.TextField(blank=True, help_text='Video URL or article content')
    duration     = models.PositiveIntegerField(default=0, help_text='Duration in minutes')
    order        = models.PositiveIntegerField(default=0, help_text='Display order within course')
    is_free      = models.BooleanField(default=False, help_text='Preview available without enrollment')
    created_at   = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.course.title}] {self.order}. {self.title}"

    class Meta:
        ordering            = ['course', 'order']
        unique_together     = [('course', 'order')]


class Enrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE    = 'active',    'Active'
        COMPLETED = 'completed', 'Completed'
        DROPPED   = 'dropped',   'Dropped'

    student     = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='enrollments',
        limit_choices_to={'role': 'student'},
    )
    course      = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name='enrollments',
    )
    status      = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    enrolled_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    # Custom manager
    objects = EnrollmentManager()

    @property
    def progress_percentage(self):
        total = self.course.lessons.count()
        if total == 0:
            return 0
        done = self.progresses.filter(is_completed=True).count()
        return round((done / total) * 100)

    def __str__(self):
        return f"{self.student.username} → {self.course.title}"

    class Meta:
        # One student can only enroll once per course
        unique_together     = [('student', 'course')]
        ordering            = ['-enrolled_at']


class Progress(models.Model):
    """Tracks which lessons a student has completed."""
    student      = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='lesson_progresses',
    )
    lesson       = models.ForeignKey(
        Lesson,
        on_delete=models.CASCADE,
        related_name='progresses',
    )
    enrollment   = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        related_name='progresses',
    )
    is_completed  = models.BooleanField(default=False)
    completed_at  = models.DateTimeField(null=True, blank=True)
    last_accessed = models.DateTimeField(auto_now=True)

    def __str__(self):
        status = '✓' if self.is_completed else '○'
        return f"{status} {self.student.username} – {self.lesson.title}"

    class Meta:
        unique_together = [('student', 'lesson')]
        ordering        = ['enrollment', 'lesson__order']
        verbose_name_plural = 'Progresses'
