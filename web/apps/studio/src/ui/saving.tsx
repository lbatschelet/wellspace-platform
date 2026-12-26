import { Button, ConfirmDialog, Notice } from '@wellspace/design'
import { useCallback, useEffect } from 'react'
import { useBlocker } from 'react-router'

import { t } from '../words'
import { ErrorNotice } from './parts'

export interface SaveBarProps {
  mayWrite: boolean
  changed: boolean
  busy: boolean
  error: string | null
  /** Somebody else saved in the meantime. */
  conflict: boolean
  onSave: () => void
  onReload: () => void
}

/** Always in sight on pages where one writes: whether everything is saved, and what went wrong. */
export function SaveBar({ mayWrite, changed, busy, error, conflict, onSave, onReload }: SaveBarProps) {
  if (!mayWrite)
    return <Notice>{t('You are a reviewer. You can look at everything but not change it.')}</Notice>
  return (
    <>
      <ErrorNotice error={error} />
      {conflict && <Button onClick={onReload}>{t('Discard my changes and load the other version')}</Button>}
      <div className="save-bar">
        <span>{changed ? t('You have unsaved changes.') : t('Everything is saved.')}</span>
        <Button kind="primary" disabled={!changed || busy} onClick={onSave}>
          {t('Save')}
        </Button>
      </div>
    </>
  )
}

/** Asks before somebody leaves a page with changes that are not saved. */
export function LeaveGuard({ changed }: { changed: boolean }) {
  useEffect(() => {
    if (!changed) return
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault()
    }
    window.addEventListener('beforeunload', warn)
    return () => {
      window.removeEventListener('beforeunload', warn)
    }
  }, [changed])
  const blocker = useBlocker(
    useCallback(
      ({ currentLocation, nextLocation }) => changed && currentLocation.pathname !== nextLocation.pathname,
      [changed],
    ),
  )
  if (blocker.state !== 'blocked') return null
  return (
    <ConfirmDialog
      title={t('Leave without saving?')}
      confirmLabel={t('Leave without saving')}
      cancelLabel={t('Stay here')}
      onConfirm={() => {
        blocker.proceed()
      }}
      onCancel={() => {
        blocker.reset()
      }}
    >
      {t('Your changes will be lost.')}
    </ConfirmDialog>
  )
}
