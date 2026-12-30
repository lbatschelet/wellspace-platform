import type { Question, Questionnaire, Slot } from '@wellspace/api'
import { Card, Empty } from '@wellspace/design'
import { toKey } from '@wellspace/questions/editors'

import {
  keysOf,
  nameOf,
  slotQuestions,
  withChanged,
  withCopy,
  withoutQuestion,
  withoutSlots,
} from './document'
import { DrawEditor } from './DrawEditor'
import { QuestionEditor } from './QuestionEditor'
import { idOf } from './QuestionList'
import type { QuestionsProps } from './section'
import { t } from '../words'

type OpenedIn = Pick<QuestionsProps, 'survey' | 'onChange' | 'writing' | 'open' | 'onOpen'>

/** What is open: a random draw, or a question. The first question, as long as nothing was chosen. */
export function openIn({ survey, open }: Pick<OpenedIn, 'survey' | 'open'>, { slots }: Questionnaire) {
  const draw = slots.find((slot) => idOf(slots, slot) === open)
  if (draw?.kind === 'pool') return { id: open, draw }
  const find = (key: string | null | undefined) => survey.questions.find((entry) => entry.key === key)
  const question = find(open) ?? find(slots.flatMap(slotQuestions)[0]) ?? survey.questions[0]
  return { id: question?.key ?? null, question }
}

interface OpenedProps extends OpenedIn {
  asking: Questionnaire
  onSlots: (slots: Slot[]) => void
}

/** Everything about what is open. */
export function Opened(props: OpenedProps) {
  const { survey, asking, onChange, onOpen, onSlots, writing } = props
  const { slots } = asking
  const { draw, question } = openIn(props, asking)
  if (draw) {
    const used = new Set(slots.flatMap(slotQuestions))
    const free = survey.questions.filter((entry) => !entry.retired && !used.has(entry.key))
    return (
      <DrawEditor
        draw={draw}
        questions={[...survey.questions.filter((entry) => draw.questions.includes(entry.key)), ...free]}
        titleOf={(entry: Question) => nameOf(entry.label, writing.defaultLanguage, entry.key)}
        onChange={(changed) => {
          onSlots(slots.map((slot) => (slot === draw ? changed : slot)))
        }}
        onTakeOut={() => {
          onSlots(slots.filter((slot) => slot !== draw))
          onOpen(null)
        }}
      />
    )
  }
  if (!question)
    return (
      <Card>
        <Empty title={t('No questions yet')}>{t('Add the first one. You choose how it is answered.')}</Empty>
      </Card>
    )
  const slot = slots.find((entry) => slotQuestions(entry).includes(question.key))
  return (
    <QuestionEditor
      key={question.key}
      {...{ question, slot, writing }}
      onChange={(changed) => {
        onChange(withChanged(survey, changed))
      }}
      onRequired={(required) => {
        onSlots(slots.map((other) => (other === slot ? { ...other, required } : other)))
      }}
      onTakeOut={() => {
        onSlots(withoutSlots(slots, question.key))
      }}
      onCopy={() => {
        const key = toKey(question.key, keysOf(survey.questions))
        onChange(withCopy(survey, question, key))
        onOpen(key)
      }}
      onDelete={() => {
        onChange(withoutQuestion(survey, question.key))
        onOpen(null)
      }}
    />
  )
}
