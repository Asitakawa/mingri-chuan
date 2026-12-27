"""Interactive, create-only bootstrap for the local owner's account."""
from getpass import getpass

from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction


class Command(BaseCommand):
    help = "首次创建唯一的站长账号。已有账号时不修改密码或权限。"

    def add_arguments(self, parser):
        parser.add_argument("--username", help="可选的站长账号，密码始终由终端交互输入")

    def handle(self, *args, **options):
        User = get_user_model()
        if User.objects.filter(is_superuser=True).exists():
            raise CommandError("已有站长账号。如需修改密码，请使用 changepassword。")
        username = (options.get("username") or input("站长账号 > ")).strip()
        user = User(username=User.normalize_username(username), is_active=True, is_staff=True, is_superuser=True)
        try:
            user.full_clean(exclude=["password"])
            password = getpass("输入密码 > ")
            if password != getpass("再次输入密码 > "):
                raise CommandError("两次输入的密码不一致。")
            password_validation.validate_password(password, user)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from None
        with transaction.atomic():
            if User.objects.filter(is_superuser=True).exists():
                raise CommandError("已存在站长账号。")
            try:
                User.objects.create_superuser(username=user.username, password=password)
            except IntegrityError:
                raise CommandError("无法创建站长账号，请检查账号名是否已经存在。") from None
        self.stdout.write(self.style.SUCCESS("站长账号已创建。"))
