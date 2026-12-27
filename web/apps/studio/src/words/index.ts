import { translator } from '@wellspace/words'

import { A_TO_M } from './german-a-m'
import { N_TO_Z } from './german-n-z'
import { WITH_VALUES } from './german-values'

export { actionName } from './actions'
export { explain } from './problems'

/** Says a text in the person's language. */
export const t = translator({ ...A_TO_M, ...N_TO_Z, ...WITH_VALUES })
