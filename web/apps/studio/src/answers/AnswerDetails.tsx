import { type Submission, type SurveyDocument, textIn } from '@wellspace/api'
import { describe } from '@wellspace/questions'

import { t } from '../words'
import { FileOfAnswer } from './FileOfAnswer'

const STATES = { answered: t('Answered'), skipped: t('Not answered'), untouched: t('Not touched') }

/** Everything about one submission. */
export function AnswerDetails({ item, survey }: { item: Submission; survey: SurveyDocument }) {
  const say = (text: Record<string, string>) => textIn(text, survey.default_language, survey.default_language)
  return (
    <dl className="answers">
      {item.answers.map((answer) => {
        const question = survey.questions.find((entry) => entry.key === answer.question)
        const given = question && answer.state === 'answered'
        return (
          <div key={answer.question}>
            <dt>{question ? say(question.label) : answer.question}</dt>
            <dd>
              {given ? (
                describe(question, answer.value, say, { photo: t('Photo'), voice: t('Voice memo') })
              ) : (
                <i>{STATES[answer.state]}</i>
              )}
            </dd>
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
  )
}
