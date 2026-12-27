import type { QuestionOf } from '@wellspace/api'
import { PictureChoice, PictureList } from '@wellspace/design'
import { useId } from 'react'

import { labelOf } from '../labelOf'
import { drawOrder, inOrder } from '../order'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

interface Draft {
  option: string | null
  /** All pictures as they are shown. Null: as they stand in the question. */
  order: string[] | null
}

type Pictures = QuestionOf<'pictures'>

const shown = ({ options, random }: Pictures, { order }: Draft) => inOrder(options, random ? order : null)

function View({ question, value, onChange, say }: ViewProps<Pictures, Draft>) {
  const name = useId()
  return (
    <PictureList>
      {shown(question, value).map(({ key, label, picture }) => (
        <PictureChoice
          key={key}
          name={name}
          src={`/pictures/${picture}`}
          label={say(label)}
          caption={question.captions}
          checked={value.option === key}
          onChoose={() => {
            onChange({ ...value, option: key })
          }}
        />
      ))}
    </PictureList>
  )
}

export const pictures: QuestionType<Pictures, Draft> = {
  begin: ({ options, random }) => ({ option: null, order: drawOrder(options, random) }),
  View,
  finish(value, question) {
    if (value.option === null) return SKIPPED
    const order = question.random ? shown(question, value).map(({ key }) => key) : null
    return { state: 'answered', value: { option: value.option, order } }
  },
  describe: ({ options }, value, say) => labelOf(options, (value as { option: string }).option, say),
}
