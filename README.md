# Mini Blog with Django and Django REST Framework

This is a simple mini blog built with Django and Django REST Framework (DRF).
It starts as a traditional server-rendered web app and then exposes the same
blog posts through a REST API.

## Features

- Django-based mini blog
- Create, read, update, and delete (CRUD) blog posts
- Server-rendered HTML pages
- REST API endpoints using Django REST Framework
- SQLite database (default)

## Setup

```bash
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

pip install -r requirements.txt

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- Visit `http://127.0.0.1:8000/admin/` to log in and create posts.
- Visit `http://127.0.0.1:8000/` to see the blog.
- Visit `http://127.0.0.1:8000/api/posts/` to use the API.
