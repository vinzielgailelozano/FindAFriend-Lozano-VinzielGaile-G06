"""Create the test accounts and sample data used to demonstrate FindAFriend.

Usage:  python manage.py seed_demo
Safe to run more than once: existing demo accounts are updated, not duplicated.
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from accounts.models import User
from friends.models import FriendRequest

ADMIN_PASSWORD = "AdminDemo@2026"
STUDENT_PASSWORD = "StudentDemo@2026"

STUDENTS = [
    # username, first, last, course, year, status, interests, bio, contact
    ("teststudent1", "Gaile", "Santos", "BS Information Technology", 3, "IRREGULAR", "coding, music, milk tea",
     "Taking subjects from two year levels this sem. Looking for study buddies!", "09171234567"),
    ("teststudent2", "Venice", "Reyes", "BS Computer Science", 4, "REGULAR", "UI design, badminton, coffee",
     "Front-end person. Happy to help with CSS.", "09981112233"),
    ("mika.demo", "Mika", "Dela Cruz", "BS Information Technology", 2, "TRANSFEREE", "anime, drawing, coding",
     "New here from Cebu City. Anyone for lunch at the canteen?", "09221234000"),
    ("carlo.demo", "Carlo", "Mendoza", "BS Information Technology", 3, "REGULAR", "badminton, music, gaming",
     "Plays guitar during vacant time.", ""),
    ("yuki.demo", "Yuki", "Tanaka", "BS Computer Science", 2, "EXCHANGE", "photography, hiking, coffee",
     "Exchange student for one semester. Teach me Bisaya!", ""),
    ("leah.demo", "Leah", "Flores", "BS Information Systems", 1, "REGULAR", "volleyball, kpop, baking",
     "Freshie! Looking for org recommendations.", "09185551234"),
    ("paolo.demo", "Paolo", "Garcia", "BS Information Systems", 4, "IRREGULAR", "chess, coding, movies",
     "Back-subject warrior. Let's survive this together.", ""),
    ("nina.demo", "Nina", "Villanueva", "BS Computer Science", 3, "SHIFTEE", "music, drawing, badminton",
     "Shifted from Engineering. Love jamming.", ""),
]

# from, to, status, message
REQUESTS = [
    ("teststudent2", "teststudent1", "ACCEPTED", "Same CSIT class pala tayo!"),
    ("carlo.demo", "teststudent1", "PENDING", "Hi! Badminton this Saturday?"),
    ("teststudent1", "mika.demo", "PENDING", "Welcome to CIT-U! Want to be study buddies?"),
    ("yuki.demo", "nina.demo", "PENDING", "Can you show me around the campus?"),
    ("paolo.demo", "leah.demo", "DECLINED", ""),
    ("mika.demo", "carlo.demo", "ACCEPTED", ""),
]


class Command(BaseCommand):
    help = "Create demo test accounts (1 admin, students) and sample friend requests."

    @transaction.atomic
    def handle(self, *args, **options):
        admin, _ = User.objects.get_or_create(
            username="testadmin",
            defaults={"email": "testadmin@findafriend.test"},
        )
        admin.email = "testadmin@findafriend.test"
        admin.first_name, admin.last_name = "Test", "Admin"
        admin.role = User.Role.ADMIN
        admin.is_staff = True
        admin.set_password(ADMIN_PASSWORD)
        admin.save()

        users = {}
        for username, first, last, course, year, status, interests, bio, contact in STUDENTS:
            user, _ = User.objects.get_or_create(username=username, defaults={"email": f"{username}@findafriend.test"})
            user.email = f"{username}@findafriend.test"
            user.first_name, user.last_name = first, last
            user.role = User.Role.STUDENT
            user.course, user.year_level, user.student_status = course, year, status
            user.interests, user.bio, user.contact_number = interests, bio, contact
            user.set_password(STUDENT_PASSWORD)
            user.save()
            users[username] = user

        for sender, receiver, status, message in REQUESTS:
            FriendRequest.objects.update_or_create(
                from_user=users[sender], to_user=users[receiver],
                defaults={"status": status, "message": message},
            )

        self.stdout.write(self.style.SUCCESS(
            f"Demo data ready: 1 admin (testadmin / {ADMIN_PASSWORD}), "
            f"{len(STUDENTS)} students (e.g. teststudent1 / {STUDENT_PASSWORD}), "
            f"{len(REQUESTS)} friend requests."
        ))
