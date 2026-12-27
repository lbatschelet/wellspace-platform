import type { QuestionOf } from '@wellspace/api'
import { ChoiceList, RankedChoice } from '@wellspace/design'

import { labelOf } from '../labelOf'
import { drawOrder, inOrder } from '../order'
import { type QuestionType, SKIPPED, type ViewProps } from '../types'

interface Draft {
  /** From the first place on. */
  ranking: string[]
  /** All options as they are shown. Null: as they stand in the question. */
  order: string[] | null
}

type Ranking = QuestionOf<'ranking'>

const shown = ({ options, random }: Ranking, { order }: Draft) => inOrder(options, random ? order : null)

function View({ question, value, onChange, say, words }: ViewProps<Ranking, Draft>) {
  const { ranking } = value
  const placeOf = (key: string) => (ranking.includes(key) ? ranking.indexOf(key) + 1 : null)
  return (
    <ChoiceList inOrder>
      {shown(question, value).map(({ key, label }) => (
        <RankedChoice
          key={key}
          label={say(label)}
          place={placeOf(key)}
          placeLabel={words.rankingPlace.replace('{n}', String(placeOf(key)))}
          full={ranking.length >= question.places}
          onTap={() => {
            const others = ranking.filter((other) => other !== key)
            onChange({ ...value, ranking: placeOf(key) ? others : [...others, key] })
          }}
        />
      ))}
    </ChoiceList>
  )
}

export const ranking: QuestionType<Ranking, Draft> = {
  begin: ({ options, random }) => ({ ranking: [], order: drawOrder(options, random) }),
  View,
  reminder: (words, { places }) => words.rankingHint.replace('{n}', String(places)),
  finish(value, question) {
    if (value.ranking.length === 0) return SKIPPED
    if (value.ranking.length !== question.places) return 'ranking_incomplete'
    const order = question.random ? shown(question, value).map(({ key }) => key) : null
    return { state: 'answered', value: { ranking: value.ranking, order } }
  },
  describe({ options }, value, say) {
    return (value as Draft).ranking
      .map((key, index) => `${index + 1}. ${labelOf(options, key, say)}`)
      .join(', ')
  },
}
