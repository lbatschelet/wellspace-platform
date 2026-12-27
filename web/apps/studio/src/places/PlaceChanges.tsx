import { type StudioPlace, unwrap } from '@wellspace/api'
import { Button, Dialog } from '@wellspace/design'
import { useState } from 'react'

import { api } from '../data'
import { ErrorNotice, NameForm, useProject } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { t } from '../words'

type Change = Pick<StudioPlace, 'name' | 'retired'>

/** Renames a place, or takes it out of the choice for surveys. Its versions stay as they are. */
export function PlaceChanges({ place }: { place: StudioPlace }) {
  const { id: project } = useProject()
  const [renaming, setRenaming] = useState(false)
  const { name, retired } = place
  const change = useAction(
    (changes: Partial<Change>) =>
      unwrap(
        api.PUT('/api/studio/projects/{project}/places/{place}', {
          params: { path: { project, place: place.id } },
          body: { name, retired, ...changes },
        }),
      ),
    {
      refresh: ['project', project],
      onDone: () => {
        setRenaming(false)
      },
    },
  )
  return (
    <>
      <div className="line">
        <Button
          size="small"
          onClick={() => {
            setRenaming(true)
          }}
        >
          {t('Rename')}
        </Button>
        <Button
          size="small"
          disabled={change.busy}
          onClick={() => {
            change.run({ retired: !retired })
          }}
        >
          {retired ? t('Use it again') : t('Retire')}
        </Button>
        {retired && <span>{t('Surveys that use this place keep it. New ones cannot choose it.')}</span>}
      </div>
      <ErrorNotice error={change.error} />
      {renaming && (
        <Dialog
          title={t('Rename {name}', { name })}
          closeLabel={t('Close')}
          onClose={() => {
            setRenaming(false)
          }}
        >
          <ErrorNotice error={change.error} />
          <NameForm
            label={t('New name')}
            button={t('Rename')}
            start={name}
            busy={change.busy}
            onSubmit={(changed) => change.attempt({ name: changed })}
          />
        </Dialog>
      )}
    </>
  )
}
