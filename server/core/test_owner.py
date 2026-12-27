from io import StringIO
from secrets import token_urlsafe
from unittest.mock import patch

from django.contrib.auth import authenticate, get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .permissions import is_owner


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class OwnerCommandTests(TestCase):
    def create(self, username, password):
        with patch("core.management.commands.create_owner.getpass", return_value=password):
            call_command("create_owner", username=username, stdout=StringIO())

    def test_bootstrap_does_not_replace_an_existing_owner(self):
        password = token_urlsafe(28)
        self.create("river", password)
        self.assertIsNotNone(authenticate(username="river", password=password))
        for name in ["river", "second"]:
            with self.assertRaises(CommandError):
                self.create(name, token_urlsafe(30))
        self.assertTrue(get_user_model().objects.get().check_password(password))

    def test_no_weak_password_or_promotion(self):
        with self.assertRaises(CommandError):
            self.create("river", "123")
        account = get_user_model().objects.create_user("another")
        with self.assertRaises(CommandError):
            self.create(account.username, token_urlsafe(30))
        self.assertFalse(get_user_model().objects.filter(is_superuser=True).exists())

    def test_another_administrator_cannot_see_the_owner_workspace(self):
        user = get_user_model()
        primary = user.objects.create_superuser("first")
        password = token_urlsafe(28)
        other = user.objects.create_superuser("other", password=password)
        self.assertTrue(is_owner(primary))
        self.assertFalse(is_owner(other))
        self.assertIsNone(authenticate(username=other.username, password=password))
        client = APIClient()
        client.force_authenticate(user=other)
        self.assertEqual(client.get("/api/owner/content/").status_code, 403)
        primary.is_active = False
        primary.save()
        self.assertFalse(is_owner(primary))
        self.assertFalse(is_owner(other))
