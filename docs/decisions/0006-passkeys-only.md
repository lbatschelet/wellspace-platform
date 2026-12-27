# 6. The studio opens with passkeys only

**Decided 2026-12-27.** Nobody has a password. People sign in with a passkey, which their device or password
manager keeps.

- **Why:** a password can be guessed, used twice, or typed into a copy of our website. A passkey only answers the
  website it was made for, and we store nothing that would let anybody in.
- **What we ask for:** the device must check who holds it, with a face, a finger or a code. That makes two proofs in
  one step: having the device, and being its owner.
- **Losing it:** we send no email, so an administrator makes a link that works once and for one day. Using it removes
  the passkeys from before. This link is the weakest point, so only administrators can make one.
- **Links carry their secret behind the `#`.** Browsers do not send that part, so it stands in no log.
- **Not used:** counting how often a passkey signed. Passkeys that exist on several devices do not count.

The library `webauthn` checks the signatures, and `@simplewebauthn/browser` talks to the browser. We write no
cryptography ourselves. See `server/src/wellspace/accounts/ceremonies.py`.
