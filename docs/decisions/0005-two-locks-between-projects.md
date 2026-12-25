# 5. Two locks between projects

**Decided 2026-12-25.** The code checks who may see a project, and the database checks it once more.

- **First lock, in the code:** services ask for an `Access`, the proof that a person belongs to a project.
- **Second lock, in PostgreSQL:** while a request is answered, the database shows only the rows of one
  project (row-level security). Before a project is open, it shows none. A forgotten filter in our code
  then returns nothing, instead of somebody else's answers.
- A project is opened by `Access`, or for participants by the web address of a survey or place.
  See `server/src/wellspace/common/lock.py`.
- Requests run under a database role that owns no table, so they cannot remove the lock.
  Migrations, the caretaker and backups run with the owner's rights: they work across projects.

Not behind the second lock: accounts, projects, memberships and invitations. A person belongs to several
projects, and an invitation is found by its secret alone. These rely on the first lock.

**A new table** with content of a project needs a rule in its migration (`separate`). A test names every
table that has neither a rule nor a reason to be open.
