/** Short names for what the server describes. */
import type { components } from './schema'

type Schemas = components['schemas']

export type Question = Schemas['SurveyDocument']['questions'][number]
export type QuestionOf<Type extends Question['type']> = Extract<Question, { type: Type }>
export type Option = Schemas['Option']
export type Survey = Schemas['SurveyForParticipants']
export type Visit = Schemas['VisitOut']
export type NewSubmission = Schemas['NewSubmission']
export type GivenAnswer = Schemas['GivenAnswer']
export type OthersAnswer = Schemas['OthersAnswer']
export type Problem = Schemas['ProblemOut']
export type SurveyDocument = Schemas['SurveyDocument']
export type Questionnaire = Schemas['Questionnaire']
export type Slot = Questionnaire['slots'][number]
export type Station = Schemas['Station']
export type Project = Schemas['ProjectOut']
export type StudioPlace = Schemas['PlaceOut']
export type StudioSurvey = Schemas['SurveyOut']
export type SurveySummary = Schemas['SurveySummaryOut']
export type Overview = Schemas['OverviewOut']
export type DayNumbers = Schemas['DayNumbersOut']
export type StationNumbers = Schemas['StationNumbersOut']
export type StoredFile = Schemas['FileOut']
export type Submission = Schemas['SubmissionOut']
export type AppText = Schemas['AppTextOut']
export type StudioChange = Schemas['ChangeOut']
