import { Link, useLocation } from 'react-router'

import { t } from '../words'

/** Stands on every page. The address of the page goes along, without what comes behind it: it may be secret. */
export function ReportLink() {
  const { pathname } = useLocation()
  return <Link to={`/studio/report?from=${pathname}`}>{t('Report a problem or an idea')}</Link>
}
