import {
  browserSupportsWebAuthn,
  type PublicKeyCredentialCreationOptionsJSON,
  type PublicKeyCredentialRequestOptionsJSON,
  startAuthentication,
  startRegistration,
} from '@simplewebauthn/browser'
import { unwrap } from '@wellspace/api'

import { api } from './data'
import { t } from './words'

/** Asks the device about passkeys. The server writes the questions and checks the answers. */

type Json = Record<string, unknown>

/** What the device answers, or an error that says in the person's language what to do. */
async function ask(device: () => Promise<object>): Promise<Json> {
  if (!browserSupportsWebAuthn())
    throw new Error(t('This browser cannot use passkeys. Try a newer one, or another device.'))
  try {
    return { ...(await device()) }
  } catch (error) {
    // Browsers do not say whether somebody cancelled, waited too long or has no passkey here.
    const known = error instanceof Error && error.name === 'InvalidStateError'
    throw new Error(
      known
        ? t('There is already a passkey for this account here.')
        : t('No passkey was confirmed. Please try again.'),
      { cause: error },
    )
  }
}

/** Has the device make a passkey, as the server's question says. */
function make(question: Json): Promise<Json> {
  return ask(() =>
    startRegistration({ optionsJSON: question as unknown as PublicKeyCredentialCreationOptionsJSON }),
  )
}

export async function signIn() {
  const question = await unwrap(api.POST('/api/studio/login/question'))
  const answer = await ask(() =>
    startAuthentication({ optionsJSON: question as unknown as PublicKeyCredentialRequestOptionsJSON }),
  )
  return unwrap(api.POST('/api/studio/login', { body: { answer } }))
}

/** Makes an account for somebody who was invited, with a first passkey. */
export async function join(secret: string, name: string) {
  const question = await unwrap(api.POST('/api/studio/invitation/question', { body: { secret, name } }))
  const answer = await make(question)
  return unwrap(api.POST('/api/studio/invitation/newcomer', { body: { secret, name, answer } }))
}

/** With a link for somebody who lost their passkeys: the new one takes their place. */
export async function replaceAll(secret: string) {
  const question = await unwrap(api.POST('/api/studio/access/question', { body: { secret } }))
  const answer = await make(question)
  return unwrap(api.POST('/api/studio/access/passkey', { body: { secret, answer } }))
}

/** Another passkey for the person who is signed in. */
export async function addAnother() {
  const answer = await make(await unwrap(api.POST('/api/studio/passkeys/question')))
  return unwrap(api.POST('/api/studio/passkeys', { body: { answer } }))
}
