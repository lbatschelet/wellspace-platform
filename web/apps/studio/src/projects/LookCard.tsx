import type { Project } from '@wellspace/api'
import {
  Button,
  Card,
  Choice,
  ChoiceList,
  Field,
  ProjectName,
  type SchemeName,
  SchemePicker,
  SCHEMES,
  Sheet,
} from '@wellspace/design'

import { useState } from 'react'

import { NameForm } from '../ui/parts'
import { t } from '../words'

const NAMES: Record<SchemeName, string> = {
  lake: t('Lake'),
  forest: t('Forest'),
  sun: t('Sun'),
  brick: t('Brick'),
  plum: t('Plum'),
  blossom: t('Blossom'),
  ice: t('Ice'),
  night: t('Night'),
}
const READY = (Object.keys(NAMES) as SchemeName[]).map((key) => ({ ...SCHEMES[key], label: NAMES[key] }))

function noChange() {
  // The example cannot be answered.
}

export interface LookCardProps {
  name: string
  look: Project['look']
  busy: boolean
  onChange: (look: Project['look']) => void
}

/** How the project looks to participants. Takes effect at once, also for published surveys. */
export function LookCard({ name, look, busy, onChange }: LookCardProps) {
  // Kept here first, because a colour picker reports every shade on the way.
  const [scheme, setScheme] = useState({ field: look.field, onField: look.on_field })
  const { field, onField } = scheme
  return (
    <Card title={t('Look')}>
      <p>
        {t('Participants see this in every survey of the project, at once and without publishing again.')}
      </p>
      <Field label={t('Colours')}>
        <SchemePicker
          label={t('Colours')}
          customLabel={t('A colour of your own')}
          schemes={READY}
          value={scheme}
          onChange={setScheme}
        />
      </Field>
      <Sheet label={t('Example')} scheme={scheme}>
        <Field label={t('How do you feel here?')} size="large">
          <ChoiceList>
            <Choice kind="one" name="example" checked onChange={noChange}>
              {t('Comfortable')}
            </Choice>
            <Choice kind="one" name="example" checked={false} onChange={noChange}>
              {t('Uncomfortable')}
            </Choice>
          </ChoiceList>
        </Field>
      </Sheet>
      <div>
        <Button
          kind="primary"
          disabled={busy || (field === look.field && onField === look.on_field)}
          onClick={() => {
            onChange({ ...look, field, on_field: onField })
          }}
        >
          {t('Use these colours')}
        </Button>
      </div>
      <p>
        <ProjectName slanted={look.slanted}>{name.slice(look.slanted.length)}</ProjectName>
      </p>
      <NameForm
        label={t('Beginning of the name to slant, or empty')}
        button={t('Use')}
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
