import { type StudioSurvey, type Submission, type SurveyDocument, textIn } from '@wellspace/api'
import { describe } from '@wellspace/questions'

import { t } from '../words'
import { FileOfAnswer } from './FileOfAnswer'
import { SpotMap } from './SpotMap'

const STATES = { answered: t('Answered'), skipped: t('Not answered'), untouched: t('Not touched') }

type Given = Submission['answers'][number]

/** One answer in words. Nothing if the question was not answered or is gone from the survey. */
export function inWords(survey: SurveyDocument, { question: key, state, value }: Given): string | null {
  const question = survey.questions.find((entry) => entry.key === key)
  if (!question || state !== 'answered') return null
  const names = { photo: t('Photo'), spotsName: t('Spot {n}'), voice: t('Voice memo') }
  return describe(question, value, sayIn(survey), names)
}

export const sayIn =
  ({ default_language }: SurveyDocument) =>
  (text: Record<string, string>) =>
    textIn(text, default_language, default_language)

/** Everything about one submission, also what does not fit in its row. */
export function AnswerDetails({ item, survey }: { item: Submission; survey: StudioSurvey }) {
  const { document } = survey
  const say = sayIn(document)
  return (
    <div className="answer-details">
      <div>
        <SpotMap item={item} survey={survey} />
        <p className="hint">
          {t('Survey version {n}, answered in {language}', {
            n: item.survey_version,
            language: item.language.toUpperCase(),
          })}
        </p>
        {item.set_aside && <p>{t('Set aside: {reason}', { reason: item.set_aside })}</p>}
      </div>
      <dl className="answers">
        {item.answers.map((answer) => {
          const question = document.questions.find((entry) => entry.key === answer.question)
          return (
            <div key={answer.question}>
              <dt>{question ? say(question.label) : answer.question}</dt>
              <dd>{inWords(document, answer) ?? <i>{STATES[answer.state]}</i>}</dd>
              {item.files
                .filter((file) => file.question === answer.question)
                .map((file) => (
                  <dd key={file.id}>
                    <FileOfAnswer file={file} />
                  </dd>
                ))}
            </div>
          )
        })}
      </dl>
    </div>
  )
}
