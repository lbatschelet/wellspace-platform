"""Work that nobody clicks for."""

from wellspace.answers import services as answers
from wellspace.common import limits
from wellspace.common.database import erasing
from wellspace.places import services as places
from wellspace.projects import services as projects
from wellspace.surveys import services as surveys


def erase_expired_projects() -> int:
    """Erases what was deleted more than 30 days ago, from the answers down to the project itself."""
    expired = projects.expired()
    for project in expired:
        with erasing():
            answers.erase(project)
            surveys.erase(project)
            places.erase(project)
            projects.erase(project)
    return len(expired)


def daily() -> None:
    limits.forget_old()
    erase_expired_projects()
