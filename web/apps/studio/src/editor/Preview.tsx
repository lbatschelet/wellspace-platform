import { type Question, textIn } from '@wellspace/api'
import { Sheet } from '@wellspace/design'
import { QuestionField, typeOf } from '@wellspace/questions'
import type { Writing } from '@wellspace/questions/editors'
import { useState } from 'react'

import { useProject } from '../ui/parts'

export interface PreviewProps {
  questions: { question: Question; required: boolean }[]
  writing: Writing
}

/** Questions exactly as participants see them. What is entered here goes nowhere. */
export function Preview({ questions, writing }: PreviewProps) {
  const { look } = useProject()
  const [values, setValues] = useState<Record<string, unknown>>({})
  if (questions.length === 0) return null
  return (
    <Sheet label="Preview" scheme={{ field: look.field, onField: look.on_field }}>
      {questions.map(({ question, required }) => (
        <QuestionField
          key={question.key}
          question={question}
          required={required}
          requiredLabel="required"
          value={values[question.key] ?? typeOf(question).empty}
          onChange={(value) => {
            setValues({ ...values, [question.key]: value })
          }}
          say={(text) => textIn(text, writing.language, writing.defaultLanguage)}
          words={{ noNames: 'Please do not write any names.', otherText: 'Please specify' }}
        />
      ))}
    </Sheet>
  )
}
