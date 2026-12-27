"""All that the rest of the server may use of the accounts. Promises: contracts/modules.yaml, G."""

from wellspace.accounts.ceremonies import NewPasskey, ask_to_sign_in, check_new
from wellspace.accounts.passkeys import (
    Key,
    Link,
    add_key,
    ask_newcomer,
    ask_person,
    create,
    keys,
    link_for,
    new_link,
    owner_of,
    remove_key,
    use_link,
)
from wellspace.accounts.services import (
    Person,
    allow_projects,
    everybody,
    find,
    make_administrator,
    normal_email,
    people,
    switch,
)
from wellspace.accounts.sessions import sign_in, sign_out, signed_in

__all__ = [
    "Key",
    "Link",
    "NewPasskey",
    "Person",
    "add_key",
    "allow_projects",
    "ask_newcomer",
    "ask_person",
    "ask_to_sign_in",
    "check_new",
    "create",
    "everybody",
    "find",
    "keys",
    "link_for",
    "make_administrator",
    "new_link",
    "normal_email",
    "owner_of",
    "people",
    "remove_key",
    "sign_in",
    "sign_out",
    "signed_in",
    "switch",
    "use_link",
]
