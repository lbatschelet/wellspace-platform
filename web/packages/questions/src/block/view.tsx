import type { QuestionOf } from '@wellspace/api'
import { Field } from '@wellspace/design'

import { labelOf } from '../labelOf'
import { drawOrder, inOrder, offered } from '../order'
import { ScaleSteps } from '../scale/ScaleSteps'
import { stepName } from '../scale/stepName'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

interface Draft {
  /** The step of every statement answered so far. Null means “don't know”. */
  steps: Record<string, string | null>
  /** All statements as they are shown. Null: as they stand in the question. */
  order: string[] | null
}

type Block = QuestionOf<'block'>

/** The statements as they are shown. */
const shown = ({ statements, random }: Block, { order }: Draft) => inOrder(statements, random ? order : null)

function View({ question, value, onChange, say, part = 0 }: ViewProps<Block, Draft>) {
  const statement = shown(question, value).at(part)
  if (!statement) return null
  return (
    <Field key={statement.key} size="large" label={say(statement.label)}>
      <ScaleSteps
        scale={question}
        value={value.steps[statement.key]}
        say={say}
        onChange={(step) => {
          onChange({ ...value, steps: { ...value.steps, [statement.key]: step } })
        }}
      />
    </Field>
  )
}

export const block: QuestionType<Block, Draft> = {
  begin: (question) => ({
    steps: {},
    order: drawOrder(question.statements, question.random),
  }),
  View,
  parts: {
    count: (question) => offered(question.statements).length,
    given(value, question, part) {
      const statement = shown(question, value).at(part)
      return statement !== undefined && statement.key in value.steps
    },
  },
  finish(value, question) {
    if (Object.keys(value.steps).length === 0) return SKIPPED
    const order = question.random ? shown(question, value).map(({ key }) => key) : null
    return { state: 'answered', value: { steps: value.steps, order } }
  },
  describe(question, value, say) {
    return Object.entries((value as Draft).steps)
      .map(([key, step]) => `${labelOf(question.statements, key, say)}: ${stepName(question, step, say)}`)
      .join(', ')
  },
}
