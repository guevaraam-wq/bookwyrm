# BookWyrm resume evidence

**Proposed project entry:** BookWyrm | Student Developer, CSCI 360

BookWyrm is a federated social reading application for tracking books, sharing reviews, and discovering what to read. I extended and tested an existing codebase using Python, Django, PostgreSQL, Redis, pytest, and Mermaid. [Public course fork](https://github.com/guevaraam-wq/bookwyrm)

The implementation evidence below comes from the course fork. The bulk feature, Assignment 7 Redis work, and Assignment 8 importer work are on separate branches.

## 1. Bulk connector management

**Exact resume wording:** Built bulk activation and deactivation in Django, enabling administrators to update selections of up to 500 connector IDs in one atomic PostgreSQL transaction.

- **Branch:** [`feature/bulk-connector-management`](https://github.com/guevaraam-wq/bookwyrm/tree/feature/bulk-connector-management) at `19d04e0eb`.
- **Commits:** [`ad6140fa5` — bulk controls and transaction](https://github.com/guevaraam-wq/bookwyrm/commit/ad6140fa5) and [`0fa40c11c` — validation and feedback](https://github.com/guevaraam-wq/bookwyrm/commit/0fa40c11c).
- **Source:** [Django view and form](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/views/admin/connectors.py), [connector model](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/models/connector.py), and [regression tests](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/tests/views/admin/test_connectors.py).
- **Evidence:** The form caps raw submitted IDs at 500 before deduplication. The view locks matching rows in a stable order and applies the selected action inside one transaction. The test source covers both actions, a 501-ID rejection, and rollback when the second write raises an error.
- **Qualification:** 500 is an input limit. The claim concerns manual administration on the course fork.

## 2. Django authorization and request protections

**Exact resume wording:** Hardened five Django connector administration endpoints with permission and POST checks and added route-level regression tests for unauthorized requests and missing CSRF tokens.

- **Branch:** `feature/bulk-connector-management` at `19d04e0eb`.
- **Commit:** [`03832dc99` — protect existing connector management actions](https://github.com/guevaraam-wq/bookwyrm/commit/03832dc99).
- **Source:** [Admin handlers](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/views/admin/connectors.py), [route mapping](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/urls.py), and [test module](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/tests/views/admin/test_connectors.py).
- **Evidence:** The five handlers are activate, deactivate, change priority, update, and create. Tests exercise unauthorized requests, GET rejection, and missing CSRF tokens on the five routes. An authorized, token-bearing deactivate request succeeds in the test scenario.
- **Qualification:** The handlers use existing Django CSRF middleware. The work added permission and method enforcement and tested the middleware at these routes.

## 3. Redis regression testing and defect correction

**Exact resume wording:** Fixed an off-by-one Redis sorted-set trimming defect across three insertion paths using pytest and fakeredis. The Assignment 7 full-suite log recorded 1,395 passes and one expected failure.

- **Branch:** [`assignment/a7-automated-testing`](https://github.com/guevaraam-wq/bookwyrm/tree/assignment/a7-automated-testing) at `892bf7502`.
- **Commits:** [`0e41c9d42` — Red](https://github.com/guevaraam-wq/bookwyrm/commit/0e41c9d42), [`06c199bc2` — Green](https://github.com/guevaraam-wq/bookwyrm/commit/06c199bc2), and [`ef8ce9a3e` — Refactor](https://github.com/guevaraam-wq/bookwyrm/commit/ef8ce9a3e).
- **Source:** [RedisStore](https://github.com/guevaraam-wq/bookwyrm/blob/ef8ce9a3e/bookwyrm/redis_store.py) and [capacity regression tests](https://github.com/guevaraam-wq/bookwyrm/blob/ef8ce9a3e/bookwyrm/tests/test_redis_store_capacity.py).
- **Evidence:** The trim endpoint changed from `-N` to `-N-1`. The refactor centralized trimming for single insertion, bulk insertion, and store population. The [saved final log](https://github.com/guevaraam-wq/bookwyrm/blob/ef8ce9a3e/docs/a7-refactor-full-tests.txt) records 1,395 passes, one expected failure, and 41 warnings.
- **Qualification:** The suite result is historical and specific to A7. The regression uses fakeredis for the capacity cases. The final bulk connector branch does not contain this fix.

## 4. Factory Method for reading-history imports

**Exact resume wording:** Implemented Factory Method in Python for seven reading-history import sources and added Django tests for source selection and the Goodreads fallback.

- **Branch:** Coursework [`main`](https://github.com/guevaraam-wq/bookwyrm/tree/main) at `236aabee3`. The commit is also in the A7 branch history.
- **Commit:** [`5880833d3` — apply Factory Method to import](https://github.com/guevaraam-wq/bookwyrm/commit/5880833d3).
- **Source:** [Importer factory](https://github.com/guevaraam-wq/bookwyrm/blob/5880833d3/bookwyrm/importers/importer_factory.py), [import view](https://github.com/guevaraam-wq/bookwyrm/blob/5880833d3/bookwyrm/views/imports/import_data.py), and [factory tests](https://github.com/guevaraam-wq/bookwyrm/blob/5880833d3/bookwyrm/tests/importers/test_importer_factory.py).
- **Evidence:** The registry and test cases cover BookWyrm, Calibre, Goodreads, LibraryThing, OpenLibrary, OpenReads, and Storygraph. Two additional test methods check the fallback for unknown and missing sources.
- **Qualification:** Seven counts source mappings. This implementation belongs to Assignment 8 and is absent from the final bulk connector branch.

## 5. Software architecture and UML modeling

**Exact resume wording:** Documented BookWyrm’s architecture in Mermaid, producing UML sequence diagrams for two reading workflows and a logical view tracing bulk connector updates from Django forms to the database.

- **Branches:** Coursework `main` for the sequence diagrams and `feature/bulk-connector-management` for the extended logical view.
- **Commits:** [`7e4152d2e` — logical architecture and interactions](https://github.com/guevaraam-wq/bookwyrm/commit/7e4152d2e) and [`e8ef36216` — bulk connector logical architecture](https://github.com/guevaraam-wq/bookwyrm/commit/e8ef36216).
- **Source:** [Finish reading sequence](https://github.com/guevaraam-wq/bookwyrm/blob/7e4152d2e/docs/interaction-finish-reading.md), [import reading history sequence](https://github.com/guevaraam-wq/bookwyrm/blob/7e4152d2e/docs/interaction-import-reading.md), and [bulk connector logical view](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/docs/logical-architecture.md).
- **Evidence:** Two fenced Mermaid sequence diagrams and an extended architecture flowchart are inspectable on the public fork. The extended view shows the form, settings view, transaction, model, and database.
- **Qualification:** The sequence diagrams are historical course models. Their claim is about the documentation produced, while the extended architecture view describes the bulk feature revision.

## Supported skills

| Category | Skills and coursework evidence |
|---|---|
| Programming languages | Python in the Django views, RedisStore, and importer factory. |
| Frameworks and data stores | Django views, forms, ORM, and templates. PostgreSQL transactions and row locking. Redis sorted sets. |
| Testing | pytest, Django RequestFactory and test client, fakeredis, test-driven development, and statement coverage. See [connector tests](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/bookwyrm/tests/views/admin/test_connectors.py) and [A7 coverage notes](https://github.com/guevaraam-wq/bookwyrm/blob/892bf7502/docs/a7-coverage-notes.md). |
| Architecture | UML use-case and sequence diagrams, Mermaid, PlantUML, and Factory Method. See the [original use-case source](https://github.com/guevaraam-wq/bookwyrm/blob/cc0b0db85/docs/use-case-diagram.puml) and the diagram and factory links above. |
| Security | Django permission checks, HTTP method enforcement, CSRF regression testing, and STRIDE threat modeling. See [the connector design](https://github.com/guevaraam-wq/bookwyrm/blob/19d04e0eb/docs/DESIGN.md) and the route tests above. |
| Development tools | Git, GitHub, and Docker Compose. See the public commit history and [A7 recorded test environment](https://github.com/guevaraam-wq/bookwyrm/blob/892bf7502/docs/a7-coverage-notes.md). |
