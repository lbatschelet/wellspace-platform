"""Headers that tell a browser what our pages may do."""

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' 'wasm-unsafe-eval'",
        "style-src 'self' 'unsafe-inline'",
        # The studio's background map and its search come straight from swisstopo.
        "img-src 'self' data: blob: https://wmts.geo.admin.ch",
        "connect-src 'self' blob: https://api3.geo.admin.ch",
        # People listen to what they have just recorded.
        "media-src 'self' blob:",
        "worker-src 'self' blob:",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'self'",
    ]
)


def _devices(path: str) -> str:
    """Voice memos need the microphone. Photos do not need the camera: they come from the phone's own app."""
    # Nobody records on a shared tablet, so not on its pages either.
    microphone = "(self)" if path.startswith("/s/") else "()"
    return f"camera=(), microphone={microphone}, geolocation=(self)"


class SecurityHeaders:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        response.setdefault("Content-Security-Policy", POLICY)
        response.setdefault("Permissions-Policy", _devices(request.path))
        if request.path.startswith("/api/studio/"):
            # On a shared computer, nothing of a study stays behind in the browser.
            response.setdefault("Cache-Control", "no-store")
        return response
