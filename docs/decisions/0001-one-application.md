# 1. One application with strict inner borders

**Decided 2026-12-25.** The server is one Django application split into modules, plus a separate worker for 3D files.

Several small services would need to be deployed, secured and watched one by one, which one part-time
maintainer cannot do. One application without inner borders turns into a knot. So: one application, and
automatic checks that keep its modules apart. The worker is separate because it opens files from strangers
and uses a lot of memory.
