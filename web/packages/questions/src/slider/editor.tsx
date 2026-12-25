import type { QuestionOf } from '@wellspace/api'

import { LocalText } from '../editors/LocalText'
import { NumberField } from '../editors/NumberField'
import type { EditorProps } from '../editors/types'

export function SliderEditor({ question, onChange, writing }: EditorProps<QuestionOf<'slider'>>) {
  const set = (changes: Partial<QuestionOf<'slider'>>) => {
    onChange({ ...question, ...changes })
  }
  return (
    <>
      <div className="row">
        <LocalText
          label="Left end"
          text={question.low}
          writing={writing}
          onChange={(low) => {
            set({ low })
          }}
        />
        <LocalText
          label="Right end"
          text={question.high}
          writing={writing}
          onChange={(high) => {
            set({ high })
          }}
        />
      </div>
      <div className="row">
        <NumberField
          label="Lowest value"
          value={question.min}
          onChange={(min) => {
            set({ min })
          }}
        />
        <NumberField
          label="Highest value"
          value={question.max}
          onChange={(max) => {
            set({ max })
          }}
        />
        <NumberField
          label="Step"
          value={question.step}
          min={0}
          onChange={(step) => {
            set({ step })
          }}
        />
      </div>
    </>
  )
}
