# Final Project: Code Complete

## Feature overview

I implemented the manual bulk-management portion of BookWyrm Issue #4061. Administrators can select existing book-data connectors and activate or deactivate them together through Settings → Connectors. The issue's separate proposals for automated health checks, thresholds, and recovery are outside my course implementation. Bulk priority changes, connector creation, deletion, and federation-policy changes are also excluded. [BookWyrm Issue #4061](https://github.com/bookwyrm-social/bookwyrm/issues/4061)

## Scope and acceptance

The course materials available in this checkout do not include a separate grading rubric. I mapped the project brief to five scope areas. They cover design-first work, focused tests, integration tests, security analysis, and project conventions with clean Git history.

| Scope area | Evidence |
| --- | --- |
| Design first | `docs/DESIGN.md` and its ADR were committed before feature code. |
| Focused tests | Activation, deactivation, reasons, unaffected rows, invalid inputs, and transactional rollback are covered. |
| Integration tests | The Django client renders the form and submits both actions at the real URL. It covers permission checks, CSRF, GET safety, redirects, state changes, and search eligibility. |
| Security analysis | The design records the trust boundaries and STRIDE analysis. A dedicated commit hardens all five existing connector mutation routes. |
| Conventions and Git history | Existing Django views, model methods, templates, and test patterns are reused. The design, feature with tests, route protection, self-review, and course documentation are separate commits. |

| Design acceptance criterion | Verification |
| --- | --- |
| An authorized user can select saved external, BookWyrm, and update-section connectors. Uncreated providers have no checkbox. | The client test renders both ordinary groups and checks that the only bulk inputs belong to their saved fixtures. A separate test renders the update section with a saved connector and verifies its bulk checkbox. |
| Each checkbox has a visible label and two explicit actions are available without JavaScript. UI text is translatable. | The templates use native labeled controls and translated text. Rendered HTML and visible labels are checked automatically. Live Chrome automation verified keyboard interaction with JavaScript disabled and checked accessible checkbox names. Screen-reader interaction remains manual. |
| One valid CSRF-protected POST applies only to the selection and sets the correct state and reason. Rollback is atomic. | Tests exercise both actions, mixed initial states, correct reasons, an unselected row, CSRF enforcement, and rollback after a later write fails. |
| Empty, malformed, oversized, stale, or ambiguous selections cannot mutate data. Duplicate IDs are processed once. | Focused tests cover invalid input and duplicates. The stale-selection client test confirms a 400 response, visible feedback, retained valid checkmarks, and unchanged records. Saved connector rows are eligible. Uncreated providers have no row IDs. |
| Success redirects and shows new states. Unauthorized users cannot mutate. | The client follows both successful redirects, checks text status and search eligibility, and verifies the anonymous login redirect, forbidden response for a signed-in regular user, and read-only GET. |
| Existing single-connector forms keep their routes and payloads. Other connector data and associations are preserved. | Tests exercise existing routes, legacy authorization and method rules, priorities, and credentials. The model methods save only activation state and reason, with no migration or change to relationships. The course browser checklist still includes an individual form check. |

## Architecture and design decisions

The existing settings view is the GRASP Controller. It validates the form, checks authorization through its existing dispatch decorators, and coordinates the transaction. The Connector model is the Information Expert for state and reason. One standalone form owns the bulk controls across both connector groups. Each row retains its individual forms. The handler locks matched rows in primary-key order, verifies that the selection is complete, calls the existing model methods, and redirects back with a processed count. The existing search path reads the committed states. The implementation adds no schema, worker, or dependency.

### Most questionable implementation decision

I chose synchronous per-row model saves inside one transaction. It is the decision I would most expect a maintainer to question because cost grows linearly with the selection and the rows remain locked until commit. A filtered `QuerySet.update()` would reduce round trips. It also bypasses model saves and requires separate code for reason semantics and complete-selection checks. The Phase 2 PostgreSQL measurement took 1.12 seconds for 500 rows and produced 500 connector updates and 1,509 total SQL statements. Production latency and concurrent-admin behavior remain unmeasured.

## Self-review improvements

1. **Reject repeated action fields.** The original form could implicitly choose the last action. I require one action in `bookwyrm/views/admin/connectors.py` and test conflicting and repeated values in `bookwyrm/tests/views/admin/test_connectors.py`.
2. **Preserve valid choices after recoverable errors.** When one selected connector disappears, the entire update is rejected, but the remaining visible selection stays checked. The view, `connector.html`, and `update.html` implement this together. The client regression covers the update-section row.
3. **Show the current state in text.** The same two row templates now show translated Active or Inactive text next to the selector. The client verifies both states after the two bulk actions.

## Project contribution rules followed

I used a design-first workflow, followed the repository's PR template, kept changes focused, used native labeled HTML controls and translated strings, included regression tests, and ran the configured checks. BookWyrm's contribution guide declines AI-generated upstream contributions. This is a course artifact in a local fork. No upstream pull request was opened. The scan remains local and untracked. [Contribution guide](https://docs.joinbookwyrm.com/contributing.html) · [Style guide](https://docs.joinbookwyrm.com/style_guide.html)

## Validation results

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

The lint, formatter, and type commands ran in the Compose `dev-tools` service. Pytest ran in the local web image with Django 5.2.16. The checkout pins Django 5.2.17. A pip dry run in the development container resolved the pinned release from PyPI, with no install or dependency change. Runtime verification used 5.2.16.

## Live browser verification

I ran Playwright with Chrome 157.0.8103.79 against Settings → Connectors in an isolated development instance. Bulk deactivation and reactivation passed with pointer input and again with JavaScript disabled using Tab, Shift+Tab, Space, and Enter. Both runs confirmed state text, manual deactivation reasons, the untouched control connector and priority, and checkbox names in the accessibility tree. VoiceOver was not exercised because the automation process lacked macOS Accessibility permission.

## Manual testing instructions

Manual browser testing has not been completed.

1. In a development instance, sign in as an administrator and open **Settings → Connectors** with existing external and BookWyrm test connectors. [Developer environment setup](https://docs.joinbookwyrm.com/install-dev.html)
2. Use Tab and Space to select rows across both groups. Use a screen reader to confirm that the checkbox announces the connector and state. Repeat with JavaScript disabled.
3. Deactivate the selection and confirm the success feedback, inactive states, and manual reasons. Reactivate the same selection and confirm active states. Check that an unselected connector and its priority are unchanged.
4. Submit with no selection and check the error and unchanged data. If the fixture has a connector in the update section, exercise its selection and individual forms. Verify a regular account cannot access the settings page.

## What I would do differently

I would define the form's error-recovery behavior and explicit status text in the first acceptance criteria. I would also test both actions through the real URL from the start and measure the upper batch limit early enough to inform the transaction decision.

## Commit history

| Commit | Change |
| --- | --- |
| `ea6d185d1` | Document bulk connector management design |
| `ad6140fa5` | Add bulk connector activation controls and tests |
| `03832dc99` | Protect existing connector management actions |
| `0fa40c11c` | Refine bulk connector validation and feedback |
| `51747c69d` | Add final project PR and wiki drafts |
| Submission verification commit | Record live browser and Django pin checks |
