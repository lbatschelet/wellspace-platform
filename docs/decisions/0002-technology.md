# 2. Technology

**Decided 2026-12-25.** Django 5.2 LTS, PostgreSQL, TypeScript with React, Docker.

- **Django** brings login, permissions, forms of protection and database changes in one maintained package.
  5.2 receives security fixes until April 2028, past the Zurich study in summer 2027.
  Speed: the server only hands out small texts and stores answers. The heavy work happens in the
  participant's phone and in the worker.
- **PostgreSQL** can itself refuse changes to published surveys and saved answers.
  Its map extension PostGIS is left out until something needs it: a point-in-area check is a few lines.
- **TypeScript with React** for both web apps, with types generated from the server.
- **Docker** so that wellspace.ch, the University of Bern or anyone else can run the same thing.
