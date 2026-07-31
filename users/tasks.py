from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from users.models import User


@shared_task
def deactivate_inactive_users():
    """
    Блокирует активных пользователей,
    которые не заходили более месяца.
    """

    month_ago = timezone.now() - timedelta(days=30)

    users_to_deactivate = User.objects.filter(
        is_active=True,
        last_login__lt=month_ago,
    )

    updated_count = users_to_deactivate.update(
        is_active=False
    )

    return updated_count
