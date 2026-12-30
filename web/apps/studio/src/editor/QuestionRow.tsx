import type { Problem, Question } from '@wellspace/api'
import { Badge } from '@wellspace/design'
import { QUESTION_TYPES } from '@wellspace/questions/editors'

import { nameOf } from './document'
import type { SectionProps } from './section'
import { t } from '../words'

/** What every row of the list is given. */
export interface InList {
  problems: readonly Problem[]
  writing: SectionProps['writing']
  /** The id of what is open. */
  current: string | null
  onOpen: (id: string) => void
}

interface RowProps extends InList {
  id: string
  title: string
  about: (string | false)[]
  retired?: boolean
  incomplete: boolean
}

/** One line that opens a question or a random draw, also for those who may only look. */
export function Row({ id, title, about, retired = false, incomplete, current, onOpen }: RowProps) {
  return (
    <div className="build-row">
      <button
        type="button"
        className="line-main"
        aria-pressed={id === current}
        onClick={() => {
          onOpen(id)
        }}
      >
        {title} <small>{about.filter(Boolean).join(' · ')}</small>
      </button>
      {retired && <Badge kind="warning">{t('Retired')}</Badge>}
      {incomplete && <Badge kind="warning">{t('Incomplete')}</Badge>}
    </div>
  )
}

interface QuestionRowProps extends InList {
  question: Question
  required?: boolean
  /** Whether something is wrong with its place in the order. */
  misplaced?: boolean
}

export function QuestionRow({ question, required = false, misplaced = false, ...list }: QuestionRowProps) {
  const { key, label, type, about_person, retired } = question
  const incomplete = misplaced || list.problems.some(({ where }) => where.startsWith(`questions.${key}.`))
  return (
    <Row
      {...{ ...list, retired, incomplete }}
      id={key}
      title={nameOf(label, list.writing.defaultLanguage, key)}
      about={[QUESTION_TYPES[type].name, required && t('Required'), about_person && t('About the person')]}
    />
  )
}
