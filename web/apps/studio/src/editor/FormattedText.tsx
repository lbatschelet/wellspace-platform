import { Button, Prose } from '@wellspace/design'
import { LocalText } from '@wellspace/questions/editors'
import { type ComponentProps, useLayoutEffect, useRef, useState } from 'react'

import { LinkDialog } from './LinkDialog'
import { bold, type Chosen, linkAt, withLink } from './marks'
import { t } from '../words'

const NOT_YET = document.createElement('textarea')

export interface FormattedTextProps extends Omit<
  ComponentProps<typeof LocalText>,
  'area' | 'above' | 'below'
> {
  /** Whether participants can follow links in this text. */
  links: boolean
}

/** A longer text with bold words and links, and how participants will see it. */
export function FormattedText({ links, ...rest }: FormattedTextProps) {
  const { label, text, writing, onChange } = rest
  const written = text[writing.language] ?? ''
  const area = useRef<HTMLTextAreaElement>(NOT_YET)
  const next = useRef<Chosen>(null)
  const [linking, setLinking] = useState<ReturnType<typeof linkAt>>()

  // The browser moves the cursor to the end of a text that was changed for it.
  useLayoutEffect(() => {
    if (!next.current) return
    area.current.focus()
    area.current.setSelectionRange(next.current.start, next.current.end)
    next.current = null
  })

  const chosen = (): Chosen => {
    const { selectionStart: start, selectionEnd: end } = area.current
    return { text: written, start, end }
  }
  const change = (to: Chosen) => {
    next.current = to
    setLinking(undefined)
    onChange({ ...text, [writing.language]: to.text })
  }

  const above = (
    <div className="format" role="group" aria-label={t('Format “{name}”', { name: label })}>
      <Button
        size="small"
        icon="bold"
        onClick={() => {
          change(bold(chosen()))
        }}
      >
        {t('Bold')}
      </Button>
      <Button
        size="small"
        icon="link"
        onClick={() => {
          setLinking(linkAt(chosen()))
        }}
      >
        {t('Link')}
      </Button>
      <span>{t('Choose words in the text, then press Bold or Link.')}</span>
    </div>
  )
  const below = written !== '' && (
    <section className="as-shown" aria-label={t('“{name}” as people see it', { name: label })}>
      <p>{t('As people see it')}</p>
      <div lang={writing.language}>
        <Prose text={written} links={links} />
      </div>
    </section>
  )
  return (
    <>
      <LocalText {...rest} area={area} above={above} below={below} />
      {linking && (
        <LinkDialog
          link={linking.link}
          onDone={(link) => {
            change(withLink(linking.at, link))
          }}
          onClose={() => {
            setLinking(undefined)
          }}
        />
      )}
    </>
  )
}
