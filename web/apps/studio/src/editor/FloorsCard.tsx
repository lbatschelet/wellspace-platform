import type { Floor } from '@wellspace/api'
import { Button, Card, SortableList } from '@wellspace/design'
import { LocalText, moved } from '@wellspace/questions/editors'
import { useState } from 'react'

import { t } from '../words'
import { NameForm } from '../ui/parts'
import { hasHeights, nameOf, newFloor, replaced } from './document'
import { FloorDialog } from './FloorDialog'
import type { SectionProps } from './section'
import { usePlaces } from './usePlaces'

/** The floors of a building, for studies inside it. */
export function FloorsCard({ survey, onChange, writing }: SectionProps) {
  const [measuring, setMeasuring] = useState<string | null>(null)
  const place = usePlaces(survey.place).find(({ id }) => id === survey.place)
  const { floors } = survey
  const set = (changed: Floor[]) => {
    onChange({ ...survey, floors: changed })
  }
  const say = ({ name, key }: Floor) => nameOf(name, writing.defaultLanguage, key)
  const measured = floors.find(({ key }) => key === measuring)
  const items = floors.map((floor, index) => ({
    id: floor.key,
    moveLabel: t('Move {name}, {n} of {total}', { name: say(floor), n: index + 1, total: floors.length }),
    content: (
      <FloorRow
        {...{ floor, writing }}
        hasPlace={place !== undefined}
        onChange={(changed) => {
          set(replaced(floors, changed))
        }}
        onMeasure={() => {
          setMeasuring(floor.key)
        }}
        onRemove={() => {
          set(floors.filter(({ key }) => key !== floor.key))
        }}
        name={say(floor)}
      />
    ),
  }))
  return (
    <Card title={t('Floors')}>
      <p>
        {t(
          'Only for a study inside a building. People choose a floor and see it from above, and every answer keeps its floor. The first one in this list is open at the beginning.',
        )}
      </p>
      <SortableList
        items={items}
        onMove={(from, to) => {
          set(moved(floors, from, to))
        }}
      />
      <NameForm
        label={t('Name of a new floor')}
        button={t('Add floor')}
        busy={false}
        onSubmit={(name) => {
          set([...floors, newFloor(survey, name)])
        }}
      />
      {measured && place && (
        <FloorDialog
          place={place.url}
          name={say(measured)}
          start={measured}
          onClose={() => {
            setMeasuring(null)
          }}
          onChoose={(heights) => {
            set(replaced(floors, { ...measured, ...heights }))
            setMeasuring(null)
          }}
        />
      )}
    </Card>
  )
}

interface FloorRowProps {
  floor: Floor
  name: string
  writing: SectionProps['writing']
  hasPlace: boolean
  onChange: (floor: Floor) => void
  onMeasure: () => void
  onRemove: () => void
}

function FloorRow({ floor, name, writing, hasPlace, onChange, onMeasure, onRemove }: FloorRowProps) {
  const { lowest, highest } = floor
  return (
    <div className="stack floor-row">
      <LocalText
        label={t('Name of floor “{key}”', { key: floor.key })}
        text={floor.name}
        writing={writing}
        onChange={(changed) => {
          onChange({ ...floor, name: changed })
        }}
      />
      <div className="line">
        <span>
          {hasHeights(floor)
            ? t('{lowest} to {highest} m above sea level', { lowest, highest })
            : t('No heights yet')}
        </span>
        <Button size="small" disabled={!hasPlace} onClick={onMeasure}>
          {t('Set the heights of {name}', { name })}
        </Button>
        <Button size="small" icon="trash" onClick={onRemove}>
          {t('Remove {name}', { name })}
        </Button>
      </div>
    </div>
  )
}
