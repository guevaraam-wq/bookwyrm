# Bulk Connector Management

CSCI 360 architecture design · Phase 1 · Proposed · Baseline `8e3cb8ac7`

## Feature and scope

Instance administrators can select existing book-data connectors and activate or deactivate the selection in one submission from Settings → Connectors. This implements the manual bulk-action portion of [BookWyrm Issue #4061](https://github.com/bookwyrm-social/bookwyrm/issues/4061). The issue also proposes a background job that re-evaluates connector health and automatically changes activation after error or recovery thresholds or elapsed time. It sets no specific thresholds or schedule.

This project excludes automated diagnosis and recovery, counters, schedules, notifications, connector creation or deletion in bulk, bulk priority changes, and federation policy changes. Track this work as related to #4061. Closing the issue would also require resolving its automation scope.

## Acceptance criteria

- An authenticated user with `bookwyrm.edit_instance_settings` can select any combination of existing external and BookWyrm connectors, including existing connectors displayed in the update section. Optional connectors that have yet to be created have no checkbox.
- Each checkbox has a visible, keyboard-accessible label identifying its connector. Two explicit submit buttons identify the desired final state. The workflow works without JavaScript and uses translated UI strings.
- A valid, CSRF-protected POST updates only selected connector records in one transaction. Activation sets `active=True` and clears the reason. Deactivation sets `active=False` with reason `manual`. Apply the chosen operation to every selected row, including rows already in the requested state, to match single-item method semantics.
- Empty selections, invalid actions or identifiers, and missing or ineligible rows cause the entire submission to be rejected with readable feedback. Duplicate identifiers are processed once. An oversized submission is rejected before connector writes.
- A successful submission redirects to the connector page and shows the resulting states. Anonymous requests follow the existing login flow. Authenticated users without the permission receive a forbidden response.
- Single-connector forms continue using their existing URLs and POST fields. Priority, endpoints, credentials, recent health history, and references to books and authors are preserved.

## Baseline behavior

`ConnectorSettings.get()` uses dispatch decorators for authentication and `bookwyrm.edit_instance_settings`. The default permission groups are admin and owner in `bookwyrm/management/commands/initdb.py`. The page divides saved connectors into external and BookWyrm sources, with a placeholder queryset for saved connectors whose defaults need updates. Available connector types such as Finna and Libris are displayed separately until created.

`bookwyrm/urls.py` maps the list to `ConnectorSettings.as_view()` and the individual activate, deactivate, priority, update, and create routes to module-level functions. The row templates submit separate POST forms with CSRF tokens. Single activation and deactivation identify the connector from the URL. Those mutation functions lack the method and permission decorators used on the list view. CSRF middleware is configured globally and does not establish administrative authorization. Existing RequestFactory tests call the view functions directly, so they do not exercise the URL configuration or middleware.

`Connector.activate()` and `Connector.deactivate()` persist just the activation flag and reason through `save(update_fields=...)`. Their admin callers clear the reason on activation and supply `manual` on deactivation. `connector_manager.get_connectors()` reads active connectors in priority order and additionally excludes BookWyrm sources when federation is disabled. The active flag governs that search selection path. Separate connector consumers such as direct remote-object lookup have their own behavior.

## Alternatives

| Approach | Benefits | Costs and consequences |
| --- | --- | --- |
| Call the existing instance methods inside `transaction.atomic()` | Reuses the existing field and reason semantics. Retains the model save path and any applicable signals. Single-item and bulk behavior evolve together. | One write per selected connector, plus the selection query. Locks are held until commit. Bound the batch and verify query cost with a representative selection of hundreds of connectors. |
| Filter by validated IDs and use `QuerySet.update()` | One update statement can set both fields for the whole selection, reducing round trips. | Requires duplicating the state and reason rules. Bypasses model saves and save signals. Missing rows still need an explicit all-or-nothing policy, such as checking the affected count inside a transaction and rolling back on mismatch. |

Recommend the existing model methods. The expected batch sizes fit an administrative request, subject to measurement, and keeping state rules in the model lowers the risk of divergence. Reconsider a model-owned bulk operation if measured latency warrants it and tests establish equivalent behavior.

## Logical architecture and request flow

The [updated logical architecture diagram](logical-architecture.md) builds on the earlier CSCI 360 diagram and marks the bulk connector form, settings controller, transaction, and Connector model within the existing layers.

1. Presentation renders one standalone bulk form on the settings page. Associate checkboxes with that form through the HTML `form` attribute so each row can keep its separate priority, activation, and update forms. Use distinct IDs, labels, translated button text, and accessible feedback. The available-connector partial stays independent.
2. `ConnectorSettings.post()` handles the existing named settings route under the class's login and permission decorators and Django CSRF middleware. A small Django form local to the admin module validates the action and submitted IDs. Use a choice field for the action and explicitly validate repeated ID values as bounded positive integers. Enforce a raw selection limit before deduplication and any database query. Choose the cap against Django's request-field limit and representative instance sizes before implementation.
3. Inside an atomic block, fetch the requested eligible saved rows in primary-key order with row locks on PostgreSQL. Compare the resulting IDs with the normalized selection before writing. Dispatch one approved action to the model methods. Concurrent bulk requests acquire locks in the same order. Overlapping writes follow the order in which row locks are acquired, and subsequent writes may supersede the reported state.
4. Redirect through `settings-connectors` after commit. Show the number of connectors processed, including previously matching rows. Validation errors render translated feedback on the list without writes. Log successful mutations after commit with actor ID, action, and count using existing application logging. Protect operational logs through deployment access controls.

## Existing files and coupling

| File | Planned change |
| --- | --- |
| `bookwyrm/views/admin/connectors.py` | Add the form and POST handler, reuse list context for errors, delegate state changes to Connector, and apply the existing admin permission and POST-only protection to the exposed legacy mutation handlers in a separate security commit within the implementation phase. |
| `bookwyrm/templates/settings/connectors/connectors.html` | Render the standalone bulk form, controls, and feedback. |
| `bookwyrm/templates/settings/connectors/connector.html` | Add a labeled checkbox to ordinary saved rows. |
| `bookwyrm/templates/settings/connectors/update.html` | Add the equivalent checkbox for saved rows that need a settings update. |
| `bookwyrm/tests/views/admin/test_connectors.py` | Extend direct view and test-client coverage for the batch, templates, permission checks, and single-item regressions. |

The existing URL and view export already resolve the class, so adding its POST handler requires no route or export edits. `bookwyrm/models/connector.py` remains the state-change API. `bookwyrm/connectors/connector_manager.py` consumes the persisted flag through its existing query. This keeps the UI coupled to a small form contract and the controller coupled to the Connector API, with no new dependence on search internals or network clients. Add translatable strings at the call sites and follow the project's translation workflow for catalogs.

## GRASP and patterns

- **Controller** assigns the settings use case to `ConnectorSettings`, which coordinates validation, authorization, and the transaction.
- **Information Expert** assigns activation semantics to `Connector`, which owns the state and deactivation reason.
- **High Cohesion / Low Coupling** keeps form parsing in the admin layer, HTTP rendering in templates, and persistence with the model. No separate batch service is needed for a single caller.
- **Patterns** follow Django's model–template–view structure and Post/Redirect/Get for success. The database transaction defines the unit of work. A fixed action whitelist is sufficient for the two commands.

## STRIDE and trust boundaries

The browser crosses into the Django application with a session, CSRF token, action, and selected IDs. Treat all form values as untrusted. Django crosses into the database as the application service account, using ORM queries limited to the authorized and validated selection. Search workers later consume database state and may contact external providers. The bulk request adds no outbound network activity or destination parameters.

| Threat | Control and verification |
| --- | --- |
| Spoofing | Use Django session authentication and enforce CSRF on state-changing requests. Verify the anonymous path and CSRF rejection through the test client. |
| Tampering | Allow only two actions, normalize IDs, validate the full selection, use parameterized ORM operations, and commit all changes together. Preserve unrelated fields. |
| Repudiation | Record actor ID, action, and count after successful commit. This provides operation-level traceability. Per-connector forensic history would require a separate audit design. |
| Information disclosure | Restrict the settings page and POST to the same permission. Use generic validation errors for invalid selections. Keep API keys, endpoint values, raw request bodies, and internal database errors out of feedback and logs. |
| Denial of service | Enforce request and selection bounds, keep transactions short, and lock rows in stable order. Explicit buttons and visible selections help prevent accidental broad deactivation. An authorized administrator can still change search availability by design. |
| Elevation of privilege | Check the actual instance-settings permission on the server. Test unauthorized requests against the bulk endpoint and cover the existing mutation routes in the dedicated hardening commit. |

## Backward compatibility

No migration, dependency, configuration, or API change is required. Existing connector records and associations are retained. Search sees committed changes through its current active-row filter and still respects federation settings. The single-item forms keep their routes, successful authorized behavior, and input fields. The proposed legacy hardening intentionally rejects unauthenticated, unauthorized, or non-POST legacy mutation requests.

## Testing strategy

- **Unit and focused view tests** cover validated action dispatch, empty and malformed inputs, duplicate selections, oversized requests, and model state and reason semantics. Use RequestFactory where direct view behavior is the subject.
- **Integration tests** use Django's client and named routes with real database records. Exercise both actions across connector groups and mixed initial states, verify unselected records and unrelated fields stay intact, and follow successful redirects. Verify that a missing selected row or a simulated write failure leaves all rows unchanged. Use a transaction-aware PostgreSQL test for overlapping batch writes if testing row-lock behavior.
- **Security integration tests** exercise session and permission checks, the method restrictions for legacy endpoints, and CSRF using a client with enforcement enabled. Verify that the connector list GET does not mutate state.
- **Presentation and regression tests** validate rendered HTML with the existing validation helper. Verify form ownership and checkbox labels, absence of controls for uncreated connectors, and correct behavior of single-item forms. Manually exercise keyboard selection and translated labels with JavaScript disabled. Verify active search selection against connector fixtures without live provider calls.
- **Implementation-phase checks** use the existing `./bw-dev` pytest, Ruff, mypy, and template lint workflow. Keep the design, implementation with tests, and legacy hardening with tests in focused commits. Keep the local vulnerability scan out of commits and document its findings separately through the class workflow.

## Architecture Decision Record

**ADR 001 · Proposed**

**Context.** Administrators need to change several connector states in one action. The application already has a permission-gated settings controller and model methods for both transitions.

**Decision.** Add a CSRF-protected POST to the existing settings view. Validate the complete selection, lock its saved rows in a stable order, and invoke the existing Connector methods in one transaction. Keep the manually initiated workflow synchronous.

**Consequences.** The model remains the source of activation semantics, authorization is shared across the settings view's request methods, and the schema stays stable. Batch cost grows with the selection size. Establish an input cap and measure representative batches before releasing. Revisit the decision when measured performance or a future automation feature changes the requirements.

### Phase 2 security decisions

The bulk action uses POST on the existing settings URL as planned. GET still renders the list and cannot apply submitted actions. The form accepts up to 500 submitted IDs before deduplication, leaving room below Django's default request-field limit for the action and CSRF fields. Its integer range follows the existing Connector primary key type.

The separate legacy hardening change covers all five administration mutation routes on this page: activate, deactivate, set priority, update, and create. Each route uses the same login and instance-settings permission as the list, accepts only POST, and continues through the existing global CSRF middleware. The URL patterns and existing authorized form payloads stay compatible.

### Final verification

Self-review added single-action validation, retained valid selections after recoverable errors, and exposed translated status text. The existing URL, transaction boundary, and Connector model methods stayed in place.

Chrome exercised the live settings route using isolated external and BookWyrm fixtures. Both actions passed with pointer input and again with keyboard input and JavaScript disabled. Checks confirmed both state transitions, manual deactivation reasons, the unchanged control connector and priority, and checkbox names in the browser accessibility tree. VoiceOver testing remains pending.

## Contribution rules and sign-off review

I checked the repository's `CONTRIBUTING.md`, `README.md`, `.github/pull_request_template.md`, and BookWyrm's published contribution and style guides.

- **Upstream AI policy.** The contribution guide says, "We do not accept AI-generated code or documentation." The course work therefore stays in my fork, without an upstream PR.
- **Scope and checks.** The style guide asks contributors to "keep the scope of pull requests small and focused on a single topic" and says pull requests "have to pass all the automated checks before they can be merged". I limited the feature to manual connector bulk management and ran the existing test and lint commands.
- **Python tools.** The style guide states, "BookWyrm uses ruff for both code linting" and identifies mypy for static type checking. The repository PR template also requests passing tests and Ruff/mypy checks. Both tools were run using the project's development tooling.
- **Accessible forms and localization.** The style guide says to "Use a <button> element" for POST submissions and requires user-facing messages and templates to follow translation guidance. I used native labeled checkboxes, explicit submit buttons, and translated status and feedback strings.
- **PR description.** The repository PR template asks for the related issue, change type, breaking or configuration changes, documentation impact, and tests. `docs/PR.md` provides a reviewer-facing description without opening an upstream PR.
- **DCO / CLA.** The inspected `CONTRIBUTING.md`, README, PR template, and published contribution/style-guide pages do not state an explicit Developer Certificate of Origin sign-off or Contributor License Agreement requirement. This is a documentation check, not proof that no other project policy exists; no upstream submission is being made.
- **Branch and commits.** The work remains on `feature/bulk-connector-management`, not `main`. The repository guidance reviewed does not specify a mandatory commit-message prefix or sign-off line; commits use short imperative descriptions and separate design, implementation, security, review, and documentation changes.

## References

- [BookWyrm Issue #4061](https://github.com/bookwyrm-social/bookwyrm/issues/4061)
- [BookWyrm contribution guide](https://docs.joinbookwyrm.com/contributing.html)
- [BookWyrm style guide](https://docs.joinbookwyrm.com/style_guide.html)
- [BookWyrm developer environment](https://docs.joinbookwyrm.com/install-dev.html)
- [Repository pull request template](../.github/pull_request_template.md)

This design is for the course fork. The upstream contribution guide states that BookWyrm declines AI-generated code and documentation.
