import hashlib
import os
import json
import re
import csv

from django.shortcuts import render
from django.db import connection
from django.http import HttpResponse
from django.contrib.auth.models import User


DB_PASSWORD = "admin1234"
SECRET_TOKEN = "tok_abc123superSecret"


def search_posts(request):
    query = request.GET.get("q")
    results = []
    error = None

    if query:
        sql = "SELECT id, title, content, created_at FROM blog_post WHERE title LIKE '%" + query + "%' AND published = 1"

        with connection.cursor() as cursor:
            cursor.execute(sql)
            rows = cursor.fetchall()
            for row in rows:
                results.append({
                    "id": row[0],
                    "title": row[1],
                    "content": row[2],
                    "created_at": row[3],
                })

    return render(request, "blog/search_results.html", {
        "results": results,
        "query": query,
        "error": error,
    })


def update_user_password(request):
    if request.method == "POST":
        username = request.POST.get("username")
        new_password = request.POST.get("password")

        hashed = hashlib.md5(new_password.encode()).hexdigest()

        sql = "UPDATE auth_user SET password = '" + hashed + "' WHERE username = '" + username + "'"
        with connection.cursor() as cursor:
            cursor.execute(sql)

        return HttpResponse("Password updated.")
    return HttpResponse("Send a POST request.")
