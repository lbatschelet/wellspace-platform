import { vi } from 'vitest'

/** A device that keeps passkeys, in a browser that can ask it. */

const bytes = (text: string) => new TextEncoder().encode(text).buffer

/** What the server asks. The device only gives it back. */
export const QUESTION = {
  ...{ challenge: 'cXVlc3Rpb24', rpId: 'localhost', allowCredentials: [] },
  ...{ rp: { name: 'Wellspace' }, user: { id: 'bWU', name: 'me', displayName: 'me' }, pubKeyCredParams: [] },
}

/** Answers with this passkey, or fails in the way a browser would. */
export function device(passkey: string | DOMException) {
  const answer = (response: object) => () =>
    passkey instanceof DOMException
      ? Promise.reject(passkey)
      : Promise.resolve({
          ...{ id: passkey, rawId: bytes(passkey), type: 'public-key', response },
          getClientExtensionResults: () => ({}),
        })
  const clientDataJSON = bytes('question')
  const create = vi.fn(answer({ clientDataJSON, attestationObject: bytes('made') }))
  const get = vi.fn(answer({ clientDataJSON, authenticatorData: bytes('data'), signature: bytes('signed') }))
  vi.stubGlobal('PublicKeyCredential', Object)
  vi.stubGlobal(
    'navigator',
    Object.assign(Object.create(navigator) as object, { credentials: { create, get } }),
  )
  return { create, get }
}

export const cancelled = () => new DOMException('The person said no.', 'NotAllowedError')
