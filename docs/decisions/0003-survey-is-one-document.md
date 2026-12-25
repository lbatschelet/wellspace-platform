# 3. A survey is one document

**Decided 2026-12-25.** A survey (texts, questions, questionnaires, stations, settings) is stored as one
structured document with a fixed schema, not spread over many tables.

Publishing then means: check the document, freeze a copy, give it a number. A participant's answers point to
that copy, so the exact wording they saw is always known. Accounts, projects, places and answers stay in
ordinary tables, because they are searched and counted.
