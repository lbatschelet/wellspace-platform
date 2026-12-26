"""Finding answers by the words in them."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.contrib.postgres.fields import ArrayField
from django.db.models import Exists, F, Func, OuterRef, Q, TextField, Value
from django.db.models.lookups import IContains

from wellspace.answers.models import Answer, SetAside
from wellspace.common.schema import says
from wellspace.questiontypes.contract import Written
from wellspace.surveys.document import SurveyDocument

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from wellspace.answers.models import Submission
    from wellspace.questiontypes.contract import Holds
    from wellspace.surveys.models import Survey

MOST_WORDS = 10


def containing(found: QuerySet[Submission], survey: Survey, text: str) -> QuerySet[Submission]:
    """Submissions in which every word appears: in the answers, the station or the reason for leaving out."""
    # The draft has everything that was ever published: nothing with answers can be deleted from it.
    document = SurveyDocument.model_validate(survey.draft)
    for word in text.split()[:MOST_WORDS]:
        stations = [station.key for station in document.stations if says(station.name, word)]
        reasons = SetAside.objects.filter(submission=OuterRef("pk"), undone_at=None, reason__icontains=word)
        found = found.filter(
            Exists(_answers(document, word)) | Q(visit__station__in=stations) | Exists(reasons)
        )
    return found


def _answers(document: SurveyDocument, word: str) -> QuerySet[Answer]:
    matches = Q(pk=None)
    for question in document.questions:
        for place in question.search(word):
            matches |= Q(question=question.key) & _match(place, word)
    return Answer.objects.filter(matches, submission=OuterRef("pk"))


def _match(place: Written | Holds, word: str) -> Q:
    if not isinstance(place, Written):
        return Q(value__contains=place.part)
    path = Value(list(place.path), output_field=ArrayField(TextField()))
    text = Func(F("value"), path, template="(%(expressions)s)", arg_joiner=" #>> ", output_field=TextField())
    return Q(IContains(text, word))
