import type { Position, QuestionOf } from '@wellspace/api'
import { Button, PointedSpot, TextArea } from '@wellspace/design'

import { type QuestionType, SKIPPED, type ViewProps } from '../types'

interface Draft extends Position {
  reason: string
}

interface Spot extends Position {
  reason: string | null
}

type Spots = QuestionOf<'spots'>

const nameOf = (words: { spotsName: string }, index: number) =>
  words.spotsName.replace('{n}', String(index + 1))

function View({ question, value, onChange, say, words, pointAt }: ViewProps<Spots, Draft[]>) {
  const point = async () => {
    const spot = await pointAt(say(question.label), value)
    if (spot) onChange([...value, { ...spot, reason: '' }])
  }
  return (
    <>
      {value.map((spot, index) => (
        <PointedSpot
          key={index}
          name={nameOf(words, index)}
          removeLabel={words.spotsRemove.replace('{n}', String(index + 1))}
          onRemove={() => {
            onChange(value.filter((other) => other !== spot))
          }}
        >
          {question.reasons && (
            <TextArea
              aria-label={`${nameOf(words, index)}: ${words.spotsWhy}`}
              placeholder={words.spotsWhy}
              maxLength={question.max_length}
              rows={2}
              value={spot.reason}
              onChange={({ target }) => {
                onChange(value.map((other) => (other === spot ? { ...spot, reason: target.value } : other)))
              }}
            />
          )}
        </PointedSpot>
      ))}
      {value.length < question.most && (
        <div>
          <Button icon="pinAdd" onClick={() => void point()}>
            {value.length > 0 ? words.spotsAnother : words.spotsPoint}
          </Button>
        </div>
      )}
    </>
  )
}

export const spots: QuestionType<Spots, Draft[]> = {
  begin: () => [],
  View,
  reminder: (words, { most, reasons }) =>
    [most > 1 && words.spotsMost.replace('{n}', String(most)), reasons && words.noNames]
      .filter(Boolean)
      .join(' '),
  finish(given) {
    if (given.length === 0) return SKIPPED
    return {
      state: 'answered',
      value: given.map(({ reason, ...spot }) => ({ ...spot, reason: reason.trim() || null })),
    }
  },
  spots: (value) => value as Spot[] | null,
  describe: (_, value, _say, names) =>
    (value as Spot[])
      .map(({ reason }, index) => [nameOf(names, index), reason].filter(Boolean).join(': '))
      .join(', '),
}
