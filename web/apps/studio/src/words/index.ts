import { translator } from '@wellspace/words'

import { A_TO_M } from './german-a-m'
import { N_TO_R } from './german-n-z'
import { S_TO_Z } from './german-s-z'
import { WITH_VALUES } from './german-values'

export { actionName } from './actions'
export { explain } from './problems'

/** Says a text in the person's language. */
export const t = translator({ ...A_TO_M, ...N_TO_R, ...S_TO_Z, ...WITH_VALUES })
