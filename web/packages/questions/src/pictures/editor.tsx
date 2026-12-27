import type { QuestionOf } from '@wellspace/api'
import { Notice, Switch } from '@wellspace/design'

import { OptionRows } from '../editors/OptionRows'
import type { EditorProps } from '../editors/types'
import { t } from '../editors/words'

const MOST = 4

export function PicturesEditor(props: EditorProps<QuestionOf<'pictures'>>) {
  const { question, onChange, writing, pictures } = props
  const { options, captions, random } = question
  const { Upload, Stored } = pictures
  return (
    <>
      <p>
        {t('Take pictures that differ only in what you ask about: same view, same light, same distance.')}
      </p>
      <OptionRows
        options={options}
        writing={writing}
        title={t('Pictures')}
        about={t('Say what each one shows, without judging it. It is read out to people who cannot see it.')}
        one={(n, language) => t('What picture {n} shows ({language})', { n, language })}
        picture={({ picture }, n) => <Stored id={picture} alt={t('Picture {n}', { n })} />}
        onChange={(changed) => {
          onChange({ ...question, options: changed })
        }}
      >
        {options.filter(({ retired }) => !retired).length < MOST ? (
          <Upload
            label={t('Add a picture')}
            onDone={(picture) => {
              // Named after the picture: another one must never get the key of one that was removed.
              const key = `picture-${picture.slice(0, 8)}`
              onChange({ ...question, options: [...options, { key, label: {}, retired: false, picture }] })
            }}
          />
        ) : (
          <Notice>{t('More than {most} pictures are hard to compare on a phone.', { most: MOST })}</Notice>
        )}
      </OptionRows>
      <Switch
        label={t('Show the descriptions below the pictures')}
        checked={captions}
        onChange={(on) => {
          onChange({ ...question, captions: on })
        }}
      />
      <Switch
        label={t('Show the pictures in a random order')}
        checked={random}
        onChange={(on) => {
          onChange({ ...question, random: on })
        }}
      />
    </>
  )
}
