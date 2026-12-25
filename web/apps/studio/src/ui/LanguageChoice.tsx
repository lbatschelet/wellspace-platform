import { LanguagePicker } from '@wellspace/design'
import { setStudioLanguage, STUDIO_LANGUAGES, type StudioLanguage, studioLanguage } from '@wellspace/words'

import { t } from '../words'

/** The studio's own language, which has nothing to do with the languages of a survey. */
export function LanguageChoice() {
  return (
    <LanguagePicker
      label={t('Language of the studio')}
      languages={STUDIO_LANGUAGES}
      value={studioLanguage()}
      onChange={(code) => {
        setStudioLanguage(code as StudioLanguage)
        // Every text is read once. With unsaved changes the browser asks before it leaves.
        window.location.reload()
      }}
    />
  )
}
