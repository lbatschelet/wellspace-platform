import type { NewReport } from '@wellspace/api'

/** What somebody has written so far. */
export type Written = Required<Pick<NewReport, 'kind' | 'text' | 'contact' | 'website'>>

export const NOTHING: Written = { kind: 'problem', text: '', contact: '', website: '' }
