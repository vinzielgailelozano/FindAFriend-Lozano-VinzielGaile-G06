from django.conf import settings


def static_version(request):
    """Adds STATIC_VERSION to every template.

    It is appended to the stylesheet URL (style.css?v=...) so browsers download
    the new CSS after an update instead of showing an old cached copy (PD2 ISS-03).
    """
    return {"STATIC_VERSION": settings.STATIC_VERSION}
