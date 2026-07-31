# LMS Project

Backend-приложение для платформы онлайн-обучения на Django REST Framework.

## Технологии

- Python
- Django
- Django REST Framework
- PostgreSQL
- Redis
- Celery
- Celery Beat
- Docker
- Docker Compose

## Запуск проекта через Docker Compose

### 1. Подготовка переменных окружения

Создайте файл `.env` в корне проекта и укажите:

    DEBUG=True

    POSTGRES_DB=lms_db
    POSTGRES_USER=lms_user
    POSTGRES_PASSWORD=lms_password
    POSTGRES_HOST=127.0.0.1
    POSTGRES_PORT=5432

    REDIS_HOST=127.0.0.1
    REDIS_PORT=6379

    STRIPE_SECRET_KEY=

При запуске через Docker Compose адреса PostgreSQL и Redis автоматически
переопределяются на имена соответствующих сервисов.

### 2. Сборка и запуск контейнеров

Из корневой директории проекта выполните:

    docker compose up --build

Docker Compose запустит:

- PostgreSQL;
- Redis;
- Django;
- Celery Worker;
- Celery Beat.

После запуска приложение доступно по адресу:

    http://localhost:8000/

Миграции Django выполняются автоматически при запуске сервиса `web`.

## Остановка проекта

    docker compose down

Для остановки проекта с удалением volumes:

    docker compose down -v

Внимание: команда с `-v` удаляет данные PostgreSQL и Redis, сохраненные в Docker volumes.

## Запуск в фоновом режиме

    docker compose up --build -d

Просмотр запущенных контейнеров:

    docker compose ps

Просмотр логов:

    docker compose logs -f

## Сервисы

`web` — Django-приложение.

`db` — PostgreSQL. Доступен другим контейнерам через внутреннюю сеть Docker Compose.

`redis` — брокер сообщений для Celery. Доступен другим контейнерам через внутреннюю сеть Docker Compose.

`celery` — обработчик фоновых задач.

`celery-beat` — планировщик периодических задач.

Данные PostgreSQL и Redis сохраняются в Docker volumes.
