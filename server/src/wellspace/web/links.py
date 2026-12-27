"""Links that let somebody in. The secret stands behind the `#`: browsers never send that part to a server,
so it appears in no log."""

from django.conf import settings


def invitation(secret: str) -> str:
    return f"{settings.PUBLIC_URL}/studio/invitation#{secret}"


def access(secret: str) -> str:
    return f"{settings.PUBLIC_URL}/studio/access#{secret}"
