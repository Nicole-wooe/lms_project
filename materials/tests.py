from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APITestCase

from materials.models import Course, Lesson, Subscription


User = get_user_model()


class LessonAPITestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="user@test.com",
            password="testpassword123",
        )

        self.other_user = User.objects.create_user(
            email="other@test.com",
            password="testpassword123",
        )

        self.moderator = User.objects.create_user(
            email="moderator@test.com",
            password="testpassword123",
        )

        moderators_group, _ = Group.objects.get_or_create(
            name="Moderators"
        )
        self.moderator.groups.add(moderators_group)

        self.course = Course.objects.create(
            title="Тестовый курс",
            description="Описание тестового курса",
            owner=self.user,
        )

        self.lesson = Lesson.objects.create(
            course=self.course,
            title="Тестовый урок",
            description="Описание тестового урока",
            video_url="https://www.youtube.com/watch?v=test",
            owner=self.user,
        )

    def test_create_lesson(self):
        self.client.force_authenticate(user=self.user)

        data = {
            "course": self.course.pk,
            "title": "Новый урок",
            "description": "Описание нового урока",
            "video_url": "https://www.youtube.com/watch?v=new",
        }

        response = self.client.post(
            reverse("lesson-list"),
            data=data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            Lesson.objects.filter(
                title="Новый урок"
            ).exists()
        )

    def test_get_lesson(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.get(
            reverse(
                "lesson-detail",
                kwargs={"pk": self.lesson.pk},
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["title"],
            self.lesson.title,
        )

    def test_update_lesson(self):
        self.client.force_authenticate(user=self.user)

        data = {
            "title": "Обновленный урок",
        }

        response = self.client.patch(
            reverse(
                "lesson-update",
                kwargs={"pk": self.lesson.pk},
            ),
            data=data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.lesson.refresh_from_db()

        self.assertEqual(
            self.lesson.title,
            "Обновленный урок",
        )

    def test_delete_lesson(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.delete(
            reverse(
                "lesson-delete",
                kwargs={"pk": self.lesson.pk},
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_204_NO_CONTENT,
        )

        self.assertFalse(
            Lesson.objects.filter(
                pk=self.lesson.pk
            ).exists()
        )

    def test_create_lesson_with_invalid_url(self):
        self.client.force_authenticate(user=self.user)

        data = {
            "course": self.course.pk,
            "title": "Урок с неправильной ссылкой",
            "description": "Описание",
            "video_url": "https://example.com/video",
        }

        response = self.client.post(
            reverse("lesson-list"),
            data=data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_unauthorized_user_cannot_get_lessons(self):
        response = self.client.get(
            reverse("lesson-list")
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_other_user_cannot_get_lesson(self):
        self.client.force_authenticate(
            user=self.other_user
        )

        response = self.client.get(
            reverse(
                "lesson-detail",
                kwargs={"pk": self.lesson.pk},
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_moderator_can_get_lesson(self):
        self.client.force_authenticate(
            user=self.moderator
        )

        response = self.client.get(
            reverse(
                "lesson-detail",
                kwargs={"pk": self.lesson.pk},
            )
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_moderator_cannot_create_lesson(self):
        self.client.force_authenticate(
            user=self.moderator
        )

        data = {
            "course": self.course.pk,
            "title": "Урок модератора",
            "description": "Описание",
            "video_url": "https://www.youtube.com/watch?v=test2",
        }

        response = self.client.post(
            reverse("lesson-list"),
            data=data,
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )


class SubscriptionAPITestCase(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            email="subscriber@test.com",
            password="testpassword123",
        )

        self.course = Course.objects.create(
            title="Курс для подписки",
            description="Описание курса",
            owner=self.user,
        )

    def test_create_subscription(self):
        self.client.force_authenticate(
            user=self.user
        )

        response = self.client.post(
            reverse("subscription"),
            data={
                "course": self.course.pk,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        self.assertTrue(
            Subscription.objects.filter(
                user=self.user,
                course=self.course,
            ).exists()
        )

    def test_delete_subscription(self):
        Subscription.objects.create(
            user=self.user,
            course=self.course,
        )

        self.client.force_authenticate(
            user=self.user
        )

        response = self.client.post(
            reverse("subscription"),
            data={
                "course": self.course.pk,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertFalse(
            Subscription.objects.filter(
                user=self.user,
                course=self.course,
            ).exists()
        )

    def test_subscription_without_course(self):
        self.client.force_authenticate(
            user=self.user
        )

        response = self.client.post(
            reverse("subscription"),
            data={},
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_subscription_with_nonexistent_course(self):
        self.client.force_authenticate(
            user=self.user
        )

        response = self.client.post(
            reverse("subscription"),
            data={
                "course": 999999,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_unauthorized_user_cannot_subscribe(self):
        response = self.client.post(
            reverse("subscription"),
            data={
                "course": self.course.pk,
            },
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
