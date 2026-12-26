import { unwrap } from '@wellspace/api'
import { useQueryClient, useSuspenseQuery } from '@tanstack/react-query'

import { api, read } from '../data'
import { Page, useProject } from '../ui/parts'
import { t } from '../words'
import { TextsEditor } from './TextsEditor'

/** For administrators: what the survey app says in every project that wrote nothing else. */
export function StandardTextsPage() {
  const queries = useQueryClient()
  const { data: entries } = useSuspenseQuery(read.standardTexts())
  return (
    <Page title={t('App texts for all projects')}>
      <p>
        {t(
          'The buttons, hints and messages of the survey app. What you leave empty stays as Wellspace brings it along.',
        )}{' '}
        {t('Surveys that are already published change when they are published again.')}
      </p>
      <TextsEditor
        entries={entries}
        mayWrite
        save={(changes) => unwrap(api.PUT('/api/studio/words', { body: { changes } }))}
        // Everything: the texts of all projects build on these.
        refresh={() => queries.invalidateQueries()}
      />
    </Page>
  )
}

export function ProjectTextsPage() {
  const queries = useQueryClient()
  const { id: project, isOwner } = useProject()
  const { data: entries } = useSuspenseQuery(read.projectTexts(project))
  const params = { path: { project } }
  return (
    <Page title={t('App texts')}>
      <p>
        {t(
          'The buttons, hints and messages of the survey app. What you leave empty stays as it is in all projects.',
        )}{' '}
        {t('Surveys that are already published change when they are published again.')}
      </p>
      <TextsEditor
        entries={entries}
        mayWrite={isOwner}
        save={(changes) =>
          unwrap(api.PUT('/api/studio/projects/{project}/words', { params, body: { changes } }))
        }
        refresh={() => queries.invalidateQueries({ queryKey: ['project', project] })}
      />
    </Page>
  )
}
