from django.db import connection
from django.http import JsonResponse


def health(request):
    """Lightweight check used by uptime monitors to keep the site (and database) awake."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})
