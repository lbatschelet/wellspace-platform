import { Button, SearchInput } from '@wellspace/design'
import { useState } from 'react'

import { ErrorNotice } from '../ui/parts'
import { useAction } from '../ui/useAction'
import { type Found, search } from './search'
import type { Corner } from './tiles'
import { t } from '../words'

/** Finds a spot by its name or address. Used inside a form, so it has none of its own. */
export function PlaceSearch({ onFind }: { onFind: (corner: Corner) => void }) {
  const [text, setText] = useState('')
  const [found, setFound] = useState<Found[] | null>(null)
  const look = useAction(search, { onDone: setFound })
  return (
    <div className="stack">
      <SearchInput
        aria-label={t('Go to an address or a place')}
        placeholder={t('Go to an address or a place')}
        value={text}
        onChange={(event) => {
          setText(event.target.value)
        }}
        onKeyDown={(event) => {
          if (event.key !== 'Enter') return
          event.preventDefault()
          if (text.trim().length > 1) look.run(text.trim())
        }}
      />
      <ErrorNotice error={look.error} />
      {found?.length === 0 && <p>{t('Nothing found.')}</p>}
      {found && found.length > 0 && (
        <div className="line">
          {found.map(({ id, name, corner }) => (
            <Button
              key={id}
              size="small"
              onClick={() => {
                setFound(null)
                onFind(corner)
              }}
            >
              {name}
            </Button>
          ))}
        </div>
      )}
    </div>
  )
}
