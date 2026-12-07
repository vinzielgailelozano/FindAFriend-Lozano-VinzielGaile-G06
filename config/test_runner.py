from django.test.runner import DiscoverRunner


class KeepDBRunner(DiscoverRunner):
    """Test runner that keeps the test database between runs.

    Supabase's connection pooler keeps a session open on the test database for a
    moment after the tests finish, so Django can't drop it ("database test_postgres
    is being accessed by other users"). Keeping it avoids that error. Every test
    still runs inside its own transaction, so no data is left behind between tests.
    """

    def __init__(self, *args, **kwargs):
        kwargs["keepdb"] = True
        super().__init__(*args, **kwargs)