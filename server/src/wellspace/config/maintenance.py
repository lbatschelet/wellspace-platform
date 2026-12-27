"""Work that nobody clicks for."""

from django.core.management import call_command

from wellspace.answers import contract as answers
from wellspace.common import limits
from wellspace.common.database import erasing
from wellspace.files import contract as files
from wellspace.places import contract as places
from wellspace.projects import contract as projects
from wellspace.surveys import contract as surveys
from wellspace.wording import contract as wording


def erase_expired_projects() -> int:
    """Erases what was deleted more than 30 days ago, from the answers down to the project itself."""
    expired = projects.expired()
    for project in expired:
        with erasing():
            answers.erase(project)
            surveys.erase(project)
            places.erase(project)
            wording.erase(project)
            files.erase(project)
            projects.erase(project)
    return len(expired)


def daily() -> None:
    limits.forget_old()
    call_command("clearsessions")
    files.sweep()
    erase_expired_projects()
