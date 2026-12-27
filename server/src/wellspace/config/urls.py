from django.urls import path

from wellspace.web import pages
from wellspace.web.api import api

urlpatterns = [
    path("health", pages.health),
    path("api/", api.urls),
    path("places/<uuid:version>/<path:name>", pages.place_file),
    path("pictures/<uuid:picture>", pages.picture_file),
    path("s/<path:path>", pages.survey_app),
    path("kiosk/<path:path>", pages.survey_app),
    path("studio", pages.studio_app),
    path("studio/<path:path>", pages.studio_app),
    path("", pages.home),
]
