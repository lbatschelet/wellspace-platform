import type { Logo } from '@wellspace/api'
import { Button, Card, Notice } from '@wellspace/design'
import { LocalText } from '@wellspace/questions/editors'

import { PictureUpload } from '../pictures/PictureUpload'
import { StoredPicture } from '../pictures/StoredPicture'
import { useProject } from '../ui/parts'
import { t } from '../words'
import { nameOf } from './document'
import type { SectionProps } from './section'

const MOST = 12

/** The logos below the information. */
export function LogosCard({ survey, onChange, writing }: SectionProps) {
  const { isOwner } = useProject()
  const { logos } = survey
  const set = (changed: Logo[]) => {
    onChange({ ...survey, logos: changed })
  }
  return (
    <Card title={t('Logos')}>
      <p className="hint">
        {t(
          'Of whoever is behind the survey, such as a university or a city. They stand below the information.',
        )}
      </p>
      {logos.map((logo, index) => (
        <div key={logo.picture} className="stack">
          <StoredPicture id={logo.picture} alt={nameOf(logo.name, writing.defaultLanguage, t('Logo'))} />
          <LocalText
            label={t('Name of logo {n}', { n: index + 1 })}
            help={t('Read out to people who cannot see it.')}
            text={logo.name}
            writing={writing}
            onChange={(name) => {
              set(logos.with(index, { ...logo, name }))
            }}
          />
          <div>
            <Button
              icon="trash"
              size="small"
              onClick={() => {
                set(logos.toSpliced(index, 1))
              }}
            >
              {t('Remove logo {n}', { n: index + 1 })}
            </Button>
          </div>
        </div>
      ))}
      {isOwner && logos.length < MOST && (
        <PictureUpload
          label={t('Add a logo')}
          onDone={(picture) => {
            set([...logos, { picture, name: {} }])
          }}
        />
      )}
      {logos.length === MOST && <Notice>{t('There is room for {most} logos.', { most: MOST })}</Notice>}
    </Card>
  )
}
