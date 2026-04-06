Berlian Kusumayuda
A11.2023.15247

# Simple LMS — Data Models & Query Optimization

## Cara Menjalankan

```bash
docker compose up -d
docker compose exec web python manage.py makemigrations users
docker compose exec web python manage.py makemigrations courses
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
```

Akses admin: http://localhost:8000/admin

## Menjalankan Query Demo

```bash
docker compose exec web python query_demo.py
```

## Struktur Models

```
User (AbstractUser)          → role: admin | instructor | student
Category (self-referencing)  → parent → Category
Course                       → instructor (User) + category (Category)
Lesson                       → course (Course) + order
Enrollment [unique]          → student + course
Progress   [unique]          → student + lesson + enrollment
```

## Perbandingan Query Count

| Teknik                     | Queries untuk 10 kursus |
|----------------------------|------------------------|
| Tanpa optimasi (N+1)       | 21+ queries            |
| select_related             | 1 query (SQL JOIN)     |
| prefetch_related           | 2 queries              |
| for_listing() custom mgr   | 3 queries + annotate   |

## Kapan Gunakan Apa

- `select_related` → ForeignKey / OneToOne (JOIN)
- `prefetch_related` → ManyToMany / reverse FK (2 queries)
- Custom Manager → reusable, sudah include semua optimasi

## Environment Variables

| Variable    | Keterangan                        |
|-------------|-----------------------------------|
| SECRET_KEY  | Kunci rahasia Django              |
| DEBUG       | Mode debug (True/False)           |
| DB_NAME     | Nama database PostgreSQL          |
| DB_USER     | Username database                 |
| DB_PASSWORD | Password database                 |
| DB_HOST     | Host database (service Docker)    |
| DB_PORT     | Port PostgreSQL (default: 5432)   |
