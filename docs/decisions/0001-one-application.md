# 1. One application with strict inner borders

**Decided 2026-12-25.** The server is one Django application split into modules, plus a separate worker for 3D files.

Several small services would need to be deployed, secured and watched one by one, which one part-time
maintainer cannot do. One application without inner borders turns into a knot. So: one application, and
automatic checks that keep its modules apart. The worker is separate because it opens files from strangers
and uses a lot of memory.

**Confirmed 2026-12-26: strict modules, no separate services.** Lukas asked whether SOLID needs every module to
be a service of its own. It does not: it says which code may depend on which, not how many programs run.

- Each module has a contract. Others may use that contract and nothing behind it, and a check refuses the rest.
- Separate services would add programs to run and update, and an answer could be saved in one and missing in
  the next. That is too much for one person.
- Because modules know only each other's contracts, one of them can still become a service later.
- The 3D worker is separate already: it opens files from strangers and needs far more memory.
