from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from materials.models import Course


@shared_task
def send_course_update_email(course_id):
    course = Course.objects.get(pk=course_id)

    subscriber_emails = list(
        course.subscriptions
        .select_related("user")
        .exclude(user__email="")
        .values_list("user__email", flat=True)
    )

    if not subscriber_emails:
        return 0

    send_mail(
        subject=f"Курс «{course.title}» обновлен",
        message=(
            f"В курсе «{course.title}» появились обновления.\n\n"
            "Зайдите в LMS, чтобы посмотреть новые материалы."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=subscriber_emails,
        fail_silently=False,
    )

    return len(subscriber_emails)
