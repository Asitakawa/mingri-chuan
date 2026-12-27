from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from rest_framework.permissions import BasePermission


def is_owner(user):
    if not (user.is_authenticated and user.is_active and user.is_staff and user.is_superuser):
        return False
    # Do not grant the personal workspace to a second administrator.
    # Include inactive accounts so disabling the owner cannot transfer access.
    primary = get_user_model().objects.filter(is_superuser=True).order_by("pk").values_list("pk", flat=True).first()
    return primary == user.pk


class OwnerBackend(ModelBackend):
    """Apply the same boundary to Django admin, API login and resumed sessions."""

    def user_can_authenticate(self, user):
        return is_owner(user)


class IsOwner(BasePermission):
    message = "请先以站长身份登录。"

    def has_permission(self, request, view):
        return is_owner(request.user)
