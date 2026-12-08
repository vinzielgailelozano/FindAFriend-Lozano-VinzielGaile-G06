from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.template.loader import render_to_string
from django.test import Client, TestCase
from django.urls import reverse

from accounts.models import User

from . import services
from .models import FriendRequest

PASSWORD = "Pickle!Ball2026"


def make_user(username, role=User.Role.STUDENT, **extra):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        role=role,
        first_name=username.title(),
        last_name="Tester",
        course=extra.pop("course", "BSIT"),
        **extra,
    )


class FriendTestCase(TestCase):
    def setUp(self):
        self.ana = make_user("ana", interests="badminton, coding")
        self.ben = make_user("ben", course="BSCS")
        self.cara = make_user("cara")
        self.admin = make_user("boss", role=User.Role.ADMIN)

    def login(self, user):
        self.client.login(username=user.username, password=PASSWORD)

    def send(self, to, message=""):
        return self.client.post(reverse("friends:send_request", args=[to.pk]), {"message": message}, follow=True)


class SearchTests(FriendTestCase):
    def test_search_by_interest_and_course(self):
        self.login(self.ben)
        response = self.client.get(reverse("friends:student_list"), {"q": "badminton"})
        self.assertContains(response, "Ana Tester")
        self.assertNotContains(response, "Cara Tester")
        response = self.client.get(reverse("friends:student_list"), {"course": "BSIT"})
        self.assertContains(response, "Ana Tester")
        self.assertContains(response, "Cara Tester")

    def test_search_hides_self_and_admins(self):
        self.login(self.ana)
        response = self.client.get(reverse("friends:student_list"))
        # Results link to each student's page; ana (herself) and the admin must not be listed.
        self.assertNotContains(response, reverse("friends:student_detail", args=[self.ana.pk]))
        self.assertNotContains(response, reverse("friends:student_detail", args=[self.admin.pk]))
        self.assertContains(response, reverse("friends:student_detail", args=[self.ben.pk]))

    def test_contact_hidden_until_friends(self):
        self.ben.contact_number = "09171234567"
        self.ben.save()
        self.login(self.ana)
        url = reverse("friends:student_detail", args=[self.ben.pk])
        self.assertNotContains(self.client.get(url), "09171234567")
        FriendRequest.objects.create(from_user=self.ana, to_user=self.ben, status=FriendRequest.Status.ACCEPTED)
        self.assertContains(self.client.get(url), "09171234567")


class RequestFlowTests(FriendTestCase):
    def test_full_flow_send_accept_unfriend(self):
        self.login(self.ana)
        response = self.send(self.ben, "Hi Ben!")
        self.assertContains(response, "Friend request sent")
        fr = FriendRequest.objects.get(from_user=self.ana, to_user=self.ben)
        self.assertEqual(fr.status, FriendRequest.Status.PENDING)

        self.client.logout()
        self.login(self.ben)
        response = self.client.post(reverse("friends:respond_request", args=[fr.pk, "accept"]), follow=True)
        self.assertContains(response, "are now friends")
        fr.refresh_from_db()
        self.assertEqual(fr.status, FriendRequest.Status.ACCEPTED)
        self.assertContains(self.client.get(reverse("friends:friend_list")), "Ana Tester")

        self.client.post(reverse("friends:unfriend", args=[self.ana.pk]))
        self.assertFalse(FriendRequest.objects.filter(pk=fr.pk).exists())

    def test_decline_then_resend(self):
        self.login(self.ana)
        self.send(self.ben)
        fr = FriendRequest.objects.get()
        self.client.logout()
        self.login(self.ben)
        self.client.post(reverse("friends:respond_request", args=[fr.pk, "decline"]))
        fr.refresh_from_db()
        self.assertEqual(fr.status, FriendRequest.Status.DECLINED)
        self.client.logout()
        self.login(self.ana)
        self.send(self.ben, "Second try")
        fr.refresh_from_db()
        self.assertEqual(fr.status, FriendRequest.Status.PENDING)
        self.assertEqual(FriendRequest.objects.count(), 1)

    def test_edit_and_cancel_own_request(self):
        self.login(self.ana)
        self.send(self.ben, "old")
        fr = FriendRequest.objects.get()
        self.client.post(reverse("friends:request_edit", args=[fr.pk]), {"message": "new message"})
        fr.refresh_from_db()
        self.assertEqual(fr.message, "new message")
        self.client.post(reverse("friends:request_cancel", args=[fr.pk]))
        self.assertFalse(FriendRequest.objects.exists())


class BusinessRuleTests(FriendTestCase):
    def test_no_duplicate_or_reverse_request(self):
        self.login(self.ana)
        self.send(self.ben)
        response = self.send(self.ben)
        self.assertContains(response, "already sent")
        self.client.logout()
        self.login(self.ben)
        response = self.send(self.ana)
        self.assertContains(response, "already sent you a request")
        self.assertEqual(FriendRequest.objects.count(), 1)

    def test_cannot_add_self_or_admin(self):
        self.login(self.ana)
        response = self.client.post(reverse("friends:send_request", args=[self.ana.pk]), {"message": ""})
        self.assertFalse(FriendRequest.objects.exists())
        response = self.client.post(reverse("friends:send_request", args=[self.admin.pk]), {"message": ""})
        self.assertEqual(response.status_code, 404)

    def test_message_validation(self):
        self.login(self.ana)
        response = self.send(self.ben, "add me at https://spam.example")
        self.assertContains(response, "links aren", status_code=400)
        response = self.send(self.ben, "x" * 201)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(FriendRequest.objects.exists())


class OwnershipAndRoleTests(FriendTestCase):
    def setUp(self):
        super().setUp()
        self.fr = FriendRequest.objects.create(from_user=self.ana, to_user=self.ben, message="hi")

    def test_others_cannot_touch_request(self):
        self.login(self.cara)
        for name in ("friends:request_edit", "friends:request_cancel"):
            self.assertEqual(self.client.post(reverse(name, args=[self.fr.pk]), {"message": "x"}).status_code, 404)
        url = reverse("friends:respond_request", args=[self.fr.pk, "accept"])
        self.assertEqual(self.client.post(url).status_code, 404)
        self.fr.refresh_from_db()
        self.assertEqual(self.fr.status, FriendRequest.Status.PENDING)

    def test_sender_cannot_accept_own_request(self):
        self.login(self.ana)
        url = reverse("friends:respond_request", args=[self.fr.pk, "accept"])
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_admin_sees_connections_but_cannot_use_student_pages(self):
        self.login(self.admin)
        self.assertContains(self.client.get(reverse("friends:admin_connections")), "@ana")
        response = self.client.get(reverse("friends:student_list"))
        self.assertRedirects(response, reverse("dashboard:home"), fetch_redirect_response=False)
        self.client.post(reverse("friends:admin_connection_delete", args=[self.fr.pk]))
        self.assertFalse(FriendRequest.objects.exists())

    def test_student_cannot_open_admin_connections(self):
        self.login(self.ana)
        response = self.client.get(reverse("friends:admin_connections"))
        self.assertRedirects(response, reverse("dashboard:home"), fetch_redirect_response=False)

    def test_logged_out_redirected_to_login(self):
        url = reverse("friends:student_list")
        response = self.client.get(url)
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)

    def test_dashboards_show_friend_data(self):
        self.login(self.ben)
        response = self.client.get(reverse("dashboard:student"))
        self.assertContains(response, "Requests waiting for you")
        self.client.logout()
        self.login(self.admin)
        self.assertContains(self.client.get(reverse("dashboard:admin")), "Pending friend requests")


class HardeningTests(FriendTestCase):
    """PD3: invalid IDs, HTTP methods, CSRF, constraints and business rules."""

    def test_invalid_ids_show_custom_404(self):
        self.login(self.ana)
        for url in (
            reverse("friends:student_detail", args=[99999]),
            reverse("friends:request_edit", args=[99999]),
            "/this-page-does-not-exist/",
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 404, url)
            self.assertTemplateUsed(response, "404.html")
            self.assertNotContains(response, "Traceback", status_code=404)
        # Unknown action or request ID on a POST-only URL is also a 404, not a crash.
        for url in ("/friends/requests/1/hack/", reverse("friends:respond_request", args=[99999, "accept"])):
            self.assertEqual(self.client.post(url).status_code, 404, url)

    def test_accept_and_send_are_post_only(self):
        fr = FriendRequest.objects.create(from_user=self.ben, to_user=self.ana)
        self.login(self.ana)
        response = self.client.get(reverse("friends:respond_request", args=[fr.pk, "accept"]))
        self.assertEqual(response.status_code, 405)
        response = self.client.get(reverse("friends:send_request", args=[self.cara.pk]))
        self.assertEqual(response.status_code, 405)
        fr.refresh_from_db()
        self.assertEqual(fr.status, FriendRequest.Status.PENDING)

    def test_get_on_delete_pages_only_asks_for_confirmation(self):
        fr = FriendRequest.objects.create(from_user=self.ana, to_user=self.ben)
        self.login(self.ana)
        response = self.client.get(reverse("friends:request_cancel", args=[fr.pk]))
        self.assertContains(response, "Cancel friend request?")
        self.assertTrue(FriendRequest.objects.filter(pk=fr.pk).exists())

    def test_csrf_token_required(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.login(username="ana", password=PASSWORD)
        response = csrf_client.post(reverse("friends:send_request", args=[self.ben.pk]), {"message": "hi"})
        self.assertEqual(response.status_code, 403)
        self.assertFalse(FriendRequest.objects.exists())

    def test_database_blocks_self_request_and_bad_status(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            FriendRequest.objects.create(from_user=self.ana, to_user=self.ana)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FriendRequest.objects.create(from_user=self.ana, to_user=self.ben, status="HACKED")

    def test_database_blocks_duplicate_pair(self):
        FriendRequest.objects.create(from_user=self.ana, to_user=self.ben)
        with self.assertRaises(IntegrityError), transaction.atomic():
            FriendRequest.objects.create(from_user=self.ana, to_user=self.ben)

    def test_service_rejects_links_even_without_form(self):
        with self.assertRaises(ValidationError):
            services.send_friend_request(self.ana, self.ben, "visit www.spam.example")
        self.assertFalse(FriendRequest.objects.exists())

    def test_pending_request_limit(self):
        for i in range(services.MAX_PENDING_SENT):
            FriendRequest.objects.create(from_user=self.ana, to_user=make_user(f"extra{i}"))
        self.login(self.ana)
        response = self.send(self.ben)
        self.assertContains(response, "requests waiting for a reply")
        self.assertFalse(FriendRequest.objects.filter(to_user=self.ben).exists())

    def test_cannot_answer_twice(self):
        fr = FriendRequest.objects.create(from_user=self.ben, to_user=self.ana)
        self.login(self.ana)
        url = reverse("friends:respond_request", args=[fr.pk, "accept"])
        self.client.post(url)
        response = self.client.post(reverse("friends:respond_request", args=[fr.pk, "decline"]), follow=True)
        self.assertContains(response, "already answered")
        fr.refresh_from_db()
        self.assertEqual(fr.status, FriendRequest.Status.ACCEPTED)

    def test_unfriend_stranger_shows_error(self):
        self.login(self.ana)
        response = self.client.post(reverse("friends:unfriend", args=[self.cara.pk]), follow=True)
        self.assertContains(response, "aren&#x27;t friends")

    def test_post_redirects_to_prevent_resubmission(self):
        self.login(self.ana)
        response = self.client.post(reverse("friends:send_request", args=[self.ben.pk]), {"message": "hi"})
        self.assertEqual(response.status_code, 302)

    def test_error_pages_render_without_context(self):
        html = render_to_string("500.html")
        self.assertIn("Something went wrong", html)
        self.assertIn("404", render_to_string("404.html"))


class SeedDemoTests(TestCase):
    def test_seed_demo_creates_accounts_and_is_repeatable(self):
        from django.core.management import call_command
        call_command("seed_demo")
        call_command("seed_demo")  # running twice must not duplicate anything
        self.assertEqual(User.objects.filter(username="testadmin", role=User.Role.ADMIN).count(), 1)
        self.assertTrue(User.objects.get(username="teststudent1").check_password("StudentDemo@2026"))
        self.assertEqual(FriendRequest.objects.count(), 6)
        self.assertTrue(self.client.login(username="testadmin", password="AdminDemo@2026"))
