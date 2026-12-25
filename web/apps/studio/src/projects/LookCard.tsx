import type { Project } from '@wellspace/api'
import {
  Card,
  Field,
  ProjectName,
  type SchemeName,
  SchemePicker,
  SCHEMES,
  schemeStyle,
} from '@wellspace/design'
import type { CSSProperties } from 'react'

import { NameForm } from '../ui/parts'

const NAMES: Record<SchemeName, string> = {
  lake: 'Lake',
  forest: 'Forest',
  sun: 'Sun',
  brick: 'Brick',
  plum: 'Plum',
  blossom: 'Blossom',
  ice: 'Ice',
  night: 'Night',
}
const READY = (Object.keys(NAMES) as SchemeName[]).map((key) => ({ ...SCHEMES[key], label: NAMES[key] }))

export interface LookCardProps {
  name: string
  look: Project['look']
  busy: boolean
  onChange: (look: Project['look']) => void
}

/** How the project looks to participants. Takes effect at once, also for published surveys. */
export function LookCard({ name, look, busy, onChange }: LookCardProps) {
  const scheme = { field: look.field, onField: look.on_field }
  return (
    <Card title="Look">
      <p>Participants see this in every survey of the project, at once and without publishing again.</p>
      <Field label="Colours">
        <SchemePicker
          label="Colours"
          customLabel="A colour of your own"
          schemes={READY}
          value={scheme}
          onChange={({ field, onField }) => {
            onChange({ ...look, field, on_field: onField })
          }}
        />
      </Field>
      <div className="look-sample" data-scheme style={schemeStyle(scheme) as CSSProperties}>
        <span>How do you feel here?</span>
      </div>
      <p>
        <ProjectName slanted={look.slanted}>{name.slice(look.slanted.length)}</ProjectName>
      </p>
      <NameForm
        label="Beginning of the name to slant, or empty"
        button="Use"
        start={look.slanted}
        mayBeEmpty
        busy={busy}
        onSubmit={(slanted) => {
          onChange({ ...look, slanted })
        }}
      />
    </Card>
  )
}
