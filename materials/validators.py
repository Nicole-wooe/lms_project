from urllib.parse import urlparse

from rest_framework.serializers import ValidationError


def validate_youtube_url(value):
    if not value:
        return value

    parsed_url = urlparse(value)
    domain = parsed_url.netloc.lower()

    allowed_domains = (
        "youtube.com",
        "www.youtube.com",
        "youtu.be",
        "m.youtube.com",
    )

    if domain not in allowed_domains:
        raise ValidationError(
            "Можно добавлять ссылки только на youtube.com."
        )

    return value
