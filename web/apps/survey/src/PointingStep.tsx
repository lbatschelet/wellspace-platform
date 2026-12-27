import { Button } from '@wellspace/design'

import { Card, Confirm } from './StepCard'
import type { Pointing } from './usePointing'
import type { Words } from './words'

/** The question stays in view, because its window is away meanwhile. */
export function PointingStep({ words, pointing }: { words: Words; pointing: Pointing }) {
  const { title, at, end } = pointing
  const cancel = (
    <Button
      onClick={() => {
        end(null)
      }}
    >
      {words.cancel}
    </Button>
  )
  if (!at)
    return (
      <Card title={title} help={words.chooseSpot}>
        {cancel}
      </Card>
    )
  return (
    <Confirm
      words={words}
      cancel={cancel}
      onConfirm={() => {
        end(at)
      }}
    />
  )
}
