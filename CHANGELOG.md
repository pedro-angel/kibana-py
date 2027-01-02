# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).
User-facing and dev-facing tooling changes get an entry; CI-only plumbing does not —
see [CONTRIBUTING.md § Changelog Policy](CONTRIBUTING.md#changelog-policy).

## [Unreleased]

### Changed

- **Every check of a pull request now runs before its commit is pushed; CI repeats them.** `make dod` records its GO for the commit it checked, the independent review then posts its CLEAR for that exact commit, and only then is it pushed: `scripts/independent-review.sh` does the review's export, hand-over, comment and push, and installs a git pre-push hook (from the `make` targets) that refuses a push to a branch with an open pull request without both. The `Independent review` check also accepts a head that only merges `main` into a reviewed one without a conflict. The reviewer runs as a headless read-only process and lists the files it read in full, and the review is run again when one is missing. `make dod` now stops before the stack suites when a fast check (anything that needs no live service) fails, records a quick GO once they all pass so the review can start while the stack suites run, and no longer accepts CI results for a criterion this machine cannot run; and the unit test that needs a real IPv6 listener is now marked `ipv6`: `make test` and `make dod` leave it out, CI runs it on every pull request, and the release steps run it on a machine with IPv6; a stubbed copy runs everywhere. `scripts/checks/review-comment.py` is removed; the new script checks the comment. `make setup` no longer installs pre-commit's pre-push hook: in an existing clone, run `pre-commit uninstall -t pre-push` once. See AGENTS.md, "Before you merge".

- **The independent review checks what the reviewer read.** `scripts/independent-review.sh` now takes what was read from the reviewer's own log: its Read calls must cover every line of the diff, of `REVIEW.md` and of each changed file, or the reviewer is resumed, at most twice, to read the rest, and the review stays incomplete until it has. The CLEAR comment's line now names only what those checks cover. The export also renames `AGENTS.md` in the head, and a head that only merges `main` into a reviewed commit can be pushed once that commit, or the merge itself, has its full `make dod` GO. The contributor docs now say that git 2.41 or later is needed, that `make hooks` and the other targets install the pre-push hook, and how to leave out the `ipv6` test with plain `pytest`; the publishing guide lists the release run on a machine with IPv6. `make test-python-matrix` also uses a Python 3.15 that pyenv provides. See AGENTS.md, "The independent review".

- **The independent review's report has a changelog part.** For each change in behaviour that a caller, a contributor or a releaser can observe, it names the line of the entry under *Unreleased*, or the clause of the Changelog Policy that exempts the change; a change with neither blocks the merge, and an entry in an earlier release's section does not count. `REVIEW.md` also says that when it is unclear whether a blocking rule covers a change, the finding blocks and says what is unclear.

- **Two reviewers read every change.** In `scripts/independent-review.sh` and the rules it reads:
  - `run` starts two reviewers side by side, one on Claude Opus 5.6 and one on Claude Sonnet 5.6. Neither sees the other's report, and each has its own folder with its log and report. Both always finish. `run` again keeps a report that is CLEAR or BLOCKING, and starts only a reviewer whose report is missing or INCOMPLETE.
  - The review is BLOCKING when one report is, CLEAR only when both are, and INCOMPLETE otherwise. The CLEAR comment stays the same.
  - A new command, `recheck <dir> <finding>`, is for a blocking finding that the author of the change holds to be wrong. Two judges, new sessions on the same two models, read the code for it. The finding no longer blocks when both answered and neither says that it is right. What the review thread recorded with `block` stays.
  - `verdict` lists each blocking finding by a name, such as `opus-1`, says for each report why it is not CLEAR, and names one way on for the review: `run` again, a review in a new folder, a change or a `recheck`, or a new commit. It also shows the reasons recorded with `block`. When a reviewer or a judge fails, the message names its log. `record.md` holds both reports, and a rechecked finding with both answers.
  - A reviewer whose findings are not in the set form is told which lines of its report are wrong, and why. It is not resumed after a report that has no verdict line and uses the word "blocking". Under `Changelog:`, a sentence of the report may start with "Findings".
  - The tests of the script, which `make hooks`, `make check` and `make dod` run, take about three minutes on four cores.

- **The independent review checks how its findings are graded.** In `scripts/independent-review.sh` and the rules it reads:
  - Rules: every rule of `REVIEW.md` except "Public text" and "Shared review script" now says that a breach blocks the merge. A new first rule, "No new bugs", covers a change that makes something work worse.
  - Findings: each one names the rule that the change breaks, or `[none]`. A finding that names a blocking rule and is graded lower blocks the review. When the findings are not in the set form, the reviewer is resumed, at most twice; if they still are not, the review stays INCOMPLETE. No other line of the report may name a blocking rule in brackets, or start with "Finding" or "Findings", with two exceptions for the second that `AGENTS.md` names. A line that is only a changed file's name counts neither as a finding nor as a verdict.
  - Reviewers: each runs on the one model that the script names for it, with a prompt cache of five minutes. One that used another model is not resumed, and the review gets no CLEAR. A reviewer reads the callers and tests of changed behaviour in full, and is told how to read a single line that is too long for one call.
  - Resumes: each one asks for every finding to be graded again, and names a changed file by its line in `files.txt`. The same list of unread lines is not asked for twice. Spaces after the verdict no longer prevent a resume.
  - Verdict: a report that says it is unfinished, or has no verdict, is INCOMPLETE instead of BLOCKING when nothing in it blocks, so the reviewer is run again and `revoke` does not act on it. `verdict` now also names another model, a finding graded too low, a line that is not in the form, and a report that says neither CLEAR nor BLOCKING.
  - What was read: lines with a NUL or with bytes that are not UTF-8 are compared by all their characters, where only the visible ASCII ones counted before. A Read call or result without an id is ignored, where it stopped the review before.
  - `record.md` shows the report of every round, marks the one that counts, and says when the reviewer was not resumed because its log has no session id.
  - `prepare` refuses a changed file with a quote, a backslash or a control character in its name.
  - `hand-over` prints which files the change touches.
  - `push` and the pre-push hook accept a clean merge of `main` that has its own `make dod` GO. A merge that brings in a change to "Public text and security issues" in `AGENTS.md` needs a new review, as for the other review rules.
  - `withdraw` deletes the CLEAR comment before it closes the issue. `withdraw` and `revoke` say when they cannot read the comments, and name a comment that GitHub did not delete, and an issue that it did not close, with the command that closes it.
  - The pre-commit hook that tests the script also runs when `REVIEW.md` changes. `make hooks` and `make check` run it.

- **A changelog entry says each change in its own words.** The independent review now counts an entry for a change only when its words alone tell a reader what happens now, and in which case; one that only implies the change blocks the merge. This holds for the package and the `make` targets, as the docs describe them. A script that is run directly and the release steps still need an entry, but a general one is enough. A rarer effect, such as a race between threads, needs no words of its own. One entry may cover several changes, if its words say each of them. For each change, the review's report gives the behaviour before and now, and quotes the entry. The description of a pull request lists each observable change with its test and the words of its entry, or the clause of the Changelog Policy that exempts it; for a changed script that people run, it says how the script ran with the defaults that its documentation gives and with earlier settings. The author makes this list again before every hand-over to the review, also after a fix, and checks each sentence of the entry against the code. The policy now points to this rule, and also exempts the text of the rules for contributors, and what an example or its helpers print: a change to an example gets an entry only when running it now works, fails or needs something it did not before.

- **`make hooks`, `make check`, `make dod`, `make fix` and `git commit` use ruff 0.17.8 instead of 0.17.7.** Their first run downloads it. It now reports a `match` pattern for a complex number with a part in parentheses, such as `case (1) + 2j:`, as a syntax error, as Python itself does.

- **The last `make dod` run on a commit counts.** A run of the full gate that starts without uncommitted files first removes the GO and the quick GO that an earlier run recorded for the commit, with the new command `scripts/independent-review.sh drop-go <commit>`, so nothing of the earlier run stays; of runs one after the other, only what the last one records counts; a run that starts with uncommitted files changes no record and never says GO. Before, the earlier GO stayed. A run over another configuration file changes no record. The gate stops with exit code 2, and says why, when it cannot read the state of the working tree or remove the earlier record.

- **`import kibana` no longer imports OpenTelemetry; it is loaded when telemetry is first used.** With the `observability` extra installed, the SDK and its exporters (about 220 modules) were imported whether or not telemetry was used. Leaving telemetry off now costs no import time: a median import went from 315 ms to 226 ms (28% less) on the machine measured. The public names of `kibana.observability` are unchanged; reading one that comes from OpenTelemetry, such as `OTEL_AVAILABLE`, loads it. Two messages move with it: the warning about a broken OpenTelemetry install appears when telemetry is first used instead of at import, and `configure_opentelemetry()` no longer warns that OpenTelemetry is missing when telemetry is disabled.

- **`KibanaVersionError.available_on` keeps naming a Kibana line after the client stops supporting it.** Every line the client has been tested on is now recorded in `TESTED_LINES` in `kibana/_compat.py`. Before, a dropped line was named only while some `CAPABILITIES` row started or ended at it. No answer changes for the lines tested so far.

- **Without `jq`, the unit tests that need it are skipped instead of failing.** These are the tests in `tests/unit/test_ci_workflow.py` that run the scripts of `ci.yml`. `make test` therefore passes on a machine without `jq` and lists the skips, and `make dod` counts them as a missing capability (`capability:jq`), never as a pass. `make check` and `make dod` still fail there, because the hook that tests `scripts/independent-review.sh` needs `jq` too. On GitHub Actions these tests fail without `jq`.

- **`make stack-start` warns when the local stack is not on the pinned version.** `elastic-start-local/.env` is written once and kept, also by `make stack-destroy`, so after a version bump the stack stayed on the version it was created with. The start now names both versions, before the containers start and at the end, and says how to change. It does not change `.env`. Quotes around the version make no difference, and without `.env.example` the start goes on with no warning.

### Deprecated

- **`alerting_v2.update_rule()` and `update_action_policy()` without a field to change or clear.** Such a call now emits a `DeprecationWarning`; it is still sent, and a later release will raise `ValueError` instead. Kibana 9.6.0 answers 200 to an empty update and writes the object anyway: `updated_at` moves, and a rule's `version` goes up by one, with nothing changed. Pass at least one field, or name one in `clear`.

### Fixed

- **The telemetry benchmarks no longer fail on a change in host load.** `test_zero_overhead_when_disabled` took all its baseline samples and then all the others, so load that changed in between read as overhead (one run reported 1.32x). It now alternates the two calls on one client, and `test_telemetry_enabled_vs_disabled_overhead` alternates requests with telemetry on and off the same way. The limits are unchanged.

- **The workflows integration test no longer fails when Kibana writes an execution's log in batches.** `test_run_and_read_execution` stopped waiting at the first log entry, which could arrive before the workflow's own message. It now waits for that message. Dev-facing only.

- **`examples/workflows_management.py` no longer fails when it cleans up.** Kibana 9.6.0 refuses to force-delete a workflow (409) for up to about a second after it reports the run completed, and the example deleted at once. It now retries, and after a completed run waits for the workflow's own log message before it prints the log.

- **`examples/debug_spaces.py` and `examples/debug_status.py` work with telemetry off.** They used `create_span()` as a context manager; it returns `None` when telemetry is off, so both printed a `TypeError` instead of their output. They now use `span_context()`. The integration test that runs the examples also fails when one prints a traceback and still exits 0.

- **The docstrings of `workflows.delete()` and `bulk_delete()` say what `force` does.** They said it deletes a workflow that has running executions. It makes the deletion permanent, and Kibana 9.6.0 then answers 409 (`ConflictError`) while an execution is running; without `force`, it accepts the soft delete.

- **The examples send telemetry when `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` or `OTEL_EXPORTER_OTLP_LOGS_PROTOCOL` is set.** They passed both to `configure_opentelemetry()`, which has no such parameters, so the call failed and telemetry stayed off. The examples now leave the two variables out, and logs use the endpoint and protocol of the traces.

- **The observability guide gives the defaults of `configure_opentelemetry()`.** Its table listed those of the examples: the service name is `kibana-py`, the endpoint `http://localhost:4317` (`4318` for `http/protobuf`) and the forwarded logger `kibana`. The guide and the log forwarding migration guide also no longer list `OTEL_RESOURCE_ATTRIBUTES`, `OTEL_LOGS_EXPORTER`, `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` and `OTEL_EXPORTER_OTLP_LOGS_PROTOCOL` as settings, because the library does not use them, and say that only the examples read `.env` files and that their telemetry is off until `KIBANA_OTEL_ENABLED=true`. `.env.otel.example` no longer sets variables that have no effect.

- **`get_log_forwarding_status()` no longer reports log settings that have no effect.** Its `logs_endpoint` and `logs_protocol` showed the values of `OTEL_EXPORTER_OTLP_LOGS_ENDPOINT` and `OTEL_EXPORTER_OTLP_LOGS_PROTOCOL`, which the library does not use: logs go to the endpoint of the traces, with their protocol. Both now always say `derived from traces`.

- **`get_log_forwarding_status()` reports the settings in effect.** Its `logs_enabled`, `logs_level` and `logs_loggers` came from the environment, so after `configure_opentelemetry(logs_level="ERROR")` it still said `WARNING`. It now reports what was applied, also when that differs from the environment. Once a configuration is applied, `logs_enabled` is `false` when no log handler could be attached, and stays `true` after `KibanaInstrumentor.disable()`, which stops spans but not log forwarding. Before that, also after a first call that was not applied, the status still shows what the environment asks for. The root logger, which `active_loggers` left out, is listed as `root`.

- **`get_log_forwarding_status()` no longer lists a log handler that stopped forwarding.** A handler stops after more than ten errors, and when something closes it, for example a call of `logging.config.dictConfig()`. The status still showed it as active while it was attached to its logger. `active_loggers` now leaves it out, and `logs_enabled` is `false` once every handler has stopped. `handlers_configured` still counts it.

- **`configure_opentelemetry()` no longer logs `logs: enabled` when no log handler could be attached.** Its message at the end of the configuration now says `logs: disabled` in that case.

- **The `.env` examples in the observability and log forwarding guides quote `OTEL_EXPORTER_OTLP_HEADERS`.** Its value contains a space, so with the line copied without quotes into `elastic-start-local/.env`, `make stack-start` stopped with a "not found" error. The observability guide also says that `KibanaInstrumentor.disable()` leaves log forwarding on, and the backward compatibility script of the migration guide, which always printed PASS, now prints it only when traces are on.

- **`configure_example_telemetry()` in `examples/utils.py` returns what is on.** It returned `True` for traces, and for logs if they were asked for, also when `configure_opentelemetry()` had only warned and configured nothing, because nothing answered at the endpoint or OpenTelemetry was not installed. It now returns `True` for traces only when they are on, and `True` for logs only when a log handler forwards them.

- **Reconfiguring log forwarding also removes the old handler from the root logger.** After `logs_loggers=[""]` it stayed there, closed. It forwarded nothing, but with no other handler on the root logger, Python stopped printing the warnings of other loggers to stderr and `logging.basicConfig()` did nothing.

- **The log forwarding guides say that it needs `enabled=True`.** Several snippets passed only `logs_enabled=True`, and the migration guide's "no traces" scenario passed `enabled=False`; both forward nothing. The scenario now uses `OTEL_TRACES_SAMPLER=always_off`. To forward every logger, the troubleshooting guide now sets `KIBANA_OTEL_LOGS_LOGGERS=root`; an empty value forwards none.

- **The guides' log forwarding scripts forward the logs they write.** Several logged to a logger that is not forwarded by default, and the correlation snippets logged after the request's span had ended, so their records carried no trace id. They also called `client.actions.list()`, which does not exist; it is `client.connectors.get_all()`.

- **`configure_example_telemetry(logs_enabled=False)` in `examples/utils.py` turns log forwarding off.** With `KIBANA_OTEL_LOGS_ENABLED=true` set, the variable won and logs were still forwarded.

- **The examples no longer forward a log record twice by default, and accept `KIBANA_OTEL_LOGS_LEVEL` in lower case.** Their default loggers were `kibana` and `kibana.examples`; a record of the second also reaches the first, so what an example logged under `kibana.examples` was sent twice. The default is now `kibana`, which covers both. A level such as `info` was taken for an invalid one, and only warnings and above were forwarded; it now works like `INFO`.

- **`examples/spaces_management.py` works with a blank `ES_LOCAL_API_KEY`.** It sent the empty key instead of the user name and password, and got a 401. It now creates its client like the other examples.

- **The guides, the examples pages of the documentation, the API reference and the docstrings call `client.connectors`.** Many of their snippets still called the deprecated alias `client.actions`, which keeps working. They now show a call of it only where they describe the alias itself.

- **Several snippets in the documentation that failed now work.** The async client's reference and docstrings call `await client.space(...)`; they left out the `await`, and the reference said that the space is checked on first use, while this call checks it. The spaces guide passes `space_id="default"` to reach the default space from a space-scoped client; `None` keeps the client's own space. The retry snippet of the advanced guide imported `ServerError`, which does not exist; it now catches `ApiError` and retries on a 5xx status. The spaces examples page imports `BadRequestError`, and the space migration guide reads the ids from `spaces.body` without a second `.body`. The architecture and connector debugging pages name the exceptions that exist, and the architecture page shows `SpaceNotFoundError` under `SpaceError`, its real parent. In the testing guide and the guide on adding space support, the snippets that test a create in a space and the space cache with a mocked transport give each reply a status, and the first reads the request path from `target`; before, they failed.

- **More snippets in the documentation that failed now work.** `saved_objects.bulk_create()` takes only keyword arguments: the advanced guide passed the list by position, a `TypeError`, and now passes `objects=`. The saved objects guide passed `sort_order` to `saved_objects.find()`, which has no such parameter. The spaces reference updated a space without `name`, which `spaces.update()` requires. In the user guide and the space migration guide, each snippet that catches one of the client's exceptions imports it. Without the import, an error that the snippet should handle ended in a `NameError`. The space migration guide shows the message that `SpaceNotFoundError` really has. The docstrings of `apm.get_sourcemaps()`, `upload_sourcemap()` and `delete_sourcemap()` named `InternalServerError`, which does not exist; they name `ApiError`, and the last one says that an unknown ID does not always raise, because Kibana 9.6.0 can answer it with 200.

- **The saved objects guide writes an export to a file that can be imported, and the guides show the exception classes as they are.** `saved_objects.export()` returns a list of dicts. The guide's snippets for saving an export and for backing up a space wrote that list to a binary file, a `TypeError`; they now write one JSON object per line, which its import and restore snippets read. The error handling guide showed `ConnectionTimeout` and `SSLError` beside `ConnectionError`, and the API reference showed `SerializationError` under `TransportError`. The first two are subclasses of `ConnectionError`, so an `except ConnectionError` catches them too; the third is a direct subclass of `KibanaException`, so an `except TransportError` does not catch it. Both pages now show that, and `KibanaVersionError`, which the API reference now describes. On the examples pages for connectors, saved objects and spaces, each snippet that catches one of the client's exceptions imports it. The snippet of the authentication guide that logs a failed login no longer calls `send_security_alert()`, which was never defined; a comment marks the place for your own alert.

## [0.11.0] - 2026-12-24

### Added

- **`pre-commit` now runs `zizmor` on the GitHub Actions workflows** (offline, pinned to v1.33.1), so the `pre-commit` CI job fails on a workflow finding. Its findings are all fixed here: every checkout now sets `persist-credentials: false`; the integration gate of the release workflow no longer uses the pip cache, which a tag-triggered publish run should not trust; the release workflow creates the GitHub Release with the runner's `gh` CLI instead of the third-party `softprops/action-gh-release`, which held a `contents: write` token; and Dependabot waits 7 days after a release before proposing a version update (security updates are not delayed).

- **A weekly integration run on a Basic license** (`.github/workflows/basic-license.yml`, Mondays, each supported Kibana pin), with `make test-integration-basic` and `scripts/stack-license-basic.sh` to do the same locally. The stacks run a trial license, so nothing tested what a free Basic license refuses. Full runs on Basic 9.6.0 and 9.5.8 found no client fault: every failure was a 403 license refusal from a paid feature, and those tests are listed in `tests/integration/paid-license.args`. They did find that Kibana 9.5 needs an Enterprise license for the Streams significant-events APIs; the `streams` docstrings now say so, together with the `observability:streamsEnableSignificantEvents` setting those APIs also need.

- **Each release now checks that its version installs from PyPI.** A new `verify-pypi` job in the release workflow installs the tagged version into a clean environment after publishing, retrying for up to 15 minutes while the index updates, and fails unless the installed package reports that version. This was a manual step.

- **`alerting_v2.update_rule()` and `update_action_policy()` can clear a field.** A new `clear` argument names fields to send as JSON `null`, which the PATCH schemas accept for a rule's `artifacts`, `grouping`, `no_data`, `recovery` and `state_transition` and a policy's `description`, `grouping`, `matcher` and `throttle`. Before, a partial update could not remove a field; the docs sent you to the full replace. A field that cannot be cleared, or one that is also given a value, raises `ValueError`. An `alert` rule must keep `recovery` and `no_data` (Kibana 9.6.0 answers 400). Live-tested on 9.6.0.

### Changed

- **The supported Kibana 9.5 pin moves to 9.5.9, the latest patch on that line; 9.6 stays at 9.6.0.** The set of lines and the client's API are unchanged, and the move needed no change to the client or its tests. The 9.5.9 pin was run live end to end; the result is in `docs/evidence/multi-version-9.5.9-9.6.0.md`. `kibana.SUPPORTED_VERSIONS` names the new pin.
- **The independent review posts one fixed comment.** A CLEAR review posts only the `Checked:` line and its marker, and `scripts/checks/review-comment.py` checks that exact text before posting; findings go to the author. The `Independent review` check also requires its marker to be alone on the comment's last line. See AGENTS.md, merge gate step 4.
- **`make check` and the unit tests now need `jq`.** The unit tests run the script of the `Independent review` check of `ci.yml`, which uses `jq`; `CONTRIBUTING.md` lists it as a prerequisite.
- **The docs now say the Dashboards and Visualizations HTTP APIs are generally available.** Kibana's 9.5.8 and 9.6.0 OpenAPI specs mark all ten endpoints "Generally available; added in 9.5.0"; the README, user guide, API reference, quickstart, examples and docstrings still called them a 9.4 technical preview. The README's maturity footnotes now describe Kibana 9.6 (privileged-user monitoring is deprecated there; Agent Builder skills, plugins and consumption are experimental). The `visualizations.get_all()` notes on `fields` and `search_fields` are re-measured: both still return 500 on 9.5.8 and 9.6.0 whenever the search matches a visualization. The `streams` docstrings now say the Streams APIs are experimental (the 9.5.8 and 9.6.0 specs mark every route so), and `export_content()` and `import_content()` say that content packs need the advanced setting `observability:streamsEnableContentPacks`. The Streams API reference and user guide now name both Streams settings and the Enterprise license that significant events need on 9.5. The last "technical preview in 9.4" notes (cases, entity analytics watchlists, Fleet agents and cloud connectors, Logstash, Observability AI Assistant, short URLs, features) now give the maturity the 9.5.8 and 9.6.0 specs state: technical preview, or experimental for Fleet rollback, cloud connectors and the Agent Builder consumption and attachment-origin methods. The five significant-events query methods say they are experimental and deprecated in 9.5 and removed in 9.6; `generate_significant_events()` and `preview_significant_events()` say they are 9.4 only.
- **The observability docs no longer claim zero overhead.** With telemetry disabled no spans are created and no log records are forwarded, but importing `kibana` with the `observability` extra installed still loads the OpenTelemetry SDK and its exporters (about 200 modules, roughly a third of the import time). The user guide, the examples page, the log forwarding migration guide and the architecture notes now say so.
- **`make docs` builds from an empty `docs/build`.** Sphinx rebuilds only changed pages, so a warning in an unchanged page was not raised again and `-W` could pass.
- **Capability rows are ranges of Kibana lines, so a newer line joining the supported set is no longer refused the endpoints 9.6 added.** Each `CAPABILITIES` row is now `(first, last)`, with `last` `None` while the endpoint is still routed. Before, rows listed lines, so declaring Kibana 9.7 supported would have refused every 9.6 addition (Alerting v2, data views v2, Discover sessions, links, markdowns and the rest) on 9.7 until each row was edited. Every line measured so far gets the same answer as before, `KibanaVersionError.available_on` still lists measured lines only, and a server newer than the supported set is still never refused. See `docs/source/development/version-support.md`.
- **Fleet bulk agent actions refuse an empty selection** (breaking). `bulk_migrate`, `bulk_change_privilege_level`, `bulk_reassign`, `bulk_request_diagnostics`, `bulk_rollback`, `bulk_unenroll`, `bulk_update_tags` and `bulk_upgrade` now raise `ValueError` for an empty list or an empty or blank query string, as `bulk_restart` and `bulk_remove_collectors` already did for empty values (those two now refuse blank strings too). Kibana's API spec says an empty query selects every agent, so an unset variable could act on the whole fleet. To select every agent on purpose, pass a query that matches them all, such as `"agent.id:*"`.
- **45 methods now send `accept: application/json` like the rest of their namespace**: the Kibana 9.5 and 9.6 additions to `cases`, `fleet`, `fleet_agents`, `fleet_enrollment`, `fleet_epm`, `osquery`, `entity_analytics` and `synthetics`, and the role and session methods of `security`, the write methods of `visualizations` and `timeline.import_timelines`. A unit test now fails when a method in a namespace that sends the header omits it, unless its response is not JSON.
- **Docstrings name `NotFoundError`** where the method's own notes say Kibana answers 404: `entity_analytics` history snapshot enable and disable (no entity store installed) and `endpoint.get_actions_list` (no response action has run yet).

### Deprecated

- **`streams.generate_significant_events()`, `streams.preview_significant_events()` and the `queries` argument of `streams.upsert()` are deprecated.** Only Kibana 9.4 routes them, and 9.4 left the supported set when 9.6 joined (0.8.0); Kibana 9.5 and later have no public API for them. Each use now emits a `DeprecationWarning` that points at the calling line (for the async client, when the call is awaited directly rather than run through `asyncio.gather()` or `create_task()`). They still work against a 9.4 server, and still raise `KibanaVersionError` on 9.5 and 9.6. They will be removed in a future release. An upsert that does not pass `queries` is unaffected and does not warn.

### Fixed

- **The unit suite no longer fails for some `pytest-randomly` orders.** `TestLoadLocalEnv` left the variables of its mocked `.env` file in `os.environ`, including `OTEL_EXPORTER_OTLP_ENDPOINT`, and a later test that called `configure_opentelemetry(logs_enabled=True)` without cleanup then left an `OTelLogHandler` on the "kibana" logger. `TestConfigureOpenTelemetryIdempotency.test_repeat_configure_does_not_stack_log_handlers`, which starts by checking that no such handler exists, failed when it ran after both (Python 3.12, `--randomly-seed=3471029485`). Those tests now restore `os.environ`, and the shared unit-test fixture detaches and closes every log handler a test's `configure_opentelemetry` call created. Dev-facing only: no shipped code changed.

- **`examples/streams_management.py` no longer fails on a fresh stack.** Its content pack export (step 4) got a 400, because Kibana keeps content packs off until the advanced setting `observability:streamsEnableContentPacks` is turned on. On Kibana 9.5 its significant-events step (step 3) got a 403 until `observability:streamsEnableSignificantEvents` is turned on. The example now names the setting and skips the step in both cases. Every example now runs in the integration suite (`tests/integration/test_examples_run.py`, `--cleanup`, 170 s each), so an example that breaks fails the gate.

- **The synthetics integration tests no longer fail at teardown on a Fleet version conflict.** Deleting the private location rewrites its agent policy in the background, so deleting that policy right after could get a 409. The teardown now retries the delete a few times.

- **Nine space-scoped integration tests delete their test space even when deleting the item inside it fails**, the pattern already used by the newer suites.

## [0.10.1] - 2026-12-18

### Changed

- **The supported Kibana 9.5 pin moves to 9.5.8, the latest patch on that line; 9.6 stays at 9.6.0.** The set of lines and the client's API are unchanged, and the move needed no change to the client or its tests. The 9.5.8 pin was run live end to end; the result is in `docs/evidence/multi-version-9.5.8-9.6.0.md`. `kibana.SUPPORTED_VERSIONS` names the new pin.

## [0.10.0] - 2026-12-13

### Added

- **`client.alerting_v2`: the Kibana 9.6 Alerting v2 API** (50 endpoints, sync and async). Rules (create, put, update, delete, enable, disable, run, bulk operations, operations by query, execution history), action policies (CRUD, enable, disable, snooze, API keys, bulk operations, execution history) and alert actions (acknowledge, activate, deactivate, assign, tag, one at a time or in bulk). Alerting v2 is generally available in 9.6. Rules and alerts work on a Basic license. Creating, updating, replacing or enabling an action policy needs an Enterprise license (Kibana answers 403 below it); reading, disabling, snoozing, deleting and rotating a policy's API key work on any license. Against Kibana 9.5 every method raises `KibanaVersionError` before sending, through a new `alerting_v2` row in `CAPABILITIES` that names the first line that routes it. The `*_by_query` methods only preview unless `force=True`, as Kibana does.

- **Five content namespaces from Kibana 9.6: `client.data_views_v2`, `client.discover_sessions`, `client.links`, `client.markdowns` and `client.tags`** (25 endpoints, sync and async; each has list, create, get, replace and delete). Data views v2 is Kibana's second data views API, with a snake_case model (`index_pattern`, `time_field`); `client.data_views` stays for runtime fields, the default data view and reference swaps. Discover sessions and links can be listed by tag. Data views v2 and Discover sessions are generally available; links, markdowns and tags are experimental in Kibana. All five work on a Basic license. Against Kibana 9.5 the first four raise `KibanaVersionError` before sending, through new `CAPABILITIES` rows; the tags API exists on 9.5 too.

- **Cases: attachments, field definitions, templates and field lists** (18 endpoints on `client.cases`, sync and async). Attachments (`find_attachments`, `create_attachment`, `get_attachment`, `replace_attachment`, `delete_attachment`, `delete_all_attachments`) and field definitions (`find_field_definitions` and create, get, update, delete) are Kibana 9.6 technical-preview APIs; against 9.5 they raise `KibanaVersionError` before sending. Templates (`find_templates` and create, get, update, delete), `get_fields` and `get_case_fields` are not gated. All work on a Basic license.

- **Smaller Kibana 9.5 and 9.6 gaps in existing namespaces** (23 endpoints, sync and async): `alerting` snooze and unsnooze of one alert and the rule query inspector; `osquery` history, pack and saved-query copies, and live and scheduled query results and exports; `fleet_agents` restart, bulk restart and OpAMP collector removal; `fleet_enrollment` uninstall token rotation and bulk enrollment key deletion; `fleet_epm` bulk namespace customization; `fleet` data stream data; `synthetics` bulk monitor create and update; `entity_analytics` entity store history snapshots and API key update. The 9.6-only ones (restart, uninstall token rotation, data stream data, bulk monitor create, history snapshots) raise `KibanaVersionError` on 9.5 before sending; the others, bulk monitor update and the entity store API key update included, route on 9.5 too (measured on 9.5.7).

### Fixed

- **`saved_objects.bulk_update()` now reaches Kibana.** It sent `POST /api/saved_objects/_bulk_update`, but Kibana registers that route as `PUT`, so the POST fell through to the create route and every call failed with `400`. The docstring had blamed the server ("route not registered"). The method now sends `PUT` and is live-tested on 9.6.0 and 9.5.7. The endpoint itself remains deprecated by Kibana.

### Changed

- **The README no longer claims complete API coverage.** Compared with the Kibana 9.6.0 OpenAPI spec, about 170 operations were not covered before this release added the ones that work on Basic; about 55 remain. The API Coverage section now says so and states the priority: APIs that work on a free Basic license first.

## [0.9.0] - 2026-12-11

### Security

- **kibana-py no longer uses orjson** (see *Removed*). orjson has four open
  advisories with no fixed release (PYSEC-2026-4403 to 4406: GHSA-8w9h-qcf8-jg86,
  GHSA-gxwc-9pfr-x84p, GHSA-xx49-6mph-j9xm, GHSA-x24x-6cph-g679), and every release since
  2.0.10 has at least one. Earlier versions used orjson for JSON request and response bodies
  whenever it was installed, so the two `dumps()` heap overflows and the `loads()` key-hash
  collision applied to those installs. Every JSON body now goes through the standard-library
  serializer. Measured on saved-object bodies of 8 KB to 8.5 MB, orjson with kibana-py's
  non-finite-float guard was no faster on writes and saved at most about 11 ms on an 8.5 MB
  read, so nothing measurable is lost. Contributors: `pip install -e ".[dev,all]"` does not
  uninstall orjson from an existing `.venv`, so run `.venv/bin/pip uninstall orjson` (or
  delete `.venv`) or `make audit` will report it.
- **`make audit` ignores only dated, reasoned advisories.** It now runs
  `scripts/checks/pip-audit.py`, which passes pip-audit the entries in
  `scripts/checks/pip-audit-ignore.toml` (each with an ID, a reason and an `until` date) and
  fails once an entry's date has passed. CI's audit step runs the same script. No
  advisories are ignored now that orjson is gone.

### Removed

- **`OrjsonSerializer` and the `orjson` extra** (breaking). `kibana.OrjsonSerializer` and
  `kibana.serializer.OrjsonSerializer` no longer exist; `JSONSerializer` serializes every
  JSON body. `pip install kibana-py[orjson]` now only warns that the extra does not exist,
  and `all` installs `async` and `observability`.

### Changed

- **The JSON serializer accepts `date`, `time`, `Enum` members and dataclass instances**,
  as orjson did. `date` and `time` become ISO 8601 strings, an `Enum` member its `.value`,
  and a dataclass an object of its fields (leaving out `_`-prefixed and `init=False` fields,
  as orjson did). Bodies with these values worked on installs
  that had orjson and raised `TypeError` on installs without it; they now work on both.
  A non-finite float inside one still raises `SerializationError`.
- **`SECURITY.md` now lists the current minor line (0.9.x) as supported** (it still said 0.1.x) and
  states that fixes ship only in the latest minor line. Vulnerabilities are reported through
  GitHub's private vulnerability reporting, which is now enabled for the repository.

### Fixed

- **`streams.upsert()` works on a Kibana line newer than the supported set**
  ([#161](https://github.com/pedro-angel/kibana-py/pull/161)). The client added
  `queries: []` to the body on any server it could not place in the supported set, which
  is the 9.4 body that 9.5 and 9.6 reject as an excess key; it was the first call to fail
  on 9.6.0. The default is now added only when the server is known to be 9.4, so a newer
  line, or a server whose version cannot be read, gets the 9.5/9.6 body. The cost falls on
  servers the client cannot place as 9.4: a 9.4 server whose `GET /api/status` fails, and
  lines older than 9.4, no longer get the default and need `queries=[]` passed explicitly.
  Off-set servers are still never refused, so that value is sent.

- **The telemetry overhead benchmark no longer fails on a few slow requests**
  ([#160](https://github.com/pedro-angel/kibana-py/pull/160)).
  `test_telemetry_enabled_vs_disabled_overhead`, part of the `benchmark_green` gate criterion,
  compared the means of 10 requests, so outliers could fail it with no regression. It now
  compares the medians of 50 requests per side, with the same 1.5x and 100 ms limits.

## [0.8.0] - 2026-12-09

### Added

- **Python 3.15 support** ([#152](https://github.com/pedro-angel/kibana-py/pull/152)). Python
  3.15 is now a supported, tested version: it is listed in the package classifiers and runs in
  the CI test matrix (`test.yml`), the local `make test-python-matrix` nox sessions, and the
  definition-of-done gate's CI evidence. The unit suite passes unchanged on 3.15.2, and every
  dependency installs from published wheels. The minimum stays Python 3.11.

- **`AGENTS.md`, `REVIEW.md` and a read-only PR reviewer agent**
  ([#154](https://github.com/pedro-angel/kibana-py/pull/154),
  [#156](https://github.com/pedro-angel/kibana-py/pull/156)). `AGENTS.md` holds the rules for
  working on this repository that are specific to it: roles, the merge gate, merge discipline,
  the release hand-off and cloud-session gotchas. Claude Code and other coding agents read it
  natively. `REVIEW.md` holds tool-neutral review rules graded 🔴 blocking, 🟡 nit and 🟣
  pre-existing, limited to what CI and `make dod` cannot catch. `.claude/agents/pr-reviewer.md`
  is a reviewer agent with no edit tools that gets only the PR number, reviews the PR head and
  returns verified findings. A review with no 🔴 findings is now a step of the merge gate.

- **Each release run checks its Read the Docs build**
  ([#153](https://github.com/pedro-angel/kibana-py/pull/153)). A new last job of `release.yml`,
  `Verify Read the Docs build`, waits up to 30 minutes for the `stable` build of the tagged
  commit, and fails the run when that build failed or did not finish in that time. It runs after
  PyPI and the GitHub Release, so when only this job is red, the release has shipped and the docs
  need fixing.

### Changed

- **Kibana 9.6 is supported; Kibana 9.4 is no longer in the supported set**
  ([#158](https://github.com/pedro-angel/kibana-py/pull/158)). The supported set moves from
  9.5 / 9.4 to **9.6 / 9.5**, tested at 9.6.0 and 9.5.7, following the two-line policy.
  `kibana.SUPPORTED_VERSIONS` is now `(("9.6", "9.6.0"), ("9.5", "9.5.7"))`,
  `is_supported("9.6.0")` is `True` and `is_supported("9.4.10")` is `False`. Nothing was
  removed from the client and no version gate changed for a 9.4 server, but 9.4 is no longer
  tested or release-gated; the `fields` encoding change below reaches 9.4 too and was not run
  against it. Both pins were run live end to end; the result is
  in `docs/evidence/multi-version-9.5.7-9.6.0.md`, and the dated decision for each line is in
  `docs/source/development/version-support.md`.

- **Five `client.streams` methods raise `KibanaVersionError` on Kibana 9.6**
  ([#158](https://github.com/pedro-angel/kibana-py/pull/158)). Kibana 9.6 removed the
  significant-events query routes from the public Streams API; their successors are internal
  routes this client does not call. `get_queries()`, `bulk_queries()`, `upsert_query()`,
  `delete_query()` and `get_significant_events()` are refused on 9.6 before any request is
  sent, naming the lines that do route them, where 9.6 itself answers a bare `404`. They are
  unchanged on 9.5. The first call to one of them on a client now makes one cached
  `GET /api/status` request to learn the server version, as `upsert()` and the two methods
  gated in 0.6.0 already did. `streams.upsert()` omits `queries` on 9.6 as it does on 9.5,
  and the error raised when `queries` is passed no longer points 9.6 callers at methods 9.6
  does not have.

- **A fresh clone works without the session hook**
  ([#157](https://github.com/pedro-angel/kibana-py/pull/157)). Every `make` target that runs
  a `.venv` tool now builds `.venv` on first use, and `make stack-start` and `make dod` start
  the Docker daemon in a Claude Code cloud VM (`scripts/docker-up.sh`, a no-op elsewhere).
  Claude Project threads skip the repository's `SessionStart` hook, so they used to start with
  neither. The hook stays for standalone sessions and now calls the same code. An existing
  `.venv` made before this change is rebuilt once, because it lacks the marker that
  `make setup` now writes when it finishes.

- **Commit rules are enforced.** `make setup` now installs the `commit-msg` hook that checks
  the conventional subject and provenance trailer, and the `pre-commit` CI job checks every
  commit a PR adds. Before, `make setup` installed only the pre-commit and pre-push hooks.

### Fixed

- **`visualizations.get_all(fields=...)` is no longer rejected by Kibana 9.6**
  ([#158](https://github.com/pedro-angel/kibana-py/pull/158)). The client sent the `fields`
  and `search_fields` arrays as a JSON string (`fields=["title"]`), which 9.5 accepts and
  9.6.0 rejects with `400 expected array, received string`. They are now sent as repeated keys
  (`fields=title&fields=description`), which both lines accept; a single field is sent twice,
  because one occurrence of a key reaches either server as a string. The arguments callers
  pass are unchanged, except that an empty list now sends no parameter at all.
  This fixes the request, not the endpoint: on 9.6.0 a `fields` search that matches existing
  objects still fails with a server-side `500`, as it did on 9.4, and `search_fields` fails
  with a `500` on both lines whatever the encoding.

- **`make versions` checks the sentences that name the tested pins**
  ([#158](https://github.com/pedro-angel/kibana-py/pull/158)). The README's opening line, the
  quickstart prerequisites and `examples/README.md` each name the tested Kibana patches in
  prose, outside the table the gate already checked; `examples/README.md` had been four pin
  moves behind. `scripts/checks/supported-versions.py` now fails when one of them disagrees
  with `kibana/_compat.py`, or when the sentence can no longer be found.

## [0.7.1] - 2026-12-08

### Fixed

- **Reconfiguring log forwarding no longer prints OpenTelemetry's "Overriding of current
  LoggerProvider is not allowed" warning on every call**
  ([#149](https://github.com/pedro-angel/kibana-py/pull/149)). OpenTelemetry keeps the first global
  `LoggerProvider` ever set, but each `configure_opentelemetry(logs_enabled=True, ...)` call tried
  to set its own. kibana-py now sets the global only while none is set. If another module (an
  OpenTelemetry distro, `opentelemetry-instrument`, or the application) set one first, kibana-py
  leaves it in place and does not try to replace it. Log forwarding is unchanged: kibana-py's
  handlers use their own provider either way.

## [0.7.0] - 2026-12-07

### Changed

- **The `observability` extra now supports OpenTelemetry 1.46 and later, and requires at least
  1.39** ([#145](https://github.com/pedro-angel/kibana-py/pull/145)). The temporary `<1.46`
  cap is lifted. Log forwarding uses the public `opentelemetry.logs` and
  `opentelemetry.sdk.logs` modules and the public OTLP `log_exporter` modules where they exist
  (1.46 and later), falling back to the `_logs` and `_log_exporter` modules on older releases,
  so no OpenTelemetry deprecation warning is raised on either. Log
  records carry trace correlation through `LogRecord(context=...)` instead of the removed
  `trace_id`/`span_id`/`trace_flags` arguments. Trace and span IDs on forwarded logs are unchanged.
  The floor rises from 1.20 to 1.39, the first release with `ConsoleLogRecordExporter`. An
  environment pinned below 1.39 must upgrade OpenTelemetry to install this release.

### Fixed

- **Reconfiguring log forwarding no longer leaks a batch-export thread per call**
  ([#147](https://github.com/pedro-angel/kibana-py/pull/147)). Each
  `configure_opentelemetry(logs_enabled=True, ...)` call builds a new OpenTelemetry
  `LoggerProvider`. A reconfiguration detached the previous handlers but left their provider
  running, so ten calls left ten `OtelBatchLogRecordProcessor` threads, and records still queued
  in a replaced provider were held until process exit. Replaced providers are now shut down,
  which flushes their queued records. The first provider is the process-global one (OpenTelemetry
  refuses to replace it), so it stays up for code that holds loggers from it. A process now keeps
  at most two log export threads however often it reconfigures.

## [0.6.4] - 2026-12-07

### Changed

- **Re-running the release job now replaces the GitHub Release notes instead of appending
  to them** ([#141](https://github.com/pedro-angel/kibana-py/pull/141)). `release.yml`
  moves `softprops/action-gh-release` from v3.0.4 to v3.0.5, which with
  `generate_release_notes: true` and no `body` replaces existing notes on a re-run, manual
  edits included; v3.0.4 added a duplicate block. A first run is unchanged. Logged under the
  [changelog policy](CONTRIBUTING.md#changelog-policy)'s release-pipeline-behavior carve-out:
  it changes what a releaser recovering from a failed release sees. To keep hand-written
  notes across a re-run, re-add them after the job, or supply `body`/`body_path`.
- **`make dod` has a third verdict, BLOCKED (exit 3), for criteria a host cannot certify.**
  Nothing failed, but something the criterion needs is missing here, so it is never a GO.
  Three causes block: a unit-suite skip whose reason starts `capability:<name>` (the IPv6
  regression test for #83 in cloud sessions, which have no IPv6), a matrix interpreter that
  could not be provisioned, and no reachable Docker daemon for the stack suites. Any other
  skip still NO-GOs. A blocked `unit_green` or `matrix_green` turns GO from CI evidence when
  every `Unit/Lint/Type Python <v>` job passed the same clean, pushed commit with 0 skips
  (needs `gh`). Integration and benchmark get no CI evidence, because no workflow runs
  their full suites.
- **`make test-python-matrix` provisions its interpreters with `uv`** for every version in
  `noxfile.py` before running nox (`PROVISION_PYTHONS=0` opts out), so a host missing one
  no longer fails the matrix. `make test` now runs pytest with `-rs` so skip reasons reach
  the gate's log.

### Fixed

- **The `observability` extra now caps OpenTelemetry at `<1.46`.** opentelemetry-sdk 1.46.0
  (2026-12-04) removed `LoggingHandler` from `opentelemetry.sdk._logs`, renamed
  `ConsoleLogExporter` to `ConsoleLogRecordExporter` and dropped the `trace_id`/`span_id`/
  `trace_flags` arguments of `LogRecord`. With 1.46 installed, OTel log forwarding disabled itself
  at import and building a log record raised `TypeError`. The cap is temporary until the logs
  integration moves to the new API.

## [0.6.3] - 2026-11-29

### Changed

- **The supported Kibana pins move to 9.5.7 and 9.4.10, the latest patch on each line.** The set
  of lines and the client's API are unchanged, and the move needed no change to the client or its
  tests. Both pins were run live end to end; the result is in
  `docs/evidence/multi-version-9.4.10-9.5.7.md`. `kibana.SUPPORTED_VERSIONS` now names the new
  pins, so a project that takes its supported set from the installed `kibana-py` can move to them
  by requiring `kibana-py>=0.6.3`.

### Fixed

- **Cloud sessions no longer lose Docker to a stale containerd pidfile.** The same snapshot
  that carries `/var/run/docker.pid` also carries `/var/run/docker/containerd/containerd.pid`,
  the pidfile of the containerd that `dockerd` manages. When a process early in boot reuses
  that PID, `dockerd` logs `containerd is still running`, waits for a socket nothing opens, and
  exits with `timeout waiting for containerd to start`, so the hook reported "dockerd did not
  come up". Seen on a resumed session on 2026-11-14. The hook now also removes that pidfile
  when neither `dockerd` nor `containerd` is running.

## [0.6.2] - 2026-11-14

### Changed

- **The supported Kibana pins move to 9.5.6 and 9.4.9, the latest patch on each line.** The set
  of lines and the client's API are unchanged. Both pins were run live end to end; the result is
  in `docs/evidence/multi-version-9.4.9-9.5.6.md`. `kibana.SUPPORTED_VERSIONS` now names the new
  pins, so a project that takes its supported set from the installed `kibana-py` can move to them
  by requiring `kibana-py>=0.6.2`.

- **Two server answers changed on 9.5.6; 9.4.9 keeps the earlier ones.** The client passes both
  through unchanged, and the docstrings (sync and async) name both answers:
  - `fleet_epm.authorize_transforms()` for a package that is not installed now raises
    `AuthorizationException` (403, `Cannot reauthorize transforms from a non-registry package`)
    instead of `NotFoundError` (404, `Saved object [epm-packages/<name>] not found`).
  - `osquery.get_live_query()` for an unknown ID now raises `NotFoundError` (404,
    `Action not found`) instead of `ApiError` with status 500 (`no elements in sequence`).

  Caller code that caught only the old exception needs to accept both.

## [0.6.1] - 2026-10-31

### Added

- **Cloud sessions build the dev environment at session start.** `.venv` lives inside the
  repository and the repository is cloned fresh per session, so no environment snapshot can carry
  it: every session started with no `pytest` in a virtualenv, and every `make` leaf failed on a
  missing `$(VENV_BIN)` tool. `scripts/cloud-session-start.sh` now runs `make setup` after starting
  the daemon whenever `.venv` is absent, synchronously so nothing runs before its tools exist.
  Measured on the session VM: about 24s with warm caches, 66s cold. A failure is reported with its
  log path and never fails the session. This retires the two workarounds the
  [Cloud Development Environment](docs/source/development/cloud-environment.md) page prescribed,
  `pip install --ignore-installed` and `python3 -m pytest`.

### Changed

- **The supported Kibana pins move to 9.5.5 and 9.4.8, the latest patch on each line.** The set
  of lines is unchanged. Both pins were run live end to end; the result is in
  `docs/evidence/multi-version-9.4.8-9.5.5.md`. One answer changed on both lines at once:
  `fleet_epm.delete_datastream_assets()` still raises `NotFoundError` for an unknown package
  policy, but the message now reads `Saved object [fleet-agent-policies/<id>] not found` instead
  of `Package policy with id <id> not found`. Caller code that matched on the old text needs to
  accept both; the docstring names both.

- **`fleet_epm.uninstall_package()` is refused on 9.5.5 and 9.4.8 when the package is used in
  a space the caller cannot manage.** Kibana now checks Fleet and Integrations `all`
  privileges in every space holding one of the package's policies, including spaces the
  caller cannot see. Without them the call raises `AuthorizationException` (403,
  `Insufficient privileges to uninstall package <name>: it is used in spaces you are not
  authorized to access`) and nothing is deleted. On 9.5.4 and 9.4.7 the same call
  succeeded and deleted those policies. The client passes the 403 through unchanged; the
  docstring names it. The check is in Kibana's Fleet plugin
  (`server/services/epm/packages/uninstall_authz.ts`), which exists at the `v9.5.5` and
  `v9.4.8` tags and not at `v9.5.4` or `v9.4.7`. The 403, with the policy left in place, was
  measured live on both 9.5.5 and 9.4.8 by the mcp-for-kibana contract suite running on
  kibana-py 0.6.0 with an API key restricted to one space.

- **The Definition-of-Done gate runs its cheapest criteria first, and takes `FAIL_FAST=1`.** The
  verdict is unchanged, since every required criterion still runs, but a formatting slip now
  surfaces in seconds instead of after the suites. The order is: the checks that need no
  subprocess, static analysis, the two that reach the network, the unit suite and the interpreter
  matrix, then the suites that need a live stack, benchmark (14 tests) before integration (772).
  `make dod FAIL_FAST=1` stops at the first NO-GO. It is opt-in because a release claim wants the
  whole picture, and only the value `1` enables it.

### Fixed

- **`make setup` installs `pytest-timeout`.** The `dev` extra now pulls the `probe` extra, so
  `make test-integration-ci`, the release gate's own integration leaf, runs locally instead of
  failing on an unrecognized `--timeout` argument.

- **Cloud sessions no longer lose Docker to a stale pidfile.** The environment snapshot carries
  the setup run's `/var/run/docker.pid` along with its images. On a freshly booted session VM
  that PID can be reused by an unrelated process early in boot, and `dockerd` then refuses to
  start (`process with PID 567 is still running`), so `cloud-session-start.sh` reported
  "dockerd did not come up" and every stack command failed. The hook now removes the pidfile
  when no `dockerd` is running before it launches one.

## [0.6.0] - 2026-09-21

### Added

- **One client contract across every supported Kibana line.** Kibana changes API shapes between
  minor lines; the client now absorbs those changes so the same caller code runs on 9.5.x and
  9.4.x, and it does so **additively** — it never removes, renames, or overwrites a key the
  server actually sent. `dashboards.get_all()` carries both spellings of the search envelope
  (`dashboards`/`page`/`total` and `data`/`meta`) on both lines, aliasing one list rather than
  copying it; `streams.get_significant_events()` carries both `significant_events` and `queries`.
  `streams.upsert()` is the one request that varies by server version, because the two lines
  cannot be reconciled: 9.4 **requires** a `queries` field in the stream body and 9.5 **rejects**
  it as an excess key, so no single body satisfies both. The client supplies the field where it
  is required and omits it where it is not — an upsert that does not mention queries now
  succeeds on both lines, and 9.4's behaviour is byte-for-byte what it was. Passing `queries`
  explicitly against 9.5 raises rather than silently dropping it. Everything version-specific
  lives in the new `kibana/_compat.py`, reached through one table lookup; no method in the
  client branches on a version.

- **`client.server_version()`, `kibana.is_supported()` and `kibana.SUPPORTED_VERSIONS`.** The
  client can say what it is connected to and whether that is a version it claims. The version is
  read from `/api/status` lazily, once per client, and shared with every `options()` clone — no
  call path that does not need it pays for it, and a failed lookup is not cached.

- **`KibanaVersionError` for capabilities a supported line does not have.** Kibana 9.5 removed
  `streams.generate_significant_events()` and `streams.preview_significant_events()` from the
  public API, replacing them with an internal, unversioned surface this client deliberately does
  not call. Calling either against 9.5 now raises before any request is sent, naming the method,
  the server version and the lines that do route it, instead of returning a bare `404`
  indistinguishable from a missing stream. The gate fails **open**: an unknown version, an
  unreachable `/api/status`, or a server outside the supported set all proceed as before, because
  the client refuses only what it can prove.

- **A version-support maintenance framework.** The supported set is declared once, in
  `kibana/_compat.py`; every other statement of it — both CI matrixes, the stack template, the
  cloud setup script, the README table, the cloud-environment page — is either derived from it or
  checked against it by `make versions` (`scripts/checks/supported-versions.py`), a new required
  Definition-of-Done criterion. `--latest` asks the Elastic registry whether the pins are still
  the newest patches and reports an unreachable registry as *unknown* rather than as agreement.
  Adding a line requires a dated decision about the **oldest** supported line — the gate rejects a
  set whose oldest line is not recorded as deliberately `kept` — so "should the version we have
  supported longest still be supported?" is a question the repository forces someone to answer
  rather than one that goes unasked. Policy, procedure, criteria and the decision record are in
  [Kibana version support](docs/source/development/version-support.md); the design chain behind it
  is under `docs/superpowers/`.

- **A Claude Code cloud environment for release-compatibility research and maintenance.**
  `scripts/cloud-setup.sh` is the environment's setup script: it installs `gh` and pre-pulls the
  Elasticsearch, Kibana, and APM images for every version in `KIBANA_PY_STACK_VERSIONS`
  (default `9.5.1 9.4.3`) so the platform's filesystem snapshot carries them into later sessions.
  It is written to the two constraints the platform imposes — it always exits zero, since a
  non-zero exit fails session start, and it bounds all pulls with a wall-clock deadline
  (`KIBANA_PY_PULL_BUDGET`, default 210s), since overrunning roughly five minutes means no
  snapshot is built and every session re-pulls. Whatever the deadline clips is pulled on demand
  inside the session instead. The script tees its own run to
  `/var/log/kibana-py-cloud-setup.log`, which the snapshot carries, because its stdout is
  unreachable from a later session and the budget is exactly the kind of claim that has to be
  measured rather than asserted. [Cloud Development
  Environment](docs/source/development/cloud-environment.md) records the environment's exact
  configuration, including the one setting that is easy to get wrong: every stack image comes
  from `docker.elastic.co`, which is **not** on the platform's default network allowlist, so the
  environment must use Custom network access naming that host.

- **`scripts/cloud-session-start.sh`, wired as a `SessionStart` hook in
  `.claude/settings.json`.** The environment cache is a filesystem snapshot: it carries the
  images the setup script pulled, but not the daemon that pulled them, and PID 1 on the session
  VM is a Firecracker init shim rather than systemd, so nothing starts one. Without this hook
  every session after the first finds no Docker daemon and `ci-stack-up.sh` fails. The script
  exits at its first line unless `CLAUDE_CODE_REMOTE` is `true`, so local sessions are
  unaffected; it is a no-op on a contributor's machine.

- **`attribution.sessionUrl: false` in `.claude/settings.json`.** Claude Code otherwise appends a
  `Claude-Session: https://claude.ai/code/session_...` trailer to every commit made from a web or
  Remote Control session. This repository is public and git history is permanent, so that
  published a stable per-session identifier, tied to the author's account, in exchange for
  nothing a reader can use — the link only opens for the account that created it. Turning it off
  at the project level covers everyone working in this repo. `Co-Authored-By` attribution is
  unaffected and still appended.

### Changed

- **`local-stack.sh` now trusts an intercepting proxy's CA too, from the same source as
  `scripts/ci-stack-up.sh`.** The overlay was applied by the CI bring-up path and not by the
  local one, which `make stack-start`, `make test-integration` and the Definition-of-Done gate
  all use. Where container egress is intercepted, the local path therefore produced a stack that
  looked healthy — containers up, `/api/status` available — but whose Kibana could not make an
  outbound HTTPS call, so every Fleet/EPM test failed against it while the same tests passed
  under `ci-stack-up.sh`. Upstream `elastic-start-local/start.sh` runs a bare `docker compose up`
  that no `-f` flag can reach, so the overlay is injected through `COMPOSE_FILE` for that one
  invocation. The detection itself moved to `scripts/proxy-ca.sh` and is sourced by both scripts,
  because a rule that held in one of two places is what produced this. With no CA on disk — a
  GitHub runner — the compose invocation is unchanged.

- **The client now supports two Kibana minor lines at the latest patch of each — 9.5.4 and
  9.4.7 — and the release gate blocks on both.** Supported and release-gated are the same list
  by construction: the set is declared once in `kibana/_compat.py`, and both `integration-probe`
  and the release gate build their matrix from it, so a line the gate does not run cannot be
  claimed in the README. The nine integration tests that previously passed on 9.4 and failed on
  9.5 now pass on both; the client absorbs the differences additively (see *Added* below). Both
  pins were run live end to end and the result captured in
  `docs/evidence/multi-version-9.4.5-9.5.2.md`. The pins moved forward once more before
  release, from 9.5.2/9.4.5 to 9.5.4/9.4.7; what that move measured is in
  `docs/evidence/multi-version-9.4.7-9.5.4.md` and in the entry below.

- **Four Fleet routes answer differently on 9.4.7 and 9.5.4 than they did on 9.4.5 and 9.5.2,
  and the client now documents what each one does.** The changes arrived on both supported
  lines at once, so they are not a divergence the compatibility layer absorbs — no caller code
  needs a version branch, but caller code that relied on the old answers does need to know:
  `fleet_agents.get_uploads()` raises `NotFoundError` for an unknown agent id instead of
  returning an empty list; `fleet_policies.delete_agentless_policy()` raises `NotFoundError`
  for an unknown id instead of echoing it back with 200;
  `fleet_enrollment.rotate_message_signing_key_pair()` requires superuser and refuses an
  API-key-authenticated request with 403; and `fleet_epm.install_package_by_upload()` refuses an archive whose
  package name exists in the registry or as a bundled package (400) and rate-limits repeated
  uploads (429). All four were measured against all four patches on one machine on one day —
  the old pins still show the old behaviour, so these are properties of the new patches.

- **`scripts/ci-stack-up.sh` overlays `elastic-start-local/docker-compose.proxy-ca.yml` when a
  proxy CA is present**, giving Kibana `NODE_EXTRA_CA_CERTS` so it trusts an egress gateway that
  re-terminates container TLS. Where container egress is transparently intercepted — a Claude
  Code cloud session, a corporate MITM gateway — Kibana otherwise rejects every outbound HTTPS
  call with `self-signed certificate in certificate chain`, which fails every Fleet/EPM
  integration test. The overlay is applied only when the CA file actually exists (path
  overridable with `KIBANA_PY_PROXY_CA`), so CI, where nothing intercepts egress, runs the same
  compose invocation as before. Verified on 9.5.1 and still green on 9.5.2: the 21 registry-blocked tests across
  `test_fleet_epm_integration.py`, `test_fleet_policies_integration.py` and
  `test_entity_analytics_integration.py` went from failing to 54 passed. Elasticsearch's own
  outbound calls are still untrusted — the JVM needs a `keytool` import rather than a PEM, and
  no test depends on that path; documented rather than fixed.

- **`scripts/ci-stack-up.sh` now honors an `ES_LOCAL_VERSION` already present in the
  environment**, so a caller can provision the stack on another version without editing a tracked
  file: `ES_LOCAL_VERSION=9.5.1 ./scripts/ci-stack-up.sh`. The value is captured before
  `elastic-start-local/.env` is sourced (which would otherwise overwrite it) and written back into
  that file, because Compose reads `.env` from its own directory. With the variable unset, or set
  to the same value the template pins, behavior is unchanged and nothing is logged. This is what
  lets one session run the same integration selection against two stack versions and diff the
  results, rather than inferring compatibility from release notes.

## [0.5.0] - 2026-08-03

### Changed

These are backward-incompatible: caller code that previously succeeded can now
raise, and one OTLP default changes destination. This is why the release is a
minor bump rather than a patch -- `~=0.4.2` or `^0.4.2` would have admitted a
patch automatically.

- **A scheme-less host string no longer silently routes traffic to
  `localhost`.** `_build_node_configs` (`kibana/_sync/client/__init__.py`,
  shared by `AsyncKibana` via import) parsed host strings with `urlparse`,
  which mis-parses a scheme-less string like `"myhost:5601"` into
  `scheme='myhost', host='localhost', port=5601` — so `Kibana("myhost:5601")`
  silently sent every request to `localhost` with a bogus scheme and path
  prefix instead of failing
  ([#71](https://github.com/pedro-angel/kibana-py/issues/71)). A string host
  whose parsed form has no scheme or no hostname (e.g. `"myhost:5601"`,
  `"myhost"`, `"http://"`, or `"://"`) now raises a `ValueError` naming the
  offending input and the expected form (`http://host:port` or
  `https://host:port`) before any transport is built. The check parses first
  and inspects the result — a plain substring check for `"://"` would still
  let `"http://"` (empty host) and `"host/path?q=a://b"` (`://` appearing
  outside the scheme separator) through. The fix rejects rather than guesses
  a default scheme, since silently assuming `http://` would surprise TLS
  deployments; valid `http://`/`https://` strings (including odd-but-parsable
  schemes), dict hosts, and `cloud_id` are unaffected.

- **Request-body JSON semantics diverged between the stdlib and orjson serializer
  backends** ([#79](https://github.com/pedro-angel/kibana-py/issues/79)). `kibana/serializer.py`
  picks one of the two at import time depending on whether `orjson` is installed, and,
  pre-fix, they disagreed on two things: NaN/Infinity/-Infinity floats, and `uuid.UUID`
  values. **NaN/Infinity (both backends):** a non-finite float anywhere in a body now
  raises the identical `kibana.exceptions.SerializationError` (the package's existing
  serialization exception type), with the identical message, on both backends, instead
  of stdlib's invalid-JSON tokens `NaN`/`Infinity`/`-Infinity` (a live Kibana 400s on
  those) or orjson's silent `null` substitution (undetectable data loss). Stdlib:
  `JSONSerializer.dumps` now passes `allow_nan=False`. orjson has no native option for
  this (confirmed against orjson 3.11.9; open upstream request `ijl/orjson#170`), so a
  new `_reject_non_finite_floats` walk runs before `orjson.dumps` and raises the same
  exception — walking not just `dict`/`list` (including subclasses, which orjson
  serializes transparently) but also plain `tuple` (exact type only — a `tuple`
  *subclass* like `namedtuple` is deliberately left unwalked, since orjson rejects any
  tuple subclass outright as an unsupported type; walking into one would have produced
  a misleading "bad float" instead of that correct error), `dataclasses.dataclass`
  instances, and `enum.Enum` members, both of which orjson serializes natively with
  zero opt-in and would otherwise still silently null a non-finite value inside; stdlib
  has no such native support for dataclasses/Enum and keeps raising its own `TypeError`
  for them, which is unrelated, pre-existing, and out of scope. The walk uses a
  permanent, `id()`-keyed visited set for every container it starts expanding — a
  self-referential body used to hang the walk forever (orjson's own cycle detection
  never got the chance to fire, since this walk runs first and previously had no cycle
  protection of its own); the same visited set also makes a DAG (shared sub-object
  reachable via multiple paths) linear instead of exponential. Stdlib's own
  `except ValueError` used to mislabel any `ValueError` — including its own circular-
  reference detection and a `UnicodeEncodeError` from encoding a lone surrogate
  character — as the non-finite-float message; it now only does that for the actual
  out-of-range-float error (matched by **prefix**, not exact equality — CPython 3.12+
  appends the offending value's `repr` to this specific stdlib message, e.g.
  `"...compliant: nan"`, which an exact-equality check missed; confirmed across
  3.11/3.12/3.13/3.14 via `make test-python-matrix`) and wraps anything else honestly
  with its own message. The message this project raises is always the canonical
  constant regardless of which CPython version's wording triggered the match, so the
  cross-backend message-identity guarantee holds across supported Python versions too.
  Measured at ~262% CPU overhead / ~16.4µs absolute on a representative ~9KB body —
  accepted because the absolute cost is noise against real request latency, guarded
  orjson (~22.8µs) is ~1.7x faster than the stdlib fallback this project already ships
  when orjson isn't installed (~39.5µs), and silently losing a caller's NaN/Infinity
  value on the majority backend is exactly the defect this issue exists to remove (full
  measurements, two unplanned regressions found and fixed along the way — a
  dataclass/Enum performance regression and this round's cycle/error-honesty/tuple-
  subclass fixes — a numpy probe, and the decision record are all in
  `docs/evidence/serializer-parity-79.md`). **UUID (both backends):**
  `JSONSerializer._default` gained a `uuid.UUID` case (serializing to the canonical
  string form, `str(obj)`), matching orjson's pre-existing native handling — a UUID
  value anywhere in a body now serializes identically regardless of which backend is
  active, pinned by a cross-backend equality test and confirmed live (a real space
  create with a UUID-valued field, accepted by Kibana on both backends, fetched back
  byte-identical).

- **`close()` on both clients now translates and re-raises transport-layer close
  failures instead of swallowing them** ([#84](https://github.com/pedro-angel/kibana-py/issues/84),
  found by the 2026-07-31 adversarial deep review, code-quality lens). **Behavior
  change:** `Kibana.close()` / `AsyncKibana.close()` (and the space-scoped clients,
  which delegate to them) used to catch bare `Exception` around
  `self._transport.close()` and only log a WARNING — a close failure (a leaked
  connection or socket) was invisible to the caller, and unlike the request path
  (aligned in 0.4.1), it was never translated to a `kibana.exceptions` type. `close()`
  now wraps the transport close call in the same
  `kibana.exceptions.translate_transport_errors()` the request path already uses, so
  a transport-layer close failure surfaces as the matching `kibana.exceptions` type
  (`ConnectionError`, `ConnectionTimeout`, `SSLError`, `SerializationError`,
  `TransportError`) with `.message` set and the original `elastic_transport`
  exception preserved as `__cause__` — and any other, non-transport exception is no
  longer caught at all, so it propagates as-is (same "translate-or-propagate"
  convention the request path already follows). Callers that relied on the old
  best-effort swallow and want that behavior back can wrap the call in
  `contextlib.suppress(kibana.exceptions.TransportError,
  kibana.exceptions.SerializationError)` — both are required: `SerializationError`
  subclasses `KibanaException` directly, not `TransportError`, so `TransportError`
  alone does not suppress it. `__enter__`/`__exit__`
  and `__aenter__`/`__aexit__` are unchanged — they still just delegate to
  `close()`/`await close()`, matching `elasticsearch-py`'s own `Elasticsearch.__exit__`,
  which has no masking-avoidance of its own either; if the `with`/`async with` body
  already raised and `close()` now also raises, Python's ordinary implicit exception
  chaining keeps both (the body exception as `__context__` of the `elastic_transport`
  source exception, itself the `__context__`/`__cause__` of the translated one) rather
  than silently dropping either.

- **A malformed `space_id` now fails the same way in async as in sync: locally,
  with no request and nothing cached.** Sync checks the id's *format* before
  anything else, so `client.slos.get(slo_id="x", space_id="Bad Space!")` raised
  `InvalidSpaceIdError` immediately. Async checked the space's *existence*
  first: the same call issued a real `GET /api/spaces/space/Bad%20Space%21`,
  raised `SpaceNotFoundError` — the wrong exception for an id that could never
  name a space — and cached the malformed key as "missing" for the 300 s TTL
  ([#74](https://github.com/pedro-angel/kibana-py/issues/74)).
  `_maybe_validate_space` now validates the format first and unconditionally, so
  every async namespace raises `InvalidSpaceIdError` with zero requests and an
  untouched cache. Four namespaces (`connectors`, `data_views`, `ml`,
  `saved_objects` — 42 methods) built the space-scoped path before validating,
  the opposite order from the other 28; all 580 space-scoped async methods now
  validate first. `Kibana.space()` / `AsyncKibana.space()` also honor the
  `InvalidSpaceIdError` their docstrings always promised, raising before any
  request and regardless of `validate=` — so a bad id can no longer seed the
  space cache either. Valid space ids, and the exceptions raised for spaces that
  merely do not exist, are unchanged.

- **A missing gRPC OTLP exporter now fails loudly instead of silently.** With
  the above fix, "SDK present, gRPC exporter absent" became a newly-reachable
  state — previously `import kibana` itself crashed first, so this path never
  ran. `_create_otlp_exporter` gained an explicit `GRPC_EXPORTER_AVAILABLE`
  check on the gRPC path (mirroring the pre-existing HTTP check), so
  requesting `protocol="grpc"` in that state now raises a clear `ImportError`
  naming the missing package, instead of letting `OTLPSpanExporter` be `None`
  and raising an opaque `TypeError: 'NoneType' object is not callable` that
  the broad exception handler in `_create_otlp_exporter_with_error_handling`
  would mask as a generic "APM configuration error". This is what delivers
  #68's stated outcome — "OTEL simply runs without the gRPC exporter" — as an
  honest, diagnosable failure for the one signal that needs it, rather than a
  silent mismatch for callers who explicitly asked for gRPC.

- **`configure_opentelemetry(protocol="http/protobuf")` now actually reaches the
  APM server instead of 404/405ing on every span.** Two compounding defects:
  (1) the OTLP/HTTP exporter got the raw configured (or default) endpoint
  verbatim — no `/v1/traces` resource path — so spans POSTed to the bare root
  and the APM server rejected them (`405 Method Not Allowed`), while log
  forwarding's `_get_log_endpoint` already appended `/v1/logs` correctly, so
  traces silently dropped while logs worked; (2) when no endpoint was
  configured, the default was always the gRPC port `:4317`, even for
  `http/protobuf`, which needs `:4318`
  ([#77](https://github.com/pedro-angel/kibana-py/issues/77)). A new
  `_get_trace_endpoint` helper (mirroring `_get_log_endpoint`) now appends
  `/v1/traces` for `http/protobuf` endpoints that don't already have a signal
  path, and the no-endpoint-configured default is now protocol-aware (`:4318`
  for `http/protobuf`, `:4317` for `grpc`) for both traces and log forwarding,
  which shares the same default-endpoint computation. The "does it already
  have the path" check is anchored to the end of the path (`_get_signal_endpoint`,
  a shared core now used by both `_get_trace_endpoint` and `_get_log_endpoint`),
  not a bare substring match, so an endpoint that merely contains `/v1/traces`
  or `/v1/logs` mid-path (e.g. behind a gateway route) still gets the real
  signal path appended instead of being wrongly treated as already-correct.
  `configure_opentelemetry`'s `protocol` argument is now case-normalized, and
  an unrecognized value logs a warning instead of silently picking a default.
  The check and append both operate on the URL's *path* component only (via
  `urllib.parse.urlsplit`/`urlunsplit`), so an endpoint with a query string or
  fragment (e.g. `http://h:8200?token=x`) still gets the signal path inserted
  into the path — not appended after the query — and query/fragment are
  preserved unchanged. gRPC endpoints and already-correct explicit endpoints
  (with or without a trailing slash, already ending in `/v1/traces`, or
  carrying a query string/fragment) are unaffected.

### Fixed

- **Response bodies logged at DEBUG were never redacted, so secrets a Kibana
  endpoint echoed back appeared in logs in cleartext**
  ([#102](https://github.com/pedro-angel/kibana-py/issues/102)). `_process_response`
  rendered the body with a bare `str(response.body)` in both the sync and async
  clients. Request bodies had been redacted since #78 (dicts) and #92
  (lists/tuples), so a caller could reasonably read DEBUG logging as safe — while
  `saved_objects.bulk_create`, which returns the objects it just created with
  their attributes, handed the caller's own credential straight back into the log.
  Response bodies now go through the same machinery, with the same depth cap and
  fidelity policy: mappings and sequences are traversed and their sensitive keys
  replaced with `[REDACTED]`, while non-secret fields are preserved. Redaction
  runs on the object **before** rendering, so the 500-character truncation can
  never emit an unscrubbed prefix; the cap and its `... [truncated]` suffix are
  otherwise unchanged. **Behavior change:** a `bytes` response body now logs as
  `<N raw bytes>` instead of its content — there is no structure to redact in an
  opaque blob, and an export endpoint can return NDJSON carrying credentials.
  This matches what the request side already does for a raw body. A `str` body
  (from `TextApiResponse`) logs as before. The error branch (`status >= 400`)
  logged only the extracted message and is unchanged. Verified live against a
  real `bulk_create`: the same response that previously rendered
  `'password': 'hunter2-live-battletest'` now renders `'password': '[REDACTED]'`
  with the non-secret `title` intact — evidence in
  `docs/evidence/redact-response-bodies-102.md`.

- **The `vocabulary_conformant` gate and the `checks` CI job both pointed at a
  script that no longer exists.** Dev-facing only — no shipped code changed.
  De-vendoring the methodology pack removed `skills/`, which was correct for the
  23 skill documents an agent reads from a user-level tier, but that same folder
  also held `vocabulary-conformance.sh` and its manifest — a program executed by
  `make dod` and by `.github/workflows/checks.yml`, not a document. Both callers
  were left invoking a deleted path (`exit 127`), so the local gate NO-GO'd and
  the CI job would have failed on the first push. The checker is now consumed the
  same way every other executable control is: as a pinned `git-controls-starter`
  hook (`vocabulary-conformance`, added there in v1.4.0), with the manifest
  travelling alongside it rather than being vendored per repo. A new `make
  vocabulary` leaf gives the DoD gate its own criterion and fails loudly if the
  hook is ever dropped from `.pre-commit-config.yaml`; the dedicated CI step is
  gone because `pre-commit run --all-files` now covers it. The starter pin also
  moves `v1.2.0` → `v1.4.0`, picking up the pending v1.3.0 (layered security
  scanning; the four sibling control scripts gained one `shellcheck disable`
  comment each and are otherwise unchanged).

- **Removed `.github/workflows/methodology-sync.yml`.** Its weekly `rsync
  --delete` restored `skills/`, `AGENTS.md`, and `CLAUDE.md` from upstream — it
  would have re-vendored exactly what the de-vendoring removed. It had also been
  failing every scheduled run since 2026-07-13 (`GitHub Actions is not permitted
  to create or approve pull requests`), so no sync has landed since 2026-07-10.
  The same repository setting still blocks `pre-commit-autoupdate.yml`, which is
  why this change bumps the starter pin by hand.

- **`TestImportGuardMatrix`'s "must stay quiet" assertions could fail on a benign
  gRPC fork diagnostic, not a real kibana-py warning**
  ([#100](https://github.com/pedro-angel/kibana-py/issues/100)). Dev-facing only —
  no shipped code changed. `tests/unit/test_observability.py`'s
  `TestAPMServerIntegration.test_create_otlp_exporter_grpc_protocol` creates a
  real, unmocked `grpc.insecure_channel` (via `_create_otlp_exporter`); under
  `pytest-randomly`, that test can land shortly before `TestImportGuardMatrix`'s
  strict-empty-stderr cases in the same pytest process. Every later
  `subprocess.run()` call in that process — exactly what
  `_run_with_blocked_imports` performs, and which takes the classic POSIX
  `fork()`+`exec()` path since `close_fds` defaults to `True` — re-enters gRPC's
  process-wide `pthread_atfork` machinery in the forked child, which occasionally
  logs an informational diagnostic (`ev_poll_posix.cc:593] FD from fork parent
  still in poll list: ...`) straight to the inherited stderr fd before the child
  has even exec'd into the probe script, landing in that subprocess's captured
  output and failing `result.stderr == ""`. Reproduced deterministically locally
  (Python 3.12, `--randomly-seed=2442198158` against the full `tests/unit/`
  suite — a small isolated slice preserving the same relative order did not
  reproduce it, only the full-scale run did). This is gRPC's POSIX `poll()`
  backend (`ev_poll_posix.cc`, used because macOS has no epoll), **not** the
  Linux-specific `epoll1` backend issue #100 originally assumed for this
  sighting — correcting that specific attribution. Checked directly against
  the compiled `grpcio` extension: the matched text appears only alongside
  `ev_poll_posix.cc`, never `ev_epoll1_linux.cc`, so the fix is scoped to the
  backend actually observed and is not claimed to also cover an unverified,
  possibly differently-shaped Linux/`epoll1` diagnostic — #100's originally
  scoped Linux seed-loop gate stands unchanged. Fixed by having
  `_run_with_blocked_imports` strip only this one, narrowly-anchored benign
  pattern from captured subprocess stderr before returning — every other stderr
  assertion in the file (corrupted-install warnings, `-W error` survival, etc.)
  is unaffected and still sees everything else verbatim. `GRPC_VERBOSITY=ERROR`
  was probed as an alternative and confirmed to suppress gRPC's own C-core log
  lines, but only when set in the *parent* process before gRPC initializes —
  setting it in the subprocess's `env=` (as one might first reach for) cannot
  work, architecturally: the diagnostic is written by the forked child before
  `execve()` applies the new environment. Session-wide env is broader in scope
  than the anchored stderr filter for no added benefit, so it was not adopted.
  Evidence, the full investigation, and the seed-pinned RED/GREEN transcripts:
  `docs/evidence/grpc-fork-noise-100.md`.

- **A TOP-LEVEL LIST request body bypassed DEBUG-log redaction entirely**
  ([#92](https://github.com/pedro-angel/kibana-py/issues/92), sibling of
  [#78](https://github.com/pedro-angel/kibana-py/issues/78)). `perform_request`
  (both `kibana/_sync/client/_base.py` and `kibana/_async/client/_base.py`) only
  called `_redact_body_secrets` when `isinstance(body, dict)`; a body shaped as a
  bare list — `saved_objects.bulk_create`/`bulk_get`/`bulk_resolve`/`bulk_update`/
  `bulk_delete` and `synthetics.bulk_create_params` all send one — fell through to
  the `elif body is not None` branch and was logged as `<%d raw bytes>` (actually
  counting top-level elements, not bytes) instead of being redacted at all, so a
  `secrets`/`password`/`token`/`api_key`/`apikey` key inside any element skipped
  redaction outright rather than being caught by the existing dict/list-recursion
  logic #78 shipped. Fixed by adding an `elif isinstance(body, (list, tuple))`
  branch to both trees' `perform_request` that reuses the existing
  `_redact_body_secrets_sequence` machinery unchanged — same shared recursion
  depth cap, same plain-`list`/`tuple`-only fidelity policy, no new traversal
  logic. A live probe against a running Kibana (`saved_objects.bulk_create` with a
  `password`-keyed attribute on a `dynamic:false`-mapped `url`-type object, so the
  create genuinely succeeds instead of being rejected by strict-mapping
  validation) confirmed the pre-fix DEBUG log showed only `<1 raw bytes>` and the
  post-fix log shows the full list with `'password': '[REDACTED]'` alongside the
  untouched non-sensitive fields, on both the sync and async client.

- **`tests/unit/test_observability.py::TestLogForwardingSetup::test_setup_log_forwarding_success`
  no longer risks permanently corrupting every other test's logging under
  `pytest-randomly`** ([#91](https://github.com/pedro-angel/kibana-py/issues/91),
  tracked further by [#100](https://github.com/pedro-angel/kibana-py/issues/100)). Dev-facing
  only — no shipped code changed. The test patched `logging.getLogger` as a
  *decorator*, which `unittest.mock` starts before the test body runs and, for stacked
  decorators, starts bottom-up (confirmed empirically, not assumed) — so it activated
  before any of the test's six other `@patch("kibana.observability.*")` decorators
  resolved their own targets. If this test happened to land first in the whole pytest
  session (empirically ~1-3% of seeds — see the evidence doc for the derivation), one
  of those six decorators' target resolution — not the test's own `from
  kibana.observability import _setup_log_forwarding` line, confirmed by probing
  `sys.modules` at body-entry: already imported by then — triggered the real,
  one-time `import kibana.observability`, and with it every OTel/grpc submodule
  `kibana/observability/_imports.py` conditionally pulls in binding its own
  module-level `logger = logging.getLogger(__name__)`, while `logging.getLogger` was
  mocked. Every one of those loggers rebound permanently to a `Mock` (including
  kibana-py's own `kibana.observability` logger). Python never re-runs a cached
  module's top-level code, so every later test in the same run that asserted on real
  logging/caplog output from any of those loggers then failed — 20 unrelated-looking
  failures across five other test classes, deterministically reproducible with
  `--randomly-seed=33` (also `=66`/`=68`/`=105`) pre-fix, and the same mechanism behind
  PR #90's disclosed one-off "20 failures that never recurred" anomaly. Fixed by
  removing `logging.getLogger` from the decorator stack and scoping it to a `with`
  block around just the call under test — so it is never mocked during any of the
  seven import-triggering events, regardless of run order — matching the pattern
  already used by the neighboring `test_cleanup_log_handlers` /
  `test_cleanup_survives_a_logger_created_during_the_sweep` in the same file.
  `TestImportGuardMatrix` itself (the class issue #91 originally named) did not
  reproduce a failure in a 210-configuration hunt (seeds 1–150 on 3.11 + seeds 1–40 on
  3.14 + 20 rounds of adversarial ordering, all green both before and after this fix)
  — its subprocess-isolated design has no path back into this parent-process
  mechanism; the platform-specific gRPC-fork-safety hypothesis for that class's
  originally reported symptom is carried forward, untested on Linux, by #100. Evidence,
  full hunt log, and the seed-loop verification: `docs/evidence/import-guard-flake-91.md`.

- **APM connectivity probe (`validate_apm_server_availability` /
  `configure_opentelemetry(validate_endpoint=True)`) is now dual-stack and
  time-bounded, including DNS resolution** ([#83](https://github.com/pedro-angel/kibana-py/issues/83),
  found by the 2026-07-31 adversarial deep review, code-quality lens). The probe used a raw
  `socket.AF_INET` socket, so an IPv6-only APM host always failed validation —
  silently disabling telemetry against a server that was actually reachable — and its
  retries could block the synchronous `configure_opentelemetry` call for up to ~18s
  against an endpoint that hangs instead of refusing the connection. Now uses
  `socket.create_connection` (resolves via `getaddrinfo`, honors `/etc/hosts`, tries
  every address family the host resolves to) and hard-caps the total wall-clock time
  across all attempts and backoff sleeps at 5s (`_PROBE_TOTAL_BUDGET_SECONDS` in
  `kibana/observability/_validation.py`) regardless of the `timeout`/`max_retries`
  arguments, so the configure path never stalls process startup for tens of seconds on
  an unreachable or IPv6-only endpoint. The 5s cap is a true wall-clock deadline enforced
  from the caller's side (each attempt runs on a background daemon thread the caller
  waits on with the remaining budget as its own timeout), not merely whatever
  `create_connection`'s own `timeout` kwarg happens to bound — that kwarg cannot cover
  `getaddrinfo`, which has no timeout of its own and can hang independently of it, so an
  unresponsive DNS resolver is bounded by the cap too, not just a refusing/hanging TCP
  connect. Public function contract unchanged (`validate_apm_server_availability`'s
  signature, return semantics, and `protocol` param are untouched).

- **`release.yml` hardening: direct integration dependency, PyPI-before-GitHub-release
  ordering, immutable pin comment**
  ([#82](https://github.com/pedro-angel/kibana-py/issues/82), found by the 2026-07-31
  adversarial deep review, release-hygiene lens). Logged under the
  [changelog policy](CONTRIBUTING.md#changelog-policy)'s release-pipeline-behavior
  carve-out: this changes release-pipeline **behavior** — job ordering and gating
  semantics, specifically what a *failed* release leaves behind — not a routine
  workflow tweak or pin bump, which is the carve-out's own dividing line. Three changes:
  1. `publish-pypi` and `publish-github-release` both now list `integration` directly in
     `needs:`, not only transitively through each other — a future edit to either job
     can no longer silently drop the release gate.
  2. **Publish order flipped: PyPI now publishes before the GitHub Release.**
     `publish-pypi` needs `[build, integration]`; `publish-github-release` needs
     `[build, integration, publish-pypi]`. Under the old order, a `publish-pypi` failure
     left a public tag + GitHub Release with no installable package — not hypothetical:
     CI runs for tags `v0.1.3` through `v0.1.8` (April 2026) each show
     `publish-github-release` succeeding while `publish-pypi` failed in the same run;
     those five releases were later deleted once `v0.1.9` shipped clean. PyPI-first makes
     that failure mode structurally impossible (`publish-github-release` no longer runs
     at all if `publish-pypi` fails); the inverse failure — PyPI succeeds, the GitHub
     Release step then fails — is cheap to recover from by simply re-running
     `publish-github-release`, since PyPI refuses a second upload of the same version but
     the GitHub Release step is idempotent. Verified before reordering: neither job
     consumes the other's outputs (both independently download the same `build`-uploaded
     `dist` artifact), so no coupling blocked the swap.
  3. The `pypa/gh-action-pypi-publish` pin's trailing comment was `# release/v1` — a
     moving branch the repo's `check-pin-comments-match` control explicitly cannot verify
     strictly (branch comments are noted, not failed). Resolved the pinned SHA
     (`ba38be9e461d3875417946c167d0b5f3d385a247`) against the GitHub API directly (not
     trusted from Dependabot metadata): it peels to tag `v1.14.1` exactly, so the comment
     is now `# v1.14.1` and the hook verifies it strictly instead of skipping it.

  `docs/source/development/release-process.md` and `PUBLISHING_GUIDE.md` (both mermaid
  diagrams, both jobs tables, and the recovery-guidance prose) updated to the new graph in
  the same commit. Gate: `actionlint` clean, `check-pin-comments-match` passes strictly
  (no more skipped pin), full pre-commit suite clean, `needs:` edges verified by direct
  YAML parse. Honest residual: the reordered pipeline cannot be fully battle-tested
  without a real tag push — first live validation is the next release; the lint and
  job-graph checks bound the risk in the meantime. Evidence:
  `docs/evidence/release-hardening-82.md`.

- **Docs: six drift items found by the 2026-07-31 release review**
  ([#81](https://github.com/pedro-angel/kibana-py/issues/81)). `docs/source/changelog.md`
  was missing the 0.4.1 and 0.4.2 entries entirely (it topped out at 0.4.0) — added,
  mirroring this file, and `docs/source/development/release-process.md` now also tells
  a releaser to update it (it is not generated from this file and drifts silently
  otherwise). `release-process.md` documented only 4 release-workflow jobs and claimed
  "CI does not run \[the integration suite\] (needs a Docker Elastic Stack)"; `release.yml`
  has had a 5th `integration` job gating publish via `needs: [build, integration]` since
  before this issue was filed, and `PUBLISHING_GUIDE.md` already documented it correctly
  — `release-process.md`'s mermaid diagram, jobs table, and pre-release checklist now
  match. `docs/source/user-guide/observability.md` documented a nonexistent
  `validate_apm_connection`; the real public function is
  `validate_apm_server_availability` (with a `protocol` parameter) — both call sites
  fixed. `installation.md` and `observability.md` claimed the `observability` extra
  installs 3 packages; `pyproject.toml` installs 5 (`opentelemetry-exporter-otlp-proto-http`
  and `opentelemetry-instrumentation` were undocumented) — both pages now list all 5.
  The `flaky` pytest marker's docstring implied an active quarantine and cited closed
  [#53](https://github.com/pedro-angel/kibana-py/issues/53); reworded to state the
  quarantine is currently empty (confirmed: no test in the tree carries
  `@pytest.mark.flaky`). Finally, this file gained an explicit changelog policy
  (also spelled out in `CONTRIBUTING.md`): user-facing and dev-facing tooling changes
  get an entry, pure CI-only plumbing does not — codifying the practice already visible
  in recent entries (e.g. the `make audit` self-heal fix above is logged even though
  it ships no package code, while the CI-only pip+setuptools-upgrade-sharing commit it
  builds on was not). Evidence, disposition, and the verification script output for
  each item: `docs/evidence/docs-drift-81.md`.

- **`make audit` never refreshed base build tools on an existing venv**
  ([#80](https://github.com/pedro-angel/kibana-py/issues/80)), a residual of
  [#67](https://github.com/pedro-angel/kibana-py/pull/67): that fix upgraded pip+setuptools
  in `make setup` and CI's per-job install via one shared script
  (`scripts/upgrade-base-build-tools.sh`), but `make audit` / the DoD `audit_clean` criterion
  ran against whatever `.venv` already existed, so the next setuptools advisory would
  re-create the exact 0.4.2 incident (CI green, local DoD NO-GO) on any long-lived venv. The
  `audit` leaf now runs the same shared script (with the same `PYTHON=$(VENV_BIN)/python`
  threading `make setup` uses) before `pip-audit`, so a stale venv self-heals on every
  `make audit` / `make dod` run instead of only at `make setup` — no second hand-synced
  upgrade line, still one source. Dev-tooling only: not shipped in the package, no CI change
  needed (CI never calls `make audit`; see `docs/evidence/audit-self-heal-80.md`).

- **Credentials nested inside a list-valued request-body field reached DEBUG
  logs in cleartext** ([#78](https://github.com/pedro-angel/kibana-py/issues/78)).
  `_redact_body_secrets` (`kibana/_sync/client/_base.py`, shared by the async
  client) recursed into dict values but not into list/tuple values, so a
  shape like `{"connectors": [{"secrets": {...}}]}` — a secrets dict living
  one level inside a list — was logged with the secret intact instead of
  `[REDACTED]`; only secrets nested directly under dict keys were ever
  caught. A live probe against a running Kibana confirmed the leak (the exact
  reproduction from the issue, sent as a real request body) before the fix
  and the redaction after it. A new `_redact_body_secrets_sequence` helper
  now recurses into list/tuple elements — dicts and nested lists/tuples
  recurse, scalars pass through unchanged. The function still returns a full
  copy and never mutates the caller's body; the redacted-key set and
  dict-recursion logic are unchanged.
  A code-quality review of the initial fix found two further defects, both
  fixed in the same PR: (1) the first version rebuilt a redacted list/tuple by
  casting back to the caller's exact type (`type(values)(...)`), which raised
  `TypeError: ...__new__() missing N required positional arguments` for a
  multi-field namedtuple and silently corrupted a single-field one (the whole
  element list accepted as that one field's value, wrapping a scalar in a
  list) — both crashing or corrupting a real request just because DEBUG
  logging was on. The redacted copy exists only for safe logging, never to
  round-trip the caller's exact type, so list/tuple values (namedtuples
  included) now always normalize to a plain `list`/`tuple`, matching the dict
  branch's pre-existing plain-`dict` rebuild (which already ignored `dict`
  subclasses like `OrderedDict`). (2) **neither recursion axis had a depth
  bound** — a request body nested roughly 1000 levels deep raised
  `RecursionError` out of `perform_request` whenever DEBUG logging was
  enabled, a pre-existing gap on the dict axis that predates this issue,
  now closed for both axes together. Both branches share one
  `_MAX_REDACTION_DEPTH` (20) via a new `_redact_nested_body_value` helper;
  past the cap a container is replaced with a `"<redaction depth limit>"`
  placeholder instead of being recursed into further, so a pathologically
  deep or adversarial body fails closed (a placeholder in the log) rather
  than aborting the request.

- **`configure_opentelemetry()` is now idempotent: repeat calls no longer stack
  log handlers, and reconfiguring actually takes effect instead of silently
  doing nothing** ([#76](https://github.com/pedro-angel/kibana-py/issues/76)).
  Three independent defects, all confirmed live against a local APM server:
  (1) `_config.py` *read* `_created_log_handlers` through the
  `kibana.observability` package attribute — a snapshot of the empty list taken
  at import time — but *wrote* the new handlers to `_logging`'s module global,
  so the cleanup branch never fired and every repeat
  `configure_opentelemetry(..., logs_enabled=True)` attached another
  `OTelLogHandler` to the "kibana" logger: N calls meant N copies of every log
  record shipped to the APM server (two configure calls produced two identical
  documents in `logs-apm*`), and the superseded handlers were never closed. The
  list is now read and written through its defining module only, and repeat
  calls close and detach the previous handlers before attaching new ones —
  measured as one handler and one indexed document after two calls. Mutable
  module state is no longer re-exported from `kibana/observability/__init__.py`
  at all, which is what made the split binding possible.
  (2) OpenTelemetry installs the global tracer provider exactly once per
  process and refuses every later `set_tracer_provider()`, so a second
  `configure_opentelemetry()` with a new endpoint built a provider and exporter
  that nothing ever reached, while still logging "OpenTelemetry configured" —
  spans kept going to the *first* endpoint (verified at the wire: after
  reconfiguring from a dead port to the live APM server, spans still hit the
  dead port and never arrived). Reconfiguration now applies: kibana-py
  registers one swappable span processor on the provider and swaps the
  exporters behind it, shutting the superseded ones down, so the next span
  leaves via the new endpoint. `KibanaInstrumentor.enable()` likewise rebinds
  its tracer when handed a different provider instead of returning early.
  Two things OpenTelemetry genuinely cannot change in-process are now reported
  rather than implied to have worked: a changed `service_name`/`resource` warns
  that resource attributes keep the values from the first configuration **for
  spans; forwarded logs pick up the new attributes** (log forwarding builds a
  fresh logger provider per call, so the two signals genuinely differ here),
  and a global provider already owned by another component warns that kibana-py
  is tracing through a provider of its own (its spans are still exported — that
  behavior is unchanged). The success line now distinguishes "configured" from
  "reconfigured" — following whether kibana-py itself had configured before,
  including when it never owned the global provider — and is only reached when
  something actually changed.
  (3) `KibanaInstrumentor.get_instance()` was an unsynchronized check-then-set
  singleton: racing threads each built their own instrumentor and any
  `enable()` applied to a loser was silently discarded (16 of 16 threads got
  distinct instances with the constructor window widened). It now uses
  double-checked locking.
  Two further guarantees close the same failure mode from the other side. A
  configuration that creates **no** span exporter (an unrecognized `exporter`
  value — now type-checked, case-normalized and warned about — or a console
  exporter that failed to construct) is never applied: over a working
  configuration it would shut the running exporters down and report success,
  and over nothing at all it would still claim the process-global provider
  slot that OpenTelemetry fills exactly once, locking out the next call that
  does have exporters. Such a call now changes nothing at all — including its
  log-forwarding settings, which the warning says explicitly. And the
  provider/processor pair kibana-py tracks is published as a single value
  under a lock that also covers the decision to install, so concurrent
  `configure_opentelemetry()` calls can neither interleave into a mismatched
  pair (whose later reconfigurations would swap exporters into a processor
  registered on nothing) nor tear down a configuration published between one
  call's look and its leap. Concurrent first-time configuration converges on
  one installation, a provider that is shut down stops being tracked, and a
  superseded provider is shut down rather than left holding an atexit hook.

- **A missing or corrupted OpenTelemetry logs SDK no longer breaks log
  forwarding or `import kibana`.** `ConsoleLogExporter` was never bound in the
  logs `except`-branch of `kibana/observability/_imports.py`, so an install
  without the logs SDK did not degrade — it raised `ImportError` from inside
  `_setup_log_forwarding`, the same unbound-name defect as
  [#68](https://github.com/pedro-angel/kibana-py/issues/68)/[#70](https://github.com/pedro-angel/kibana-py/issues/70)
  deferred by one import; it is now bound to `None` like every other name in
  that branch. Separately, all six guards in that module now catch any
  exception, not just `ImportError`: a *missing* distribution raises
  `ImportError`, but a *corrupted or version-mismatched* one executes its
  module body and raises whatever that raises — `AttributeError` against a
  dependency that no longer exports a symbol, or `TypeError` out of generated
  protobuf code when protobuf and an exporter disagree — which previously
  propagated straight out of `import kibana` for every user of this client,
  whether or not they opted into observability. Those `try` blocks contain
  nothing but `import` statements, so the broad `except` can only absorb a
  broken third-party install. The two cases are no longer conflated in the
  logs either: a missing package stays a debug note that says how to install
  it, while a package that is present but fails to import now reports a
  **warning** saying exactly that, instead of advising an install that would
  not help — and reports it both through logging and, best effort, as a
  `RuntimeWarning`, since this package's own `NullHandler` suppresses
  logging's stderr fallback and an application that never configured logging
  would otherwise see nothing. Best effort because `warnings.warn` *raises*
  under `-W error`: a reporting channel must not be able to turn a degraded
  install into a failed `import kibana`, so when warnings are fatal the log
  line is what remains. All of it is pinned by the import-guard matrix
  ([#76](https://github.com/pedro-angel/kibana-py/issues/76) review follow-ups).

- **The sync/async parity guard can now see a mis-ordered or un-awaited space
  validation.** Its body normalizer deleted the `_maybe_validate_space`
  statement wherever it appeared, and unwrapped `await` before doing so, which
  made two real bugs structurally invisible to CI: the validate-after-build
  ordering above, and a dropped `await` — a bare
  `self._maybe_validate_space(...)` that never validates anything, exactly the
  regression PR #60 fixed — both of which passed the entire parity suite
  ([#75](https://github.com/pedro-angel/kibana-py/issues/75)). The fold now
  applies only to a genuinely awaited call standing immediately before the
  `_build_space_path` call for the same space; a dropped `await`, a swapped
  order, a detached check, or a check on a different space each fail as body
  drift. Verified by mutation: removing an `await` and restoring the old order
  each fail the suite, and the restored tree passes with no allowlist entry.

- **`spaces.create()` / `spaces.delete()` now invalidate the space-validation
  cache.** Space existence is cached for 5 minutes, but nothing ever cleared an
  entry: after `client.dashboards.get_all(space_id="team-a")` raised
  `SpaceNotFoundError` (caching the miss), a successful
  `client.spaces.create(id="team-a")` left the miss in place, so the same call
  kept raising `SpaceNotFoundError` for up to 300 s; symmetrically, a space
  deleted after a successful validation kept passing validation for the rest of
  the TTL ([#72](https://github.com/pedro-angel/kibana-py/issues/72)). Both
  `create` and `delete` now drop the affected space id from the cache after the
  request succeeds (sync and async), so the next space-scoped call re-validates
  against Kibana immediately. Space operations that cannot change whether a
  space exists — `update`, `copy_saved_objects`,
  `resolve_copy_saved_objects_errors`, `disable_legacy_url_aliases`,
  `get_shareable_references`, `update_objects_spaces` — deliberately leave the
  cache alone.

- **One space-validation cache per client instead of one per namespace, on a
  monotonic clock.** Each namespace client kept its own cache, so a single
  space was re-validated with a fresh `GET /api/spaces/space/{id}` once per
  namespace touched (up to ~40 duplicate lookups per client), and the TTL was
  measured with `time.time()`, letting an NTP step or DST change stretch or
  shrink a cached verdict ([#73](https://github.com/pedro-angel/kibana-py/issues/73)).
  The cache is now a single `SpaceValidationCache` created by the top-level
  `Kibana`/`AsyncKibana` client (`kibana/_space_cache.py`) that every namespace
  client — including sub-clients such as `alerting.rule`, every namespace of a
  `client.space(...)`-scoped client, and the clients `options()` returns —
  shares, measured with `time.monotonic()` (matching
  `kibana/_rate_limiter.py`). `client.space(...)` still checks the space against
  the server when it is constructed (a scoped client must fail on a space that
  has since disappeared) but now seeds the shared cache with the result instead
  of discarding it. One lookup per space per TTL window for the whole client,
  verified live: six namespaces → 1 lookup, and `client.space(X)` plus two
  namespace calls → 1 lookup (was 2). Default TTL (300 s) and all public
  behavior are unchanged; `_clear_space_cache()` still works and now clears the
  shared cache.

- **`import kibana` no longer crashes on a partial OpenTelemetry install.**
  `kibana/observability/_imports.py` imported the gRPC OTLP trace exporter
  unconditionally, and its except-branch never bound `OTLPSpanExporter` /
  `HTTPOTLPSpanExporter`, so having the OTEL SDK installed without
  `opentelemetry-exporter-otlp-proto-grpc` — even for callers that only export
  over OTLP/HTTP — raised `ImportError: cannot import name 'HTTPOTLPSpanExporter'
  from 'kibana.observability._imports'` all the way up through `import kibana`
  ([#68](https://github.com/pedro-angel/kibana-py/issues/68)). The gRPC and HTTP
  trace exporters are now each imported in their own guarded block, so either
  one being absent degrades only that exporter. Separately, the logs
  except-branch was unconditionally rebinding those same two trace-exporter
  names to `None`, silently clobbering a trace exporter that had already
  imported successfully whenever the (private) OTEL logs modules failed to
  import ([#70](https://github.com/pedro-angel/kibana-py/issues/70)); it now
  degrades only the logs-specific names.

## [0.4.2] - 2026-07-15

### Fixed
- **The async `TimelineClient` now validates space existence like the sync client.**
  Its 19 space-scoped operations built the space path but never called
  `_maybe_validate_space`, so an async caller targeting a nonexistent space
  silently proceeded instead of raising `SpaceNotFoundError` — even though the
  async docstrings advertised `validate_spaces` (default `True`). Each operation
  now `await`s the space-existence check before building the path, matching the
  sync twin and every other async namespace. Sync callers were unaffected
  ([#60](https://github.com/pedro-angel/kibana-py/pull/60)).

## [0.4.1] - 2026-07-12

### Fixed
- **Connection, timeout, TLS, and transport errors are now catchable through the
  public API.** The client documented `except ConnectionError / ConnectionTimeout
  / SSLError / TransportError`, but `elastic_transport` raised its own
  same-named-but-distinct classes that slipped past those handlers, so a dropped
  connection, request timeout, or TLS failure was uncatchable via
  `kibana.exceptions`. Transport-layer errors are now translated to the matching
  `kibana.exceptions` types (the original error is preserved as the exception
  cause), and `KibanaException` gained a uniform `.message` attribute across all
  exception types.
- **Space-existence checks no longer misfire or mis-cache.** `_validate_space_exists`
  and `_validate_space_on_creation` detected a missing space by string-matching
  error text under a broad `except Exception`, which (a) mislabeled unrelated
  400/403/500 errors as `SpaceNotFoundError` and broke on changed or localized
  Kibana messages, and (b) negatively cached the space as "missing" on any
  transient auth/network error for the whole cache TTL. They now catch the real
  `NotFoundError`; other errors propagate unchanged and are not cached.

## [0.4.0] - 2026-07-11

### Changed
- **Lowered the minimum supported Python from 3.14 to 3.11.** The previous
  `>=3.14` floor was a tooling/policy pin, not a runtime requirement: only two
  things actually needed 3.14 — unparenthesized `except A, B:` (PEP 758) and
  self/forward-reference annotations relying on 3.14's default-deferred
  evaluation (PEP 649). Both are now handled in-tree (the `except` clauses are
  parenthesized, and `from __future__ import annotations` is applied across the
  package), so the client runs unchanged on Python 3.11–3.14 — the full unit
  suite is verified identical across all four versions. `requires-python`, the
  classifiers, the mypy/black/ruff targets, and the CI test matrix were updated
  to match.

## [0.3.1] - 2026-07-07

### Fixed
- Examples: repaired a Python-2 `except` SyntaxError in `examples/utils.py` that broke
  `import utils` (and therefore every example) under Python 3.13 and earlier. (The
  unparenthesized form is actually valid on 3.14 via PEP 758; it is a `SyntaxError`
  only on 3.13 and older, which is what the project's tooling ran.)

### Changed
- Examples are now human-usable end-to-end: each run prints its results, then prompts to
  keep or delete the resources it created (`--cleanup` / `--no-cleanup` override; keep is the
  default, including non-interactively). Every resource is namespaced `kbnpy-<example>-<...>`
  so kept resources never collide across examples. Every resource-creating example uses an
  idempotent start — a stable caller-chosen id where the API allows one, otherwise a
  prefix-scoped cleanup of its own resources — so re-running a kept example **replaces** its
  own copy rather than accumulating duplicates, and never fails with a conflict. (The sole
  exception is `error_handling.py`, which creates a duplicate on purpose to demonstrate
  `ConflictError` handling.)

## [0.3.0] - 2026-07-07

Complete Kibana 9.4.3 Fleet and Security Solution REST API coverage on top of the platform surface: 15 new namespaces, 341 new endpoints (610 total across 39 namespaces), full sync/async parity, all verified live against Kibana 9.4.3 (Security AI namespaces exercised end-to-end through a local LM Studio OpenAI-compatible model).

### Added

#### Fleet namespaces (140 endpoints)
- `fleet` — Fleet setup, settings, per-space settings, health check, and permission check (7 endpoints).
- `fleet_agents` — Elastic Agents: list/get/update/delete, per-agent and bulk actions (reassign, unenroll, upgrade, migrate, privilege-level change, request diagnostics, rollback), action status/cancel, available versions, uploads, tags, and agent setup (33 endpoints).
- `fleet_policies` — agent policies (CRUD, copy, download, full policy, outputs, bulk get/delete), package policies (CRUD, bulk get/delete, upgrade + dry-run), and agentless policies (23 endpoints).
- `fleet_epm` — Elastic Package Manager: browse/install/update/uninstall packages (by name+version and by upload), bulk install/upgrade/uninstall/rollback with task-status polling, categories, stats, dependencies, package files, Kibana/rule/datastream assets, custom integrations, input templates, transform authorization, and data streams (37 endpoints).
- `fleet_outputs` — outputs (Elasticsearch/Kafka/remote-ES/logstash) with health, Fleet Server hosts, proxies, agent binary download sources, remote synced integrations status, and cloud connectors (29 endpoints).
- `fleet_enrollment` — enrollment API keys, service tokens, Logstash API keys, uninstall tokens, message-signing key rotation, and Kubernetes manifest/download (11 endpoints).

#### Security Solution namespaces (201 endpoints)
- `detection_engine` — detection rules (CRUD, find, bulk actions, preview, import/export), prepackaged rules status/install, alerts index management, signals search/status/tags/assignees, tags, privileges, and legacy signals migrations (25 endpoints).
- `exception_lists` — exception lists and items (CRUD, find, duplicate, import/export, summary), shared exceptions, rule exceptions, and endpoint exceptions (`endpoint_list`) (22 endpoints).
- `lists` — value lists and list items (CRUD, find, index management, import/export) and privileges (18 endpoints).
- `timeline` — timelines (CRUD, list, resolve, copy, drafts, favorite, import/export), notes, pinned events, and prepackaged timelines (17 endpoints).
- `endpoint` — endpoint metadata, response actions (isolate/release, kill/suspend process, running processes, get-file, execute, scan, memory dump, run script, upload, cancel), action status/details/file downloads, policy responses, protection-updates notes, and the scripts library (29 endpoints).
- `entity_analytics` — asset criticality, risk-score engine, entity store (install/status/start/stop/entities/resolution), privileged-user monitoring (engine, users, CSV), privileged-access detection (PAD), and watchlists (42 endpoints).
- `osquery` — osquery packs, saved queries, and live queries with results (14 endpoints).
- `security_ai_assistant` — AI Assistant conversations, prompts, anonymization fields, knowledge base (status/setup/entries), and chat completion (21 endpoints).
- `attack_discovery` — AI attack discoveries, generations (list/get/dismiss), schedules (CRUD, find, enable/disable), and on-demand generation (13 endpoints, technical preview).

#### Notes on live behavior
- All 15 namespaces ship live-verified integration tests. Endpoints whose happy path requires infrastructure the dev stack lacks (an enrolled Elastic Agent, an enrolled Elastic Defend endpoint, a cloud account, a reachable remote cluster) are still exercised live against their semantic error responses — asserting the server's actual message so a routing regression cannot pass silently — and fully unit-tested for request shape.
- Numerous spec/live discrepancies observed against Kibana 9.4.3 are documented in the method docstrings (for example: Fleet space-settings rejecting `-` in namespace prefixes; Logstash API-key creation requiring basic auth; Timeline `_copy`/`_import` using POST/multipart rather than the documented GET/JSON; the detection-engine `enabled` field not being editable via PATCH; the attack-discovery `schedules/_find` page off-by-one; the `.gen-ai` connector requiring the full `/chat/completions` URL).

### Changed
- The `Kibana`, `AsyncKibana`, `SpaceScopedKibana`, and `AsyncSpaceScopedKibana` clients now eagerly wire the 15 new Fleet and Security Solution namespaces alongside the existing platform namespaces.

## [0.2.0] - 2026-07-03

Complete Kibana 9.4.3 platform REST API coverage: 24 namespaces, 269 endpoints, full sync/async parity, all verified live against Kibana 9.4.3.

### Added

#### New Kibana Dashboards & Visualizations HTTP APIs (headline)
- **Dashboards API** (`client.dashboards`, technical preview in 9.4): search, create, get, upsert (`PUT` create-or-replace), and delete dashboards using Kibana's new flat dashboard data model — panels, sections, filters, queries, time ranges, tags, pinned panels, and access control.
- **Visualizations API** (`client.visualizations`, technical preview in 9.4): create, get, update/upsert, search, and delete Lens visualizations.

#### New namespaces
- `agent_builder` — agents, tools, conversations, converse (sync and streaming), MCP server, and A2A protocol (37 endpoints).
- `apm` — agent configurations, agent keys, deployment annotations, and RUM source map upload/list/delete.
- `cases` — cases, comments, file attachments, alerts, configuration, reporters, tags, and activity log (22 endpoints).
- `dashboards` — the new Dashboards HTTP API (see headline above).
- `data_views` — data views, field metadata, runtime fields, the default data view, and reference swapping (15 endpoints).
- `logstash` — centrally managed Logstash pipelines (technical preview).
- `maintenance_windows` — create, get, find, update, archive/unarchive, and delete maintenance windows.
- `ml` — ML saved-object sync and assigning jobs/trained models to spaces.
- `observability_ai_assistant` — chat completion (server-sent-event stream response).
- `security` — role CRUD, role query, bulk create/update roles, and session invalidation.
- `short_urls` — create, get, resolve, and delete Kibana short URLs (technical preview).
- `slos` — SLO CRUD, enable/disable, grouped find, definitions, and bulk delete/purge with task polling (13 endpoints).
- `streams` — wired streams: enable/disable/resync, forking, ingest/dashboard/query/rule links, significant events, and content pack export/import (technical preview, 25 endpoints).
- `synthetics` — monitors, private locations, global parameters, and on-demand test runs (18 endpoints).
- `task_manager` — Task Manager health report.
- `upgrade_assistant` — upgrade readiness status (technical preview).
- `uptime` — Uptime app settings get/update.
- `visualizations` — the new Visualizations HTTP API (see headline above).
- `workflows` — workflow CRUD, mget, import/export, clone, executions with logs, cancel/resume (26 endpoints).

#### Expanded existing namespaces
- `alerting` — restructured as `client.alerting.rule.*` (CRUD, find, enable/disable, mute/unmute per rule and per alert, snooze/unsnooze, update API key) and `client.alerting.backfill.*` (schedule, find, get, delete), plus framework health and rule types (21 endpoints).
- `connectors` — connector CRUD with caller-specified IDs, connector-type listing with `feature_id` filter, execute, and the 9.4.0 OAuth callback endpoints.
- `saved_objects` — export/import/resolve-import-errors, bulk operations, resolve, and encryption key rotation alongside the legacy CRUD (16 endpoints).
- `spaces` — copy and share saved objects between spaces, shareable references, legacy URL alias handling, `solution` and `imageUrl` fields, and `get_all` purpose filters (10 endpoints).
- `status` — `get_status()` now supports `v7format`/`v8format`; new `get_stats()` query options and new `get_features()` (`GET /api/features`, technical preview).

#### Core
- NDJSON support: `application/x-ndjson` responses (e.g. saved-object export) are parsed instead of failing with a serialization error.
- multipart/form-data request support, used by saved-object import/resolve-import-errors and APM source map upload.
- SSL/TLS options (`verify_certs`, `ca_certs`, client certificates, `ssl_context`, `ssl_assert_hostname`, `ssl_assert_fingerprint`, `ssl_version`, `ssl_show_warn`) are now passed through to the transport instead of being ignored.
- Pass-through serializers for non-JSON response content types returned by Kibana (`text/html`, `application/javascript`, `application/zip`, SSE/binary streams).

### Changed

- **BREAKING**: Python >= 3.14 is now required (previously 3.10+).
- **BREAKING**: `AsyncKibana.space()` is now a coroutine — call `await client.space("my-space")` — and it now actually validates that the space exists instead of silently skipping validation.
- The `actions` namespace is renamed to `connectors` (`client.connectors`, `ConnectorsClient`) to match Kibana's terminology. `client.actions` remains as a deprecated alias and will be removed in a future release.
- `client.alerting.rule.find()` no longer sends a default `sort_order` on its own: only explicitly passed query parameters are sent (live Kibana 9.4.3 rejects `sort_order` without `sort_field` with HTTP 406).
- `connectors.update()` now requires `name`, matching the API contract: `PUT /api/actions/connector/{id}` is a full replacement, and omitted `config`/`secrets` are reset to `{}` on the server (documented in the method docstring).
- Namespace clients are wired eagerly at client construction instead of lazily on attribute access.
- API errors now surface Kibana's detailed boom message (`statusCode`/`error`/`message` from the response body) instead of only the generic HTTP reason phrase.
- Most `/api/saved_objects` CRUD endpoints are deprecated by Kibana 9.4.3; the corresponding client methods carry deprecation notes pointing at the type-specific APIs (dashboards, data views, ...) and the export/import APIs.

### Fixed

- List-valued query parameters are now encoded as repeated keys (`doseq`-style) instead of a Python `repr` string; previously e.g. `saved_objects.find(type=[...])` silently returned zero results and `fields=[...]` silently dropped requested fields.
- Boolean and dict query parameters are encoded correctly (booleans as `true`/`false`, dict parameters such as `has_reference` JSON-encoded); dict parameters previously always failed with HTTP 400.
- `application/x-ndjson` response bodies (saved-object export) no longer raise `SerializationError`.
- Responses are wrapped as `ObjectApiResponse`/`ListApiResponse`/`TextApiResponse`/`BinaryApiResponse` (subscriptable, `.body`/`.meta`), matching the annotated return types, instead of leaking raw `TransportApiResponse` named tuples.
- `cloud_id` values with embedded ports are parsed correctly.
- The client-side rate limiter no longer misbehaves under concurrent use.
- `spaces.update()` now requires `name`: live Kibana requires `id` + `name` in the `PUT` body, so name-less partial updates previously always failed with HTTP 400.
- `saved_objects.find()` parameter handling: `type`/`fields`/`search_fields` lists are sent as repeated keys (no more comma-joining into one bogus field name) and `has_reference` is JSON-encoded.

### Requirements

- Python 3.14+
- Kibana 9.4.x (developed and live-tested against 9.4.3)

## [0.1.9] - 2026-04-05

### Changed

- Updated `.github/workflows/release.yml` release automation to improve publishing robustness:
  - switched GitHub Actions `uses:` references to major-version tags (for example `@v4`, `@v5`, `@v2`),
  - added cleanup of non-package artifacts (`dist/*.json`) before the PyPI publish step,
  - published from `packages-dir: dist/` with `pypa/gh-action-pypi-publish@release/v1`.

## [0.1.8] - 2026-04-04

### Fixed

- Updated `.github/workflows/release.yml` to run `twine check` with explicit distribution globs (`dist/*.whl dist/*.tar.gz`) instead of brace expansion, avoiding shell-dependent behavior during release validation.

## [0.1.7] - 2026-04-04

### Fixed

- Removed the build provenance attestation step from `.github/workflows/release.yml` to avoid release failures when GitHub cannot persist attestations for this repository integration setup.

## [0.1.6] - 2026-04-04

### Fixed

- Fixed release workflow `twine check` command to only validate Python distributions (`.whl` and `.tar.gz`), excluding the SBOM file. This prevents "Unknown distribution format" errors during the build step.

## [0.1.5] - 2026-04-04

### Changed

- Enabled `id-token: write` in `.github/workflows/release.yml` so PyPI trusted publishing (OIDC) can authenticate correctly during release.

## [0.1.4] - 2026-04-04

### Changed

- Release metadata update for v0.1.4.

## [0.1.3] - 2026-04-04

### Changed

- Release metadata update for v0.1.3.

## [0.1.2] - 2026-04-04

### Changed

- Added workflow support for Python 3.13 across CI, documentation, and release pipelines.
- Updated GitHub Actions runners to Ubuntu 26.04 for test, docs, and release workflows.

### Documentation

- Added Read the Docs build configuration in `.readthedocs.yaml` with Python 3.13 and Ubuntu 26.04.

## [0.1.1] - 2026-04-04

### Changed

- Hardened release workflow validation in `.github/workflows/release.yml`:
	- Tagged commit must be reachable from `origin/main`.
	- Build now verifies wheel content sanity (`kibana/py.typed` is present).
	- Build now fails if `tests/`, `docs/`, or `examples/` paths are present in the wheel.

### Documentation

- Updated `PUBLISHING_GUIDE.md` to reflect enforced release workflow checks and added troubleshooting guidance for tags created from non-main commits.

## [0.1.0] - 2026-03-17

Initial release of kibana-py, a Python client library for the Kibana REST API.

### Added

#### Client Architecture
- **Synchronous client** (`Kibana`): thread-safe client for blocking I/O.
- **Asynchronous client** (`AsyncKibana`): async/await support for non-blocking I/O.
- **Options pattern**: per-request configuration via `client.options(...)`.
- **Context managers**: `with` / `async with` support for automatic cleanup.
- **Space-scoped clients**: `client.space("marketing")` returns a client pinned to a Kibana Space.

#### API Coverage
- **Actions API** (connectors): `create`, `get`, `get_all`, `list_types`, `update`, `delete`, `execute`.
- **Spaces API**: `create`, `get`, `get_all`, `update`, `delete`.
- **Saved Objects API**: `create`, `get`, `find`, `update`, `delete` with space-scoped operations.
- **Status API**: `get_status`, `get_stats`.
- **Alerting API** (rules): `create`, `get`, `update`, `delete`, `find`.

#### Authentication & Security
- API key, basic auth, and bearer token authentication.
- TLS/SSL support with certificate verification.
- Automatic credential redaction in logs.

#### Error Handling
- Exception hierarchy: `KibanaException` → `ApiError` (with `BadRequestError`, `AuthenticationException`, `AuthorizationException`, `NotFoundError`, `ConflictError`), `TransportError` → `ConnectionError` → `ConnectionTimeout` / `SSLError`, `SerializationError`, `SpaceError` → `SpaceNotFoundError` / `InvalidSpaceIdError`.
- All exceptions carry HTTP status code, response metadata, and body.

#### Space Support
- Space validation with caching (5-minute TTL).
- Negative caching for non-existent spaces.
- `validate_space` parameter to bypass validation per-request.

#### Type Safety
- Full type annotations throughout, `py.typed` marker (PEP 561).
- Compatible with mypy and pyright.

#### Serialization
- `JSONSerializer` (stdlib) and `OrjsonSerializer` (optional, high-performance).
- Automatic datetime → ISO 8601 conversion.

#### Observability (optional)
- OpenTelemetry integration via `configure_opentelemetry()`.
- OTLP (gRPC and HTTP) and console exporters.
- Log forwarding with `OTelLogHandler`.
- Graceful degradation when OTel is not installed.

#### Transport
- Built on `elastic-transport` for connection pooling, retries, node selection, and dead-node handling.

#### Developer Tooling
- Makefile with targets: `setup`, `test`, `test-integration`, `benchmark`, `lint`, `format`, `build`, `docs`, `clean`, `stack-start`, `stack-stop`.
- Nox sessions for cross-Python-version testing.
- Pre-commit hooks (black, isort, ruff).
- CI workflows for testing (Python 3.10–3.13), release (PyPI trusted publishing), and documentation.

#### Documentation
- README with quickstart, authentication, and API examples.
- Sphinx documentation source under `docs/`.
- 20+ example scripts in `examples/`.
- PUBLISHING_GUIDE for release procedures.

### Dependencies
- `elastic-transport >=9.1.0, <10`
- `python-dateutil`
- `typing-extensions`
- Optional: `aiohttp >=3, <4` (async), `orjson >=3`, `opentelemetry-*` (observability)

### Requirements
- Python 3.10+
- Kibana 9.x

---

[Unreleased]: https://github.com/pedro-angel/kibana-py/compare/v0.11.0...HEAD
[0.11.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.11.0
[0.10.1]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.10.1
[0.10.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.10.0
[0.9.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.9.0
[0.8.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.8.0
[0.7.1]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.7.1
[0.7.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.7.0
[0.6.4]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.6.4
[0.6.3]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.6.3
[0.6.2]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.6.2
[0.6.1]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.6.1
[0.6.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.6.0
[0.5.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.5.0
[0.4.2]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.4.2
[0.4.1]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.4.1
[0.4.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.4.0
[0.3.1]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.3.1
[0.3.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.3.0
[0.2.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.2.0
[0.1.9]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.9
[0.1.8]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.8
[0.1.7]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.7
[0.1.6]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.6
[0.1.5]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.5
[0.1.4]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.4
[0.1.3]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.3
[0.1.2]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.2
[0.1.1]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.1
[0.1.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.0
