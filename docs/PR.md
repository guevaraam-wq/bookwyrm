# Bulk connector management

## Description

Administrators reviewing many unresponsive book-data sources have to submit each connector's individual control. This change adds labeled checkboxes and explicit **Activate selected** and **Deactivate selected** buttons to Settings → Connectors. It covers existing external connectors, BookWyrm connectors, and saved connectors shown in the update section. Uncreated optional providers stay outside the selection.

- Related issue: [BookWyrm #4061](https://github.com/bookwyrm-social/bookwyrm/issues/4061)
- Closes: none. The issue also proposes background health-based activation and recovery.
- Artifact: CSCI 360 course fork. BookWyrm's upstream contribution guide declines AI-generated code and documentation.

### Implementation and affected files

| File | Responsibility |
| --- | --- |
| `bookwyrm/views/admin/connectors.py` | Validates the selected IDs and action, applies mutations under a PostgreSQL transaction, and handles feedback and authorization. |
| `bookwyrm/templates/settings/connectors/connectors.html` | Renders the standalone bulk POST form, buttons, and feedback. |
| `bookwyrm/templates/settings/connectors/connector.html` and `update.html` | Render labeled checkboxes associated with the bulk form, alongside the existing row forms. |
| `bookwyrm/tests/views/admin/test_connectors.py` | Covers the view, persistence, templates, real routes, and middleware behavior. |
| `docs/DESIGN.md` | Records the design, ADR, STRIDE analysis, and legacy security scope. |

`ConnectorSettings.post()` handles the existing `settings-connectors` route. The view takes row locks in primary-key order, verifies that every selected record exists, and calls `Connector.activate()` or `Connector.deactivate(reason="manual")` within one atomic block. The form keeps the bulk and individual submissions independent through HTML form ownership. The current search manager consumes the saved flags through its existing active-connector filter.

### Self-review changes

| Improvement | Files | Reason |
| --- | --- | --- |
| Require exactly one action field | Admin view and connector tests | Repeated actions had picked the last value. Rejecting the submission makes the requested final state unambiguous. |
| Retain valid checkmarks after recoverable errors | Admin view, both row templates, and connector tests | If a selected connector disappeared, the entire transaction was rejected and the administrator also lost their remaining selection. Existing rows from a validated ID list now stay checked. An invalid or oversized ID list is discarded. |
| Show translated active or inactive status in text | Both row templates and connector tests | Color and the individual action label were the primary state cues. A visible status in the checkbox label gives sighted and assistive-technology users an explicit state. |

### Security and scope

The bulk view and the existing connector mutation routes require `bookwyrm.edit_instance_settings`. Mutations require POST and pass through Django's CSRF middleware. The server validates one action and up to 500 raw IDs before deduplication. No writes occur when a selected row is missing. Database exceptions roll back the batch, and successful writes log the actor ID, action, and count after commit. The request introduces no outbound provider call. The [design](DESIGN.md) covers trust boundaries and STRIDE.

The project excludes automated health probes, error counters, background jobs, scheduled recovery, notifications, bulk priority or creation, deletion, and federation policy changes.

### Reviewer question and remaining risks

Would maintainers accept synchronous per-connector saves at the 500-item limit? This approach preserves the existing save behavior, model semantics, and any applicable hooks. A filtered `QuerySet.update()` would reduce database round trips but duplicate the reason rules and bypass the model save path. The Phase 2 measurement processed 500 rows in 1.12 seconds on local PostgreSQL with 500 connector updates and 1,509 total SQL statements. Production latency and overlapping administrative operations were not measured. Stable lock ordering reduces contention between overlapping batches, and a later write can still supersede an earlier action.

## What type of Pull Request is this?

- [x] Bug Fix
- [x] Enhancement
- [ ] Plumbing / Internals / Dependencies
- [ ] Refactor

## Does this PR change settings or dependencies, or break something?

- [ ] This PR changes or adds default settings, configuration, or .env values
- [ ] This PR changes or adds dependencies
- [x] This PR introduces other breaking changes

### Details of breaking or configuration changes (if any of above checked)

The security fix rejects non-POST and unauthorized requests to legacy mutation URLs. Existing authorized HTML forms retain their URLs and POST fields. There is no migration, settings change, or new dependency. Connector priorities, URLs, credentials, health history, and existing book and author records are preserved.

## Documentation

- [x] New or amended documentation will be required if this PR is merged
- [ ] I have created a matching pull request in the Documentation repository
- [ ] I intend to create a matching pull request in the Documentation repository after this PR is merged

Course documentation lives in the [design](DESIGN.md) and [wiki draft](FINAL_PROJECT_WIKI_DRAFT.md).

### Reproduction and manual browser checks

1. Use a BookWyrm development instance with test data and an account with instance-settings permission. Include at least one saved external and one saved BookWyrm connector. [Developer environment setup](https://docs.joinbookwyrm.com/install-dev.html)
2. Open **Settings → Connectors**. Check with Tab and Space that the checkbox labels identify the connector and its current state. Use a screen reader to verify the checkbox, status text, and feedback. Repeat with JavaScript disabled.
3. Select connectors in both groups and choose **Deactivate selected**. After the redirect, check the inactive status and manual reason. Verify an unselected connector and its priority. Select the same connectors and choose **Activate selected**. Confirm the active status returns.
4. Submit with no boxes checked and confirm the page shows an error and the states are preserved. If the fixture includes an update-section connector, verify its checkbox and individual controls as well.
5. Verify the individual forms still work for the administrator. Sign in as a regular user and confirm the connector settings page is restricted.

Playwright with Chrome 157.0.8103.79 exercised the live page on the isolated Compose development stack. The pointer workflow passed with JavaScript enabled. The keyboard workflow passed with JavaScript disabled using Tab, Shift+Tab, Space, and Enter. Both runs checked deactivation, reactivation, manual reasons, and an unchanged control connector and priority. Checkbox names and state text were verified in the browser accessibility tree. Manual browser and VoiceOver checks remain pending.

### Tests

- [ ] My changes do not need new tests
- [x] All tests I have added are passing
- [ ] I have written tests but need help to make them pass
- [ ] I have not written tests and need help to write them

| Command | Phase 3 result |
| --- | --- |
| `./bw-dev pytest bookwyrm/tests/views/admin/test_connectors.py --reuse-db` | 16 passed, 0 failed, 1 warning (7.00 seconds). |
| `./bw-dev pytest -n 3` | 1,439 passed, 0 failed, 1 expected failure (`test_partial_date_timezone_fix`), 39 warnings (330.51 seconds). |
| `ruff check bookwyrm celerywyrm` | Passed. |
| `ruff format --check bookwyrm celerywyrm` | Passed, 429 files already formatted. |
| `mypy celerywyrm bookwyrm` | Passed, 788 source files checked. |
| `prettier --check bookwyrm/static/js/*.js` | Passed. |
| `eslint bookwyrm/static --ext .js` | Passed. |
| `stylelint bookwyrm/static/css --config dev-tools/.stylelintrc.js --ignore-path dev-tools/.stylelintignore` | Passed. |
| `git diff --check upstream/main...HEAD` | Passed. |

Formatting, lint, and mypy commands run inside the repository's Compose `dev-tools` service. Pytest uses the local BookWyrm web image with Django 5.2.16. The live browser checks used the same Django version. The checkout pins Django 5.2.17. Inside the development container, `python -m pip --isolated install --dry-run --no-deps --index-url https://pypi.org/simple Django==5.2.17` resolved the pinned wheel. The existing image and dependencies were left in place, and runtime checks were performed on 5.2.16.
