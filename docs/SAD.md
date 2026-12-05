# BookWyrm Software Architecture Document

CSCI 360 Final Project Part 2

## Table of contents

1. [Introduction](#1-introduction)
2. [Use Case View](#2-use-case-view)
3. [Logical View](#3-logical-view)
4. [Architectural View](#4-architectural-view)
5. [GRASP Analysis](#5-grasp-analysis)
6. [Design Patterns](#6-design-patterns)
7. [Security Analysis](#7-security-analysis)
8. [Global and Cultural Impact](#8-global-and-cultural-impact)
9. [Testing](#9-testing)
10. [Activity and State Diagrams](#10-activity-and-state-diagrams)
11. [Architecture Decision Records](#11-architecture-decision-records)
12. [Conclusion](#12-conclusion)

## 1. Introduction

BookWyrm is a federated social reading application. Readers organize books on shelves, record reading progress, publish reviews, discover books, and import reading history. Instances can exchange supported content and activity through ActivityPub. Instance administrators configure their communities and book-data sources. Moderators help govern community activity. Maintainers and operators deploy the service, manage its dependencies, and verify changes. External catalog providers and federated peers supply book data. See [README.md](../README.md), [FEDERATION.md](../FEDERATION.md), and the course [actor inventory](https://github.com/guevaraam-wq/bookwyrm/wiki/Actors) (wiki revision `816fd17`).

The web application uses Python and Django, with Django templates, Bulma, and JavaScript. PostgreSQL stores application data. Celery handles background work, and separate Redis services support the broker and activity streams. The Compose deployment includes nginx and runs Django through Gunicorn. See [pyproject.toml](../pyproject.toml), [docker-compose.yml](../docker-compose.yml), and [gunicorn.conf.py](../gunicorn.conf.py).

### Scope and revision baseline

This document uses bulk connector management as its main example. An authorized instance administrator can activate or deactivate a selection of existing book-data connectors in a single request. The course implementation covers the manual part of [BookWyrm issue #4061](https://github.com/bookwyrm-social/bookwyrm/issues/4061). Automated health checks and scheduled activation or recovery fall outside its scope.

| Revision | Role in this document |
|---|---|
| Upstream baseline `8e3cb8ac7` | Starting point for bulk feature development. |
| `feature/bulk-connector-management` at `19d04e0eb` | Implementation baseline for this document. This live fork tip includes the revised logical architecture diagram. Feature code and tests match local submission verification revision `57d179c37`. |
| Coursework `main` at `236aabee3` | Historical requirements, models, A5 security work, and Assignment 8 Factory Method and GRASP changes. |
| `assignment/a7-automated-testing` at `892bf7502` | Historical automated testing and Redis capacity refactor evidence. |
| `assignment/final-software-architecture-document` | Documentation branch created from the bulk feature baseline. |

The earlier coursework branches were developed separately from the bulk feature and were not merged into the documentation branch. References to their artifacts identify the applicable branch or revision. The source code provides the basis for as-built claims. Earlier assignment outputs and wiki analyses are labeled historical. The modeling conventions are UML use-case, class, and sequence notation, plus a Mermaid component flowchart. A system sequence diagram treats BookWyrm as one participant. An interaction diagram opens that boundary to show internal collaborators. The [diagram manifest](sad-diagrams/README.md) identifies each source and how to regenerate it.

## 2. Use Case View

The original [fully dressed cases](https://github.com/guevaraam-wq/bookwyrm/wiki/Fully%E2%80%90Dressed-Use-Cases) (wiki `4d5c966`) cover recording a finished book, publishing a review, and importing reading history. The updated diagram preserves those cases and adds a separate administrator workflow. Its source derives from the original `docs/use-case-diagram.puml` at `cc0b0db85`. The wiki preserves the original [system sequence diagrams and operation contracts](https://github.com/guevaraam-wq/bookwyrm/wiki/SSDs-and-Operation-Contracts) at `579c09f`.

![Use cases for readers, external data services, followers, and instance administrators](sad-diagrams/use-cases.svg)

### UC-04 — Manage Connector Activation in Bulk

| Field | Description |
|---|---|
| Primary actor | Instance administrator with `bookwyrm.edit_instance_settings`. |
| Trigger | The administrator needs to enable or disable several saved data sources from Settings → Connectors. |
| Preconditions | The actor is signed in and has the permission. A valid submission includes a CSRF token and identifies at least one saved connector. |
| Success guarantee | Each distinct selected connector receives the requested state. Unselected rows and fields outside activation state and reason are preserved by the operation. The response redirects to the list with the processed count. |
| Failure guarantee | A rejected submission leaves the connector states unchanged. A write failure inside the transaction rolls back the whole batch. |

1. The administrator opens Settings → Connectors and sees saved connectors, their states, and bulk controls.
2. The administrator checks the desired rows and chooses **Activate selected** or **Deactivate selected**.
3. BookWyrm checks access and CSRF, validates the submitted action and IDs, and checks that every selected row still exists.
4. BookWyrm applies the requested state to every distinct selected row in one transaction. Activation clears the reason. Deactivation sets the reason to `manual`. Rows already in the target state also receive the specified reason behavior.
5. BookWyrm redirects to the list. The administrator sees the processed count and current saved states.

| Alternative or failure | System response |
|---|---|
| Repeated connector ID | Process it once. All occurrences count toward the raw 500-ID limit. |
| Empty, malformed, or oversized selection, or missing, invalid, or repeated action | Return HTTP 400 with form feedback before writing. A valid ID list can be retained when the action fails validation. |
| A selected row no longer exists | Return HTTP 400 without changes and keep surviving selected rows checked. |
| Missing session, permission, or acceptable CSRF token | A request reaching the login check without a session redirects to login. Permission or CSRF rejection returns HTTP 403. |
| A state write raises an exception | Roll back any earlier writes in the same transaction. Success feedback is skipped and the error propagates. |

![Black-box system sequence for bulk connector activation](sad-diagrams/bulk-ssd.svg)

### Operation contract — Submit bulk connector action

The system operation is an HTTP POST to the existing `settings-connectors` route, handled by `ConnectorSettings.post()`. It accepts one `action` value, repeated `connector_ids`, and a CSRF token. The login and permission checks apply to the settings view. The form accepts up to 500 raw IDs in the range 1 through 2,147,483,647, then deduplicates them. The transaction checks that each accepted ID identifies a saved row before writing.

On success, each selected row has `active=True` and `deactivation_reason=None`, or `active=False` and `deactivation_reason="manual"`, according to the action. Only those two model fields are saved. BookWyrm schedules an actor, action, and count log after commit and redirects with a count of distinct selected rows. Invalid or stale input results in no writes. Failure during the transaction leaves no partial batch. See [the view](../bookwyrm/views/admin/connectors.py), [the URL configuration](../bookwyrm/urls.py), and [the model](../bookwyrm/models/connector.py) at `19d04e0eb`.

### Requirements and acceptance traceability

The historical [FURPS+ analysis](https://github.com/guevaraam-wq/bookwyrm/wiki/Requirements%28FURPS-%29) (wiki `d42c851`) supplies examples from the base application. The IDs below apply to UC-04. Test names link the acceptance claims to the committed [connector regression module](../bookwyrm/tests/views/admin/test_connectors.py) at `19d04e0eb`.

| ID and driver | Acceptance criterion | Evidence |
|---|---|---|
| BC-F01 Functionality | Activate or deactivate only selected saved rows and apply the specified reason. Later connector search sees committed eligibility changes. | `test_bulk_activate`, `test_bulk_deactivate`, `test_bulk_form_and_csrf` |
| BC-U01 Usability | Show labeled checkboxes, explicit action buttons, current state text, and feedback. Support keyboard submission with JavaScript disabled. | `test_bulk_form_and_csrf`, template source, and the historical Chrome report at `57d179c37`. Screen-reader testing is still open. |
| BC-R01 Reliability | Reject invalid and stale selections and roll back the full batch on write failure. Preserve surviving selections on stale input. | `test_bulk_invalid_input`, `test_bulk_rolls_back_on_failure`, `test_bulk_stale_selection_keeps_remaining_checkboxes_checked` |
| BC-P01 Performance constraint | Bound work by rejecting more than 500 raw submitted IDs before deduplication and transaction writes. | `BulkConnectorForm.clean_connector_ids()`, `test_bulk_invalid_input`. This is a size constraint. |
| BC-S01 Supportability | Preserve existing authorized single-connector pages and POST forms. Reuse existing model transitions and schema. | Single-action and policy tests plus `test_bulk_form_and_csrf`. Section 9 identifies the priority assertion and update placeholder limitations. |
| BC-X01 Access constraint | Require authentication, the instance-settings permission, CSRF, and a mutation POST. | `test_bulk_form_and_csrf`, `test_bulk_post_requires_instance_settings_permission`, `test_single_connector_mutation_routes_require_permission_and_post`, `test_single_connector_mutation_routes_enforce_csrf` |

## 3. Logical View

### Domain model

The revised model builds on `docs/domain-model.md` at `bd6086d25` and the [domain-model analysis](https://github.com/guevaraam-wq/bookwyrm/wiki/SSDs-and-Operation-Contracts) at wiki revision `579c09f`. It uses the code names for the concepts shown. A reader is a `User`. `ShelfBook` links a shelf and an edition. `ReadThrough` records reading dates and active status for a user and edition. `Review` belongs to a user and references an edition. An `ImportJob` belongs to a user and contains `ImportItem` records. An item can exist before it resolves to a book. The model includes the direct nullable source relation from `Book` to `Connector`.

A saved `Connector` represents configuration and state for a book-data source. Its `connector_file` identifies the provider implementation. Its `active` flag controls eligibility in the connector search path, while `deactivation_reason` records the reason for its inactive state and `priority` controls selection order. Optional providers displayed before creation have no saved connector row. Sources at `19d04e0eb` are [book.py](../bookwyrm/models/book.py), [shelf.py](../bookwyrm/models/shelf.py), [readthrough.py](../bookwyrm/models/readthrough.py), [status.py](../bookwyrm/models/status.py), [import_job.py](../bookwyrm/models/import_job.py), [notification.py](../bookwyrm/models/notification.py), and [connector.py](../bookwyrm/models/connector.py).

![Reconciled domain model](sad-diagrams/domain-model.svg)

### Design classes and collaboration

`BulkConnectorForm` is a Django form defined alongside `ConnectorSettings` in [the admin view module](../bookwyrm/views/admin/connectors.py). Its field cleaners validate the action and IDs. The settings view coordinates the operation through Django's `transaction` module and the saved `Connector` model. At search time, the [connector_manager module](../bookwyrm/connectors/connector_manager.py) reads eligible configurations and loads provider implementations. For example, the [Open Library provider](../bookwyrm/connectors/openlibrary.py) defines its own class named `Connector`, which extends `AbstractConnector`. The diagram qualifies that provider name to distinguish it from the saved model.

![Bulk connector design classes and module dependencies](sad-diagrams/bulk-design-classes.svg)

The [earlier interaction diagrams](https://github.com/guevaraam-wq/bookwyrm/wiki/Logical-Architecture) for finishing a book and importing reading history remain historical examples (wiki `b2e4227`, repository `7e4152d2e`). The feature interactions below trace the submitted implementation. `ConnectorSettings.post()` validates the form, evaluates a row-locking query ordered by primary key inside `transaction.atomic()`, and checks that the returned row count matches the distinct IDs. Each activation or deactivation uses the model method. The success message is prepared after the atomic block. The log callback runs after commit.

![Internal bulk connector interaction](sad-diagrams/bulk-interaction.svg)

A later call to `connector_manager.search()` uses `get_connectors()` to read active configurations in priority order. That function excludes BookWyrm sources when federation is disabled. Search loads provider classes, checks candidate search URLs, and invokes provider requests through `async_connector_search()`. The bulk request itself stops after saving state and redirecting. This activation rule is scoped to the connector search path shown below. See [connector_manager.py](../bookwyrm/connectors/connector_manager.py) and [abstract_connector.py](../bookwyrm/connectors/abstract_connector.py) at `19d04e0eb`.

![Later connector search reads the committed activation state](sad-diagrams/search-interaction.svg)

## 4. Architectural View

The logical architecture retains the layers from the feature diagram at `e8ef36216` and adds explicit form validation and later connector search. The linked source remains [docs/logical-architecture.md](logical-architecture.md). The model writes and later provider lookups are separate interactions.

![Logical architecture with the bulk connector path highlighted](sad-diagrams/logical-architecture.svg)

| Responsibility | Components and interaction |
|---|---|
| Presentation | `bookwyrm/templates/settings/connectors/connectors.html` renders the bulk form and feedback. The `connector.html` and `update.html` row templates attach checkboxes to the shared form through HTML form ownership. Each row keeps its individual forms. |
| Application | `bookwyrm/urls.py` routes the request to `ConnectorSettings`. Django middleware and view decorators enforce access checks, and `BulkConnectorForm` validates the request. The view coordinates the batch and renders feedback or redirects. |
| Domain | `bookwyrm/models/connector.py` owns activation state and deactivation reason. `activate()` and `deactivate()` implement the two state changes for both individual and bulk actions. |
| Persistence | Django's ORM applies the ordered row locks and writes within one PostgreSQL transaction. A later connector search reads the committed flags through the ORM. |
| Infrastructure | The reference Compose setup serves Django through Gunicorn behind nginx and Anubis on the main application routes. It provides PostgreSQL, Redis for activity and the task broker, and Celery workers and scheduling. The bulk mutation runs in the web service. Later connector searches can reach remote providers. |

The deployment description follows [docker-compose.yml](../docker-compose.yml), [nginx/locations](../nginx/locations), and [gunicorn.conf.py](../gunicorn.conf.py) at `19d04e0eb`. Compose defines a reference topology. This document uses it to explain dependencies and request paths.

## 5. GRASP Analysis

GRASP describes how responsibilities are assigned. The earlier [A3 analysis](https://github.com/guevaraam-wq/bookwyrm/wiki/Logical-Architecture#grasp-findings) (wiki `b2e4227`) identified `Shelf.deletable` as Information Expert and `Importer.create_item()` as Creator. The shelf knows whether it is editable and has entries. The importer already has the job and row data needed to construct an import item. A3 also identified a cohesion concern in `ReadingStatus.post()`, which handles shelf changes, reading records, and optional posting. See [shelf.py](../bookwyrm/models/shelf.py), [importer.py](../bookwyrm/importers/importer.py), and [reading.py](../bookwyrm/views/reading.py).

| Principle | Application in the bulk feature |
|---|---|
| Controller | `ConnectorSettings.post()` receives the operation, calls validation, manages the transaction, and returns feedback. The templates collect the selection and display its outcome. |
| Information Expert | `Connector` owns the activation flag and deactivation reason. Both admin paths reuse its transition methods so the field updates remain consistent. |
| High Cohesion | `BulkConnectorForm` handles input rules, the view coordinates the request, and the model saves the state change. Search has its own eligibility and provider responsibilities. |
| Low Coupling | The feature uses the existing named route, model methods, and active-row query. The view knows the model and the ORM and does not need to know provider request details. |

The view still owns transaction and selection-query policy. A second client that needs the same batch behavior would need a shared operation or would risk duplicating that policy. The current design has one caller and a small action set. Reusing model saves preserves transition semantics at the cost of a write per selected row. Locks are held through the transaction. The 500-ID bound limits batch size. The course record reports a local timing, with no concurrent-admin or production measurements. See [the implementation](../bookwyrm/views/admin/connectors.py) and [the design discussion](DESIGN.md#architecture-decision-record) at `19d04e0eb`.

Two earlier refactors belong to other revisions. Assignment 8 delegated the import allowance calculation to `Importer.get_import_limit()` on coursework `main` ([commit `0c6f586c7`](https://github.com/guevaraam-wq/bookwyrm/commit/0c6f586c7)). A7 put Redis trimming in `RedisStore._trim_store()` on `assignment/a7-automated-testing` ([commit `ef8ce9a3e`](https://github.com/guevaraam-wq/bookwyrm/commit/ef8ce9a3e)). The bulk feature applies its own responsibilities to connector administration.

## 6. Design Patterns

### Patterns identified in BookWyrm

The [Assignment 8 analysis](https://github.com/guevaraam-wq/bookwyrm/wiki/%23-Design-Patterns-%E2%80%94-Assignment-8) (wiki `0c87a7d`) identifies three patterns in existing application code. The [diagram manifest](sad-diagrams/README.md) links the historical class sketches at `fee2f5e5a`.

| Pattern | Code example and role |
|---|---|
| Template Method | `Importer.create_job()` defines the CSV import workflow, including reading rows, creating a job, applying limits, and creating items. Service subclasses provide source details through values such as column mappings used by the workflow. See [importer.py](../bookwyrm/importers/importer.py) and [goodreads_import.py](../bookwyrm/importers/goodreads_import.py). |
| Observer | Django sends `post_save` for a saved `Favorite`. The registered `notify_on_fav()` receiver calls the notification model with the user and status context. See [notification.py](../bookwyrm/models/notification.py). |
| Adapter | Provider code translates provider-specific responses into the shared `SearchResult` representation. The Open Library `Connector.parse_search_data()` produces these results behind the connectors' common interface. Bulk administration changes provider eligibility while preserving this interface. See [openlibrary.py](../bookwyrm/connectors/openlibrary.py) and [abstract_connector.py](../bookwyrm/connectors/abstract_connector.py). |

### Assignment 8 Factory Method

Factory Method was implemented on coursework `main` in [commit `5880833d3`](https://github.com/guevaraam-wq/bookwyrm/commit/5880833d3) and is inherited by the A7 branch. The commit added [importer_factory.py](https://github.com/guevaraam-wq/bookwyrm/blob/5880833d3/bookwyrm/importers/importer_factory.py), integrated it into the import view, and added [factory tests](https://github.com/guevaraam-wq/bookwyrm/blob/5880833d3/bookwyrm/tests/importers/test_importer_factory.py).

`ImporterCreator` declares `create_importer()`. Seven concrete creators provide the corresponding product. `ServiceImporterCreator` selects a creator for BookWyrm, Calibre, Goodreads, LibraryThing, OpenLibrary, OpenReads, or Storygraph, with Goodreads as the fallback for missing or unknown input. The factory tests cover all seven mappings and both fallback cases.

| Construction option | Trade-off |
|---|---|
| Direct selection in the view | A reader can trace the conditions and constructors in one place. Each new source adds branching to the request handler. |
| One registry of importer classes or callables | Centralizes source selection with fewer classes. Source-specific setup would live in a callable or in the registry's construction logic. |
| Factory Method used in A8 | Gives each source a construction method and keeps concrete constructor choices out of the view. The current creators are small, so the additional classes and registry add navigation and maintenance work. |

The Factory Method implementation is absent from the final bulk connector baseline `19d04e0eb`. The [import view on that revision](../bookwyrm/views/imports/import_data.py) selects importers directly. The separate [connector manager](../bookwyrm/connectors/connector_manager.py) dynamically loads provider connectors from saved configurations during search. Bulk administration uses existing model transition methods.

## 7. Security Analysis

### Misuse cases, trust boundaries, and OWASP

The [A5 security analysis](https://github.com/guevaraam-wq/bookwyrm/wiki/Security-Analysis) (wiki `3baef47`) modeled account impersonation or session abuse, tampering with another reader's review, and import overload. The updated misuse diagram retains those concerns and adds unauthorized or excessive connector mutations. The originals remain available at [security-misuse-cases.puml](https://github.com/guevaraam-wq/bookwyrm/blob/f2423afb3/docs/security-misuse-cases.puml) and [security-trust-boundaries.puml](https://github.com/guevaraam-wq/bookwyrm/blob/644d3f7c3/docs/security-trust-boundaries.puml).

![Existing and bulk connector misuse cases](sad-diagrams/security-misuse.svg)

The reference deployment crosses from the browser through ingress into Django, and from the web process to PostgreSQL. Redis and workers support separate workflows. A later connector search crosses to providers or peers. The bulk POST itself has no provider request or task dispatch. The operation expands the behavior accepted at the existing `settings-connectors` URL by adding a state-changing POST. It protects existing assets, including the connector configuration and the availability of search sources. It creates no model, stored asset, credential, URL pattern, or external destination. The operational log adds an event containing actor ID, action, and count. See [admin view](../bookwyrm/views/admin/connectors.py), [settings](../bookwyrm/settings.py), [routes](../bookwyrm/urls.py), and [Compose](../docker-compose.yml) at `19d04e0eb`.

![Reference trust boundaries and the bulk write path](sad-diagrams/security-boundaries.svg)

A5 used [OWASP Top 10:2021](https://owasp.org/Top10/2021/). Its examples link account impersonation to A07 Identification and Authentication Failures, review tampering to A01 Broken Access Control, and import resource abuse to A04 Insecure Design. It also discussed a historical [server-side request forgery advisory](https://github.com/bookwyrm-social/bookwyrm/security/advisories/GHSA-5m7g-66h6-5cvq) under A10, and considered the [historical tabnabbing advisory](https://github.com/bookwyrm-social/bookwyrm/security/advisories/GHSA-xq42-mq5w-m24x) under A04 as a proposed mapping. For bulk management, permission and method enforcement address A01 and bounded batch design addresses the A04 concern. Supply-chain matches below are relevant to A06 Vulnerable and Outdated Components.

### STRIDE for bulk connector management

| Category | Threat and control on the feature baseline |
|---|---|
| Spoofing | A requester may impersonate an administrator or try to make a signed-in browser submit the action. Django session authentication and CSRF validation gate the authenticated POST. A stolen valid session remains a risk. |
| Tampering | A request may contain unauthorized inputs or stale IDs. The form accepts exactly one action, checks positive integer IDs in range, and deduplicates them. The ORM queries only selected IDs. Ordered row locks and whole-selection validation precede writes. A write exception rolls back the batch. |
| Repudiation | An administrator may dispute a change. `transaction.on_commit()` schedules a log with actor ID, action, and distinct count after a successful commit. It omits per-connector details and depends on deployment log retention. |
| Information disclosure | Unprivileged readers should not inspect settings or mutation results. The view requires instance-settings permission. Bulk input and logging exclude connector credentials, and feedback reports the processed count or a selection error. |
| Denial of service | Large submissions or overlapping writes can consume resources. The form rejects more than 500 raw IDs before deduplication and the mutation query. Stable primary-key lock order helps overlapping batches acquire locks consistently. Per-row saves and lock duration remain costs. |
| Elevation of privilege | An ordinary signed-in user may try the bulk action or one of the five legacy handlers. The settings view and legacy handlers enforce `bookwyrm.edit_instance_settings`. The bulk GET only renders the list. The legacy handlers use `require_POST` and share Django CSRF middleware. |

The bulk controls are implemented in [connectors.py](../bookwyrm/views/admin/connectors.py) at `ad6140fa5`, `03832dc99`, and `0fa40c11c`. The regression evidence for BC-R01, BC-P01, and BC-X01 is mapped in [Section 9](#9-testing).

### Historical A5 login control and supply chain

The coursework `main` branch introduced a failed-login throttle in [`056ab0d74`](https://github.com/guevaraam-wq/bookwyrm/commit/056ab0d74), inherited by the A7 branch. It counts failures by `REMOTE_ADDR` in Django's cache over five minutes, returns HTTP 429 after five failures, and clears the counter after successful authentication. A5 reports 15 login tests passing without a standalone transcript located in the audit. This course-specific control is absent from the bulk baseline.

The historical [directory SBOM](https://github.com/guevaraam-wq/bookwyrm/blob/236aabee3/docs/sbom.json) and [development-image SBOM](https://github.com/guevaraam-wq/bookwyrm/blob/236aabee3/docs/sbom-docker.json), both committed at `236aabee3` on coursework `main`, use CycloneDX 1.7. Syft 1.56.0 generated them on November 3, 2026. They contain 17 and 4,239 component records, respectively. The preserved local, untracked `docs/vulnerability-scan.json` records a Grype 0.121.1 scan for the same historical development image digest, `sha256:c1cd07516e5bcedafad17e4d49210aacf07dd6416f924f7a8468cfbeec1dcd02`. The JSON has 185 match records with available fixes, including 20 critical and 77 high.

The image is a dated snapshot. The bulk revision's [dependency pins](../pyproject.toml) describe intended dependencies, including Django 5.2.17. A refreshed inventory and scan of the built image would establish its current package state. Neither the historical match count nor the selected aiohttp advisory discussed in A5 establishes reachability through BookWyrm or this feature. See the [historical supply-chain write-up](https://github.com/guevaraam-wq/bookwyrm/wiki/Security-Analysis).

## 8. Global and Cultural Impact

### Who actually uses it

BookWyrm's users include readers and the administrators and moderators who run their communities. The [public instance directory](https://joinbookwyrm.com/instances/) includes a community welcoming readers of Swedish and a general-interest instance describing itself as Australian. These listings establish real deployments and community focus. They provide no representative user counts, demographics, or geographic distribution. The [project documentation](https://docs.joinbookwyrm.com/) explains how ActivityPub connects independently administered instances. It also documents translation and instance operation.

The submission revision contains 49 tracked `django.po` catalogs and corresponding compiled `django.mo` files. The [Crowdin configuration](../crowdin.yml) and translation commits `74fa4665b` (Galician), `456c63a84` (French), and `dfb0c7210` (Bengali, India) show multilingual development. Upstream [release history](https://github.com/bookwyrm-social/bookwyrm/releases) credits contributors for translations, accessibility, and regional catalog integration, including peppercoffee's Swedish Libris contribution. These artifacts show collaboration across languages and interests. Git author names and catalog names cannot establish where contributors or readers live. Regional source support is visible in [Finna](../bookwyrm/connectors/finna.py) and [Libris](../bookwyrm/connectors/libris.py). [Compose](../docker-compose.yml) describes a reference deployment that operators can run independently.

### What it assumes about users

| Architectural assumption | Location and effect | Difficulty and cost of changing it |
|---|---|---|
| Interface language is chosen from configured locales, and user-facing text is translatable. | The presentation and request layers use `LANGUAGES`, `LANGUAGE_CODE`, locale middleware, the language cookie, and template language markup. See [settings.py](../bookwyrm/settings.py), [layout.html](../bookwyrm/templates/layout.html), and [crowdin.yml](../crowdin.yml). | Adding a supported locale requires translation, compilation, and per-language review. Layouts that need right-to-left treatment also require visual and assistive-technology checks. The ongoing cost is maintaining translations as strings change. |
| People interact through an instance account or a federated actor, and administrators act under local permission rules. | The identity and application layers model usernames, local names, email, and remote IDs. The admin feature uses the instance-settings permission. See [user.py](../bookwyrm/models/user.py), [initdb.py](../bookwyrm/management/commands/initdb.py), and [connectors.py](../bookwyrm/views/admin/connectors.py). | An additional login method would affect authentication and recovery. Changing the identity model across instances would also affect existing actor URLs, database records, and federation compatibility. That would require migration and interoperability work. |
| Book discovery depends on indexed local records and whichever remote catalogs the operator enables. | The search layer uses [book_search.py](../bookwyrm/book_search.py), and [connector_manager.py](../bookwyrm/connectors/connector_manager.py) selects active providers and applies federation policy. [Finna](../bookwyrm/connectors/finna.py) and [Libris](../bookwyrm/connectors/libris.py) show regional integrations. | Adding a catalog requires an adapter, mapping tests, and maintenance as the provider changes. Improving multilingual matching may also require changes to indexes and ranking and a multilingual regression dataset. |
| A community has an operator able to provision and maintain a multi-service deployment. | Infrastructure includes PostgreSQL, Redis, Celery, and ingress in [docker-compose.yml](../docker-compose.yml). [.env.example](../.env.example) and [settings.py](../bookwyrm/settings.py) describe domain and email configuration. | A simpler installation can package and document these dependencies. Replacing them would touch persistence, background work, caching, backups, and deployment support, with substantially higher migration and maintenance costs. |

### Who it serves badly

Readers importing particular non-English editions can encounter incomplete matching even when the UI is translated. In [issue #3795](https://github.com/bookwyrm-social/bookwyrm/issues/3795), a user reported that specific Italian editions returned no import match or best guess and supplied titles and ISBNs. A maintainer suggested indexing might contribute and pointed to another change to test. The evidence supports a specific reported difficulty, with its root cause and reproduction on the submission revision still unverified. [ImportJob matching](../bookwyrm/models/import_job.py) and [book_search.py](../bookwyrm/book_search.py) are the relevant code paths. The [official adding-books guide](https://github.com/bookwyrm-social/documentation/blob/main/content/using_bookwyrm/adding-books.md) also describes uneven source coverage. The review checked issue and release records for translation, right-to-left text, accessibility, and regional searches. Release notes document a past screen-reader star-rating fix, which is separate from the connector workflow. [Upstream releases](https://github.com/bookwyrm-social/bookwyrm/releases)

### Legal and regulatory reach

| Instrument | Applicability to assess |
|---|---|
| GDPR | Article 3 applies to processing in the context of an EU establishment, and can cover a non-EU operator offering services to people in the EU or monitoring their behavior there. An operator must evaluate its own service and processing role. Accounts, review activity, and actor IDs in administrative logs can involve personal data. Where applicable, the operator must consider purpose, lawful basis, retention, user rights, and disclosures to federated peers. The code does not identify whether an individual deployment meets the territorial tests. [GDPR Articles 3, 5, 6, and 12–22](https://eur-lex.europa.eu/eli/reg/2016/679/) |
| Accessibility | WCAG 2.2 AA provides a technical target for keyboard use, names and states, and status feedback. Any binding obligation depends on jurisdiction, operator, and covered service. The EU Web Accessibility Directive concerns public-sector websites and apps. The European Accessibility Act covers specified products and services, such as e-commerce, under national implementation and applicable exceptions. A community reading instance is not automatically an e-commerce service. Where required, check the applicable EN 301 549 version or other adopted standards separately. [WCAG 2.2](https://www.w3.org/TR/WCAG22/) · [Directive 2016/2102](https://eur-lex.europa.eu/eli/dir/2016/2102/oj/eng) · [Directive 2019/882](https://eur-lex.europa.eu/eli/dir/2019/882/oj/eng/pdf) |
| EU Cyber Resilience Act | Applicability depends on a product with digital elements being made available on the EU market and the role of the entity involved. Article 2(3) excludes qualifying free and open-source software supplied outside commercial activity, and Article 24 provides separate duties for qualifying stewards. Public source access alone cannot establish that the license meets the Act's definition or that an entity is a steward. A vendor supplying a product or related service must assess its own activity. The course fork establishes no commercial placement or steward role. [Regulation (EU) 2024/2847, Articles 2, 3 and 24](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A32024R2847) |
| Anti-Capitalist Software License v1.4 | The project license requires preservation of the copyright and permission notices and restricts eligible users and organizations, including ownership conditions and exclusions for law enforcement and military organizations. An operator or distributor should check those conditions for its intended use. The license is a distinct question from regulatory compliance. [LICENSE.md](../LICENSE.md) |

### Our feature

Administrators who maintain many connectors can change a selection in one submission. Readers and users without instance-settings permission cannot use the controls. Readers may indirectly experience changes in search coverage if an administrator changes which providers are active. The operation does not add a regional provider or change matching quality.

Native labeled controls, visible status, and translated and pluralized strings support the intended workflow. The baseline has no catalog match for the new “Activate selected” string, so the translation hooks alone do not establish translated coverage. A single batch can save repeated page round trips, which may help on slower connections. No throttled-network measurements were recorded, and the redirected page still reloads. The [course verification record](FINAL_PROJECT_WIKI_DRAFT.md#live-browser-verification) reports Chrome pointer and keyboard checks with JavaScript disabled in the keyboard run, plus inspection of checkbox names in the accessibility tree. Actual screen-reader announcements, right-to-left rendering, and completed translations remain unverified.

### One thing worth fixing

Verify and improve how bulk success and error feedback is announced to screen-reader users. The evidence gap is specific to the connector form. Begin by submitting a successful and a stale selection with VoiceOver or NVDA and checking the resulting focus and announcement. If the feedback is missed, revise the server-rendered feedback markup in [connectors.html](../bookwyrm/templates/settings/connectors/connectors.html) so the action result is perceivable after the full-page response. Keep the existing server-rendered workflow and translation hooks. The expected implementation is a small template change with a rendering regression check. Maintenance consists of repeating the manual checks when this page or the shared message layout changes.

## 9. Testing

### Assignment 7 characterization and TDD

Assignment 7 is on [`assignment/a7-automated-testing` at `892bf7502`](https://github.com/guevaraam-wq/bookwyrm/tree/892bf7502). Characterization work at `088310410` documented existing import authorization and missing-job or retry boundaries, login behavior, and Redis operations such as deferring pipeline execution. This established a pre-fix baseline before changing Redis behavior. See the [characterization record](https://github.com/guevaraam-wq/bookwyrm/blob/892bf7502/docs/a7-characterization.md).

| Step | Evidence and change |
|---|---|
| [Red `0e41c9d42`](https://github.com/guevaraam-wq/bookwyrm/commit/0e41c9d42) | The Redis removal range used an inclusive end rank of `-N`, so trimming also removed the Nth item counted from the high-score end and kept at most N−1 items. Stateful fakeredis cases exposed it across single, bulk, and population paths. The saved focused output records 13 failures and 9 passes with production code unchanged. |
| [Green `06c199bc2`](https://github.com/guevaraam-wq/bookwyrm/commit/06c199bc2) | Changed the removal endpoint to `-N-1` in all three paths. The focused run reports 22 passes. The complete run reports 1,395 passes and one expected failure. |
| [Refactor `ef8ce9a3e`](https://github.com/guevaraam-wq/bookwyrm/commit/ef8ce9a3e) | Centralized trimming in `RedisStore._trim_store()` without changing the tests from Green. The saved final suite records **1,395 passes and one expected failure**. |

The [verified baseline XML](https://github.com/guevaraam-wq/bookwyrm/blob/088310410/docs/a7-baseline-verified.xml) reports **87.45%** statement coverage (12,921 of 14,776), and the [final XML](https://github.com/guevaraam-wq/bookwyrm/blob/ef8ce9a3e/docs/a7-final-coverage.xml) reports **87.55%** (12,938 of 14,778). The increase is **0.10 percentage points**. The [baseline log](https://github.com/guevaraam-wq/bookwyrm/blob/088310410/docs/a7-baseline-sequential-tests.txt) reports 1,377 passes and one expected failure. The [final log](https://github.com/guevaraam-wq/bookwyrm/blob/ef8ce9a3e/docs/a7-refactor-full-tests.txt) reports 41 warnings. The [coverage notes](https://github.com/guevaraam-wq/bookwyrm/blob/892bf7502/docs/a7-coverage-notes.md) document the 20 included test helpers or package files, the absence of branch coverage, and the sequential baseline versus three-worker final run. The earlier 87.34% snapshot is separate from this comparison.

The Red run exposed a problem that the earlier command mock missed because it encoded the same rank mistake. Checking actual retained elements made the expected behavior visible. The emulator fixed the scope of the regression, while live Redis behavior remains a separate concern. The A7 fix and coverage values apply to the assignment branch. The final bulk feature branch still uses the older trim endpoint.

### Bulk connector regression and acceptance evidence

The [connector test module](../bookwyrm/tests/views/admin/test_connectors.py) at `19d04e0eb` defines 16 methods, including legacy coverage and one placeholder. The identifiers below refer to [Section 2](#2-use-case-view). RequestFactory tests isolate view behavior. Django test-client cases use the real routes, with explicit enforcement for CSRF cases.

| Method | Acceptance evidence |
|---|---|
| `test_connector_get` | BC-U01 · Settings renders as valid HTML and returns 200. |
| `test_deactivate_connector` | BC-S01 · Existing single deactivate path persists inactive state. |
| `test_activate_connector` | BC-S01 · Existing single activate path persists active state. |
| `test_set_connector_priority` | BC-S01 · Exercises the priority handler. Its `assertTrue` checks truthiness, so it cannot establish equality to 99. |
| `test_update_connector` | BC-S01 · Empty placeholder with no behavioral assertion. |
| `test_create_connector` | BC-S01 · Existing single creation path creates a Finna connector. |
| `test_create_libris_connector` | BC-S01 · Existing single creation path creates a Libris connector. |
| `test_bulk_activate` | BC-F01 · Both connector types activate, reasons clear, repeated IDs are accepted, and unrelated fields are preserved. |
| `test_bulk_deactivate` | BC-F01 · Selected rows receive the manual reason, while the control row and priority are preserved. |
| `test_bulk_invalid_input` | BC-R01, BC-P01 · Malformed, repeated, stale, empty, or oversized submissions return 400 with no writes. |
| `test_bulk_rolls_back_on_failure` | BC-R01 · A simulated second write failure rolls back the first write. |
| `test_bulk_form_and_csrf` | BC-F01, BC-U01, BC-S01, BC-X01 · Real URL, rendered controls and status, read-only GET, missing token rejection, both action redirects, and updated search eligibility. |
| `test_bulk_stale_selection_keeps_remaining_checkboxes_checked` | BC-R01, BC-U01 · A stale batch returns 400, preserves existing states, and retains a surviving update-section choice in a fixture. |
| `test_bulk_post_requires_instance_settings_permission` | BC-X01 · Anonymous redirect and forbidden response for a signed-in user without permission. |
| `test_single_connector_mutation_routes_require_permission_and_post` | BC-S01, BC-X01 · All five legacy routes reject unauthorized access and authenticated GET mutations. |
| `test_single_connector_mutation_routes_enforce_csrf` | BC-S01, BC-X01 · Missing CSRF is rejected across five routes. An authorized, token-bearing deactivate request succeeds. |

The [Phase 3 validation record](FINAL_PROJECT_WIKI_DRAFT.md#validation-results) at `57d179c37` reports **16 focused passes** and **1,439 suite passes, one expected failure, and 39 warnings**. The audit located the summary and committed test code. A raw feature run transcript was not located. The run used Django **5.2.16**, while [pyproject.toml](../pyproject.toml) pins **5.2.17**. The recorded dry run resolved that pin without executing tests on it. The browser evidence in Section 8 is also historical. No suite was rerun while preparing this SAD.

Remaining verification includes a run at the pin with raw logs, concurrent-admin lock behavior, production latency, direct assertions on emitted log content, the empty legacy update test and weak priority assertion, localized layouts, manual screen-reader feedback, and throttled-network behavior. The rollback test verifies failure recovery in its fixture. It cannot establish production contention behavior.


## 10. Activity and State Diagrams

These four diagrams were created for this SAD from revision `19d04e0eb`. The original Week 12 submissions were unavailable. The [diagram manifest](sad-diagrams/README.md) lists the regenerable sources and renders.

### Bulk connector management activity

This diagram starts at the POST and shows CSRF, session and permission checks, form validation, row selection and locking, and the success or failure response. It follows [ConnectorSettings.post()](../bookwyrm/views/admin/connectors.py) and the [middleware configuration](../bookwyrm/settings.py). The view registers the callback inside the atomic block. Django runs it after a successful commit. A simulated write failure is covered by `test_bulk_rolls_back_on_failure`.

![Bulk connector activity](sad-diagrams/bulk-activity.svg)

### Connector activation state

The states correspond to the Boolean `active` field in [Connector](../bookwyrm/models/connector.py). Both bulk actions can be applied to a row already in its requested state. They still set or clear `deactivation_reason`. The diagram covers manual admin transitions. Other callers can supply another deactivation reason.

![Connector activation state](sad-diagrams/connector-state.svg)

### Reading-history import activity

The activity covers the request through job scheduling. [Import.post()](../bookwyrm/views/imports/import_data.py) chooses the importer directly, validates the form and options, invokes [Importer.create_job()](../bookwyrm/importers/importer.py), and handles the listed input exceptions. The importer can complete a job early when its enforced allowance is exhausted. The view still calls [ImportJob.start_job()](../bookwyrm/models/import_job.py), which queues the task and stores its ID before redirecting. The worker's per-item matching is outside this diagram.

![CSV import request activity](sad-diagrams/reading-import-activity.svg)

### ReadThrough state

The states represent the persisted `is_active` flag of one [ReadThrough](../bookwyrm/models/readthrough.py). `save()` forces the flag false if either a finish date or a stopped date is present. [`update_readthrough_on_shelve()`](../bookwyrm/views/reading.py) first deactivates existing active records. Starting again through that helper's reading-shelf path creates a new record. Clearing dates does not itself reactivate an existing record. These are object states, distinct from a reader's shelf categories.

![ReadThrough active and inactive state](sad-diagrams/readthrough-state.svg)

## 11. Architecture Decision Records

### ADR 001 — Synchronous bulk updates through existing model methods

| Field | Record |
|---|---|
| Status | Implemented in the course feature at `19d04e0eb`. |
| Decision date | November 22, 2026. The initial design commit [`ea6d185d1`](https://github.com/guevaraam-wq/bookwyrm/commit/ea6d185d1) records the decision. |
| Context | Instance administrators need a single outcome for a saved selection. Existing `Connector` methods define the activation flag and reason semantics and are already used by single-row actions. |
| Decision | Process the action synchronously on the existing settings view. Validate the selection, lock matching rows by ascending primary key in `transaction.atomic()`, require a complete match, and use the existing model methods. Cap the request at 500 raw IDs before deduplication. |
| Alternatives and reasons | The original [design record](DESIGN.md#alternatives) considered a filtered `QuerySet.update()`. It would reduce write round trips, but would bypass model saves and applicable signals, duplicate transition rules, and need its own completeness and rollback strategy. A background job is a retrospective option for future larger batches. It would need job state, delayed feedback, and a new failure and retry policy. The documented feature scope is a synchronous manual action. |
| Positive consequences | The two admin paths share field updates. The whole selection succeeds or rolls back together. Existing schema and provider interfaces are reused. |
| Negative consequences and trade-offs | The transaction holds row locks through the batch and performs a save per selected row. The course design review reports 1.12 seconds and 1,509 total SQL statements for a local 500-row batch, including 500 connector updates. Production and concurrent-admin measurements were unavailable. The size cap bounds one request and does not eliminate contention. Post-commit logging records who, action, and count, without per-row history or a guaranteed durable audit record. |
| Implementation and tests | [`ad6140fa5`](https://github.com/guevaraam-wq/bookwyrm/commit/ad6140fa5), [`0fa40c11c`](https://github.com/guevaraam-wq/bookwyrm/commit/0fa40c11c), [view](../bookwyrm/views/admin/connectors.py), [model](../bookwyrm/models/connector.py), and [regressions](../bookwyrm/tests/views/admin/test_connectors.py) for whole-selection validation, field preservation, and a simulated second-write rollback (BC-F01, BC-R01, BC-P01). The [local measurement summary](FINAL_PROJECT_WIKI_DRAFT.md#most-questionable-implementation-decision) reports the timing. |

### ADR 002 — Consistent authorization and HTTP mutation policy for connector administration

| Field | Record |
|---|---|
| Status | Implemented in the course feature at `19d04e0eb`. |
| Decision date | November 22, 2026. [`03832dc99`](https://github.com/guevaraam-wq/bookwyrm/commit/03832dc99) records and implements the expanded policy. |
| Context | The baseline settings view required an authorized session. Existing mutation functions had separate URL mappings and lacked the corresponding view-level login, permission, and method decorators. Global CSRF middleware addresses request authenticity and does not grant permission. |
| Decision | Require a signed-in session and `bookwyrm.edit_instance_settings` for the settings view and the five existing mutation handlers. Make the existing handlers POST-only and keep Django CSRF checks. Let the settings route use GET for rendering and POST for bulk writes. |
| Alternatives and reasons | Retrospective alternatives are to protect only the bulk handler or to replace all connector routes with a new endpoint. Bulk-only hardening would leave other ways to mutate the same asset outside the shared policy. A replacement endpoint would require URL and form changes without a demonstrated need. The historical record documents the chosen policy and does not record these as contemporaneous proposals. |
| Positive consequences | One permission protects the connector settings and mutations. Existing authorized form field names and URLs remain compatible. Method, session, permission, and CSRF behavior can be checked through the real routes. |
| Negative consequences and trade-offs | Legacy callers using GET, missing authorization, or missing a required CSRF token now fail. Authorization does not capture detailed operator intent. The feature log is an operational summary and cannot reconstruct every connector change. |
| Implementation and tests | [Phase 2 security decision](DESIGN.md#phase-2-security-decisions), [view](../bookwyrm/views/admin/connectors.py), and [route tests](../bookwyrm/tests/views/admin/test_connectors.py). `test_bulk_post_requires_instance_settings_permission`, `test_single_connector_mutation_routes_require_permission_and_post`, and `test_single_connector_mutation_routes_enforce_csrf` support BC-X01. |

## 12. Conclusion

This project showed why a small change in a large codebase starts with tracing existing behavior. The connector checkbox is only the visible part. Its effect runs through URL routing, authorization, form validation, the model's state rules, and a later search query. Keeping the controller, model, and search responsibilities separate made it possible to add bulk management without changing the schema or provider adapters. The assignment's Factory Method example helped distinguish a construction problem from this feature's transaction and access-control problem.

The security review found that protecting the new action alone would leave existing mutation routes under a different policy. Route-level tests made it possible to check login, permission, method, and CSRF behavior. The rollback test gave a concrete check for partial writes. A7 taught a different lesson: a test can assert the expected Redis command while encoding the same off-by-one mistake as production. Checking retained state exposed the actual defect.

AI helped locate references, compare branches, draft the models, and check evidence. The [A7 AI Use Log](https://github.com/guevaraam-wq/bookwyrm/blob/892bf7502/docs/a7-ai-use-log.md) records two runs that interfered by sharing a test database, an unsupported pytest option, and an early claim that missed helper files in the coverage XML. The interrupted runs were discarded, successful verification used a sequential run or isolated worker databases, and the coverage counts were rechecked against the raw XML. The [Part 2 AI Use Log](SAD-AI-USE-LOG.md) documents source checks, diagram corrections, and the distinction between historical output and current implementation. Those checks matter because a plausible description can still place a change on the wrong branch or overstate a test.

Another iteration should first verify the feature on the pinned Django version with saved logs, check the response under overlapping administrator submissions, and test the feedback with a screen reader. Those gaps limit claims about the submitted design. The work demonstrates manual bulk changes and documented regression scenarios. Automated connector recovery, production performance, translated feature coverage, and measured accessibility conformance are outside the evidence available here.
