"""The list of question types. The only place that has to know a new one."""

from typing import Annotated

from pydantic import Field

from wellspace.questiontypes.block import BlockQuestion
from wellspace.questiontypes.choice import ChoiceQuestion
from wellspace.questiontypes.influence import InfluenceQuestion
from wellspace.questiontypes.photo import PhotoQuestion
from wellspace.questiontypes.pictures import PicturesQuestion
from wellspace.questiontypes.ranking import RankingQuestion
from wellspace.questiontypes.slider import SliderQuestion
from wellspace.questiontypes.spots import SpotsQuestion
from wellspace.questiontypes.steps import StepsQuestion
from wellspace.questiontypes.text import TextQuestion
from wellspace.questiontypes.voice import VoiceQuestion

Question = Annotated[
    SliderQuestion
    | StepsQuestion
    | BlockQuestion
    | ChoiceQuestion
    | PicturesQuestion
    | InfluenceQuestion
    | RankingQuestion
    | SpotsQuestion
    | TextQuestion
    | PhotoQuestion
    | VoiceQuestion,
    Field(discriminator="type"),
]
