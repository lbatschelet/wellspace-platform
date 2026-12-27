import { NOTHING, ReportForm } from '@wellspace/report'
import { studioLanguage } from '@wellspace/words'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { api } from '../data'
import { Entrance } from '../Entrance'
import { LeaveGuard } from '../ui/saving'
import { t } from '../words'

const wordsOfForm = () => ({
  failed: t('That did not work. Please try again.'),
  reportContact: t('Your email address, if we may ask back (optional)'),
  reportDetails: t('We add this to find the problem'),
  reportHelp: t('What did you do, and what happened then?'),
  reportIdea: t('An idea'),
  reportKind: t('What is it about?'),
  reportOther: t('Something else'),
  reportProblem: t('Something does not work'),
  reportSend: t('Send'),
  reportText: t('What would you like to tell us?'),
  reportThanks: t('Thank you! Your report has arrived.'),
  reportTooMany: t('Many reports came from here just now. Please try again in an hour.'),
  reportWho: t('Only the people who run this Wellspace read this.'),
})

/** For everybody, also without an account: who cannot sign in has something to report, too. */
export function ReportPage() {
  const [search] = useSearchParams()
  const [written, onWrite] = useState(NOTHING)
  return (
    <Entrance
      title={t('Report a problem or an idea')}
      foot={<Link to="/studio">{t('To your projects')}</Link>}
    >
      <ReportForm
        {...{ api, written, onWrite }}
        words={wordsOfForm()}
        language={studioLanguage()}
        page={search.get('from') ?? ''}
      />
      <LeaveGuard changed={written.text !== ''} />
    </Entrance>
  )
}
