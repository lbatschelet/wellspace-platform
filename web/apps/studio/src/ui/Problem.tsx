import { ApiError } from '@wellspace/api'
import { Empty } from '@wellspace/design'
import { Link, useRouteError } from 'react-router'

import { ReportLink } from './ReportLink'
import { messageOf } from './useAction'
import { t } from '../words'

/** Shown in place of a page that does not exist or cannot be shown. */
export function Problem() {
  const error = useRouteError()
  const missing = !error || (error instanceof ApiError && error.status === 404)
  return (
    <Empty
      title={missing ? t('This page does not exist') : t('This page cannot be shown')}
      action={
        <>
          <Link to="/studio">{t('To your projects')}</Link>
          <ReportLink />
        </>
      }
    >
      {missing ? t('It may have been deleted, or you no longer belong to the project.') : messageOf(error)}
    </Empty>
  )
}
