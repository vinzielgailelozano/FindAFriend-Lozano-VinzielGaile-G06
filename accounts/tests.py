from django.test import TestCase
from django.urls import reverse

from .models import User

PASSWORD = "Pickle!Ball2026"


def make_user(username, role=User.Role.STUDENT, **extra):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password=PASSWORD,
        role=role,
        first_name=extra.pop("first_name", username.title()),
        last_name=extra.pop("last_name", "Tester"),
        **extra,
    )


class RegistrationTests(TestCase):
    def valid_data(self, **overrides):
        data = {
            "first_name": "Juan",
            "last_name": "Dela Cruz",
            "username": "juan",
            "email": "juan@example.com",
            "course": "BS Information Technology",
            "year_level": "2",
            "student_status": "IRREGULAR",
            "contact_number": "09171234567",
            "password1": PASSWORD,
            "password2": PASSWORD,
        }
        data.update(overrides)
        return data

    def test_register_creates_student_with_hashed_password(self):
        response = self.client.post(reverse("accounts:register"), self.valid_data(), follow=True)
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertContains(response, "Account created")
        user = User.objects.get(username="juan")
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertEqual(user.student_status, User.StudentStatus.IRREGULAR)
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(user.check_password(PASSWORD))

    def test_required_fields(self):
        response = self.client.post(reverse("accounts:register"), {})
        form = response.context["form"]
        for field in ("first_name", "last_name", "username", "email", "course", "year_level", "student_status",
                      "password1", "password2"):
            self.assertIn(field, form.errors)

    def test_invalid_email(self):
        response = self.client.post(reverse("accounts:register"), self.valid_data(email="not-an-email"))
        self.assertIn("email", response.context["form"].errors)

    def test_duplicate_username_and_email(self):
        make_user("juan")
        response = self.client.post(
            reverse("accounts:register"),
            self.valid_data(username="JUAN", email="Juan@Example.com"),
        )
        errors = response.context["form"].errors
        self.assertIn("username", errors)
        self.assertIn("email", errors)

    def test_password_mismatch(self):
        response = self.client.post(reverse("accounts:register"), self.valid_data(password2="Different!123"))
        self.assertIn("password2", response.context["form"].errors)

    def test_cannot_register_as_admin(self):
        self.client.post(reverse("accounts:register"), self.valid_data(role="ADMIN"))
        self.assertEqual(User.objects.get(username="juan").role, User.Role.STUDENT)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.student = make_user("maria")
        self.admin = make_user("staff", role=User.Role.ADMIN)

    def test_login_with_username_goes_to_student_dashboard(self):
        response = self.client.post(reverse("accounts:login"), {"username": "maria", "password": PASSWORD}, follow=True)
        self.assertRedirects(response, reverse("dashboard:student"))

    def test_login_with_email_goes_to_admin_dashboard(self):
        response = self.client.post(
            reverse("accounts:login"), {"username": "staff@example.com", "password": PASSWORD}, follow=True
        )
        self.assertRedirects(response, reverse("dashboard:admin"))

    def test_invalid_credentials_show_error(self):
        response = self.client.post(reverse("accounts:login"), {"username": "maria", "password": "wrong"})
        self.assertContains(response, "Invalid username/email or password")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_ends_session(self):
        self.client.login(username="maria", password=PASSWORD)
        self.client.post(reverse("accounts:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)
        response = self.client.get(reverse("dashboard:student"))
        self.assertRedirects(response, f"{reverse('accounts:login')}?next={reverse('dashboard:student')}")

    def test_protected_pages_redirect_to_login(self):
        for name in ("dashboard:home", "dashboard:admin", "dashboard:student", "dashboard:user_list",
                     "accounts:profile", "accounts:profile_edit", "accounts:password_change"):
            url = reverse(name)
            response = self.client.get(url)
            self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}", fetch_redirect_response=False)


class RoleAccessTests(TestCase):
    def setUp(self):
        self.student = make_user("maria")
        self.admin = make_user("staff", role=User.Role.ADMIN)

    def test_student_cannot_open_admin_pages(self):
        self.client.login(username="maria", password=PASSWORD)
        for name in ("dashboard:admin", "dashboard:user_list"):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, reverse("dashboard:home"), fetch_redirect_response=False)

    def test_admin_cannot_open_student_dashboard(self):
        self.client.login(username="staff", password=PASSWORD)
        response = self.client.get(reverse("dashboard:student"))
        self.assertRedirects(response, reverse("dashboard:home"), fetch_redirect_response=False)

    def test_each_role_sees_own_dashboard(self):
        self.client.login(username="staff", password=PASSWORD)
        self.assertContains(self.client.get(reverse("dashboard:admin")), "Newest accounts")
        self.client.logout()
        self.client.login(username="maria", password=PASSWORD)
        self.assertContains(self.client.get(reverse("dashboard:student")), "Find friends")

    def test_superuser_gets_admin_role(self):
        su = User.objects.create_superuser("owner", "owner@example.com", PASSWORD)
        self.assertEqual(su.role, User.Role.ADMIN)


class ProfileTests(TestCase):
    def setUp(self):
        self.maria = make_user("maria")
        self.pedro = make_user("pedro")
        self.client.login(username="maria", password=PASSWORD)

    def test_view_own_profile(self):
        response = self.client.get(reverse("accounts:profile"))
        self.assertContains(response, "maria@example.com")
        self.assertNotContains(response, "pedro@example.com")

    def test_update_profile(self):
        response = self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Maria", "last_name": "Santos", "email": "maria.s@example.com", "contact_number": "09998887777",
             "course": "BSIT", "year_level": "3", "student_status": "TRANSFEREE",
             "interests": "volleyball, kpop", "bio": "Hi!"},
            follow=True,
        )
        self.assertContains(response, "Your profile has been updated.")
        self.maria.refresh_from_db()
        self.assertEqual(self.maria.last_name, "Santos")
        self.assertEqual(self.maria.contact_number, "09998887777")
        self.assertEqual(self.maria.interest_list, ["volleyball", "kpop"])

    def test_cannot_take_another_users_email(self):
        response = self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Maria", "last_name": "T", "email": "pedro@example.com", "contact_number": ""},
        )
        self.assertIn("email", response.context["form"].errors)

    def test_edit_only_changes_logged_in_user(self):
        self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Hacked", "last_name": "X", "email": "maria@example.com", "contact_number": "", "id": self.pedro.pk},
        )
        self.pedro.refresh_from_db()
        self.assertNotEqual(self.pedro.first_name, "Hacked")

    def test_invalid_contact_number(self):
        response = self.client.post(
            reverse("accounts:profile_edit"),
            {"first_name": "Maria", "last_name": "T", "email": "maria@example.com", "contact_number": "12345"},
        )
        self.assertIn("contact_number", response.context["form"].errors)
