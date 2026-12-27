import { Button } from '@wellspace/design'
import { renderSVG } from 'uqr'

import { t } from '../words'

export interface Entry {
  /** What follows the address of the platform. */
  path: string
  /** Null for the survey as a whole, which belongs to no station. */
  station: string | null
}

/** Can still be read when a corner is dirty or torn, and keeps the white edge that phones look for. */
const ON_A_WALL = { ecc: 'M', border: 4 } as const

interface CodeCardProps {
  entry: Entry
  /** The survey's, for the printed sheet. */
  title: string
  chosen: boolean
  onChoose: () => void
}

/** One code with its links. On paper only the names, the code and the address are left. */
export function CodeCard({ entry: { path, station }, title, chosen, onChoose }: CodeCardProps) {
  const phone = `${window.location.origin}/s/${path}`
  const tablet = `${window.location.origin}/kiosk/${path}`
  const picture = `data:image/svg+xml,${encodeURIComponent(renderSVG(phone, ON_A_WALL))}`
  return (
    <section className="ws-card code" data-chosen={chosen}>
      <p className="on-paper">{title}</p>
      <h2 className={station === null ? 'off-paper' : ''}>{station ?? t('Without a station')}</h2>
      <img src={picture} alt={t('QR code for {address}', { address: phone })} />
      <a href={phone}>{`${window.location.host}/s/${path}`}</a>
      <div className="code-tools off-paper">
        <label className="line">
          <input type="checkbox" checked={chosen} onChange={onChoose} />
          {t('Print this one')}
        </label>
        <CopyButton label={t('Copy the link')} text={phone} />
        <CopyButton label={t('Copy the link for a tablet')} text={tablet} />
        <a href={picture} download={`${path.replace('/', '-')}.svg`}>
          {t('Download QR code')}
        </a>
      </div>
    </section>
  )
}

function CopyButton({ label, text }: { label: string; text: string }) {
  return (
    <Button
      size="small"
      onClick={() => {
        void navigator.clipboard.writeText(text)
      }}
    >
      {label}
    </Button>
  )
}
