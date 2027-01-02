# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

(unreleased)=
## Unreleased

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

(v0.11.0)=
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

(v0.10.1)=
## [0.10.1] - 2026-12-18

### Changed

- **The supported Kibana 9.5 pin moves to 9.5.8, the latest patch on that line; 9.6 stays at 9.6.0.** The set of lines and the client's API are unchanged, and the move needed no change to the client or its tests. The 9.5.8 pin was run live end to end; the result is in `docs/evidence/multi-version-9.5.8-9.6.0.md`. `kibana.SUPPORTED_VERSIONS` names the new pin.

(v0.10.0)=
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

(v0.9.0)=
## [0.9.0] - 2026-12-11

### Security

- **kibana-py no longer uses orjson** (see *Removed*). orjson has four open advisories with no fixed release (PYSEC-2026-4403 to 4406), and earlier versions used it for JSON bodies whenever it was installed. Every JSON body now goes through the standard-library serializer; measured on saved-object bodies, orjson gave no meaningful speedup. Contributors: run `.venv/bin/pip uninstall orjson` (or delete `.venv`) in an existing environment, or `make audit` will report it.

- **`make audit` ignores only dated, reasoned advisories**, listed in `scripts/checks/pip-audit-ignore.toml`, and fails once an entry's date has passed. No advisories are ignored now that orjson is gone.

### Removed

- **`OrjsonSerializer` and the `orjson` extra** (breaking). `JSONSerializer` serializes every JSON body. `pip install kibana-py[orjson]` now only warns that the extra does not exist, and `all` installs `async` and `observability`.

### Changed

- **The JSON serializer accepts `date`, `time`, `Enum` members and dataclass instances**, as orjson did: ISO 8601 strings, the member's `.value`, and an object of the dataclass's fields (without `_`-prefixed or `init=False` fields, as orjson did). A non-finite float inside one still raises `SerializationError`.

- **The security policy now lists the current minor line (0.9.x) as supported** and states that fixes ship only in the latest minor line. Report vulnerabilities through GitHub's private vulnerability reporting.

### Fixed

- **`streams.upsert()` works on a Kibana line newer than the supported set.** The `queries: []` default is now added only when the server is known to be 9.4, so a newer line, or a server whose version cannot be read, gets the body 9.5 and 9.6 accept instead of one they reject. Against a 9.4 server whose version cannot be read, or a line older than 9.4, pass `queries=[]` explicitly.

- **The telemetry overhead benchmark no longer fails on a few slow requests.** It now compares the medians of 50 requests with and without telemetry instead of the means of 10, with the same limits.

(v0.8.0)=
## [0.8.0] - 2026-12-09

### Added

- **Python 3.15 support.** kibana-py is now tested on Python 3.15 and lists it as supported. The minimum stays Python 3.11.
- **Contributor guidance for coding agents and an independent PR review.** `AGENTS.md` holds this repository's working rules, `REVIEW.md` its review rules, and `.claude/agents/pr-reviewer.md` a read-only reviewer agent; a review with no blocking findings is now part of the merge gate.
- **Each release run checks its Read the Docs build.** A new last job of `release.yml`, `Verify Read the Docs build`, waits up to 30 minutes for the `stable` build of the tagged commit, and fails the run when that build failed or did not finish in that time. It runs after PyPI and the GitHub Release, so when only this job is red, the release has shipped and the docs need fixing.

### Changed

- **Kibana 9.6 is supported; Kibana 9.4 is no longer in the supported set.** The supported set moves from 9.5 / 9.4 to **9.6 / 9.5**, tested at 9.6.0 and 9.5.7. `kibana.SUPPORTED_VERSIONS` and `is_supported()` reflect the new set. Nothing was removed from the client and no version gate changed for a 9.4 server, but 9.4 is no longer tested. See {doc}`development/version-support`.
- **Five `client.streams` methods raise `KibanaVersionError` on Kibana 9.6.** Kibana 9.6 removed the significant-events query routes from the public Streams API. `get_queries()`, `bulk_queries()`, `upsert_query()`, `delete_query()` and `get_significant_events()` are refused on 9.6 before any request is sent, where the server itself answers a bare `404`. They are unchanged on 9.5; their first call on a client makes one cached `GET /api/status` request.
- **A fresh clone works without the session hook.** Every `make` target that needs the dev environment builds it on first use, and `make stack-start` and `make dod` start Docker in a Claude Code cloud session. An existing `.venv` is rebuilt once.
- **Commit rules are enforced.** `make setup` installs the `commit-msg` hook, and CI checks every commit in a pull request.

### Fixed

- **`visualizations.get_all(fields=...)` is no longer rejected by Kibana 9.6.** The `fields` and `search_fields` arrays are now sent as repeated query keys, the one encoding both supported lines accept; 9.6.0 rejects the JSON-string encoding used before. The arguments callers pass are unchanged. On 9.6.0 a `fields` search that matches existing objects still fails with a server-side `500`, and `search_fields` fails with a `500` on both lines.
- **`make versions` checks the sentences that name the tested pins.** The README's opening line, the quickstart prerequisites and `examples/README.md` are now checked against `kibana/_compat.py`.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.7.1)=
## [0.7.1] - 2026-12-08

### Fixed

- **Reconfiguring log forwarding no longer prints OpenTelemetry's "Overriding of current LoggerProvider is not allowed" warning on every call.** kibana-py now sets OpenTelemetry's process-wide log provider only while none is set. If another module (an OpenTelemetry distro, `opentelemetry-instrument`, or your application) set one first, kibana-py leaves it in place. Log forwarding is unchanged.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.7.0)=
## [0.7.0] - 2026-12-07

### Changed

- **The `observability` extra supports OpenTelemetry 1.46 and later, and requires at least 1.39.** The temporary `<1.46` cap from 0.6.4 is lifted. Log forwarding uses OpenTelemetry's public logs API where it exists and raises no OpenTelemetry deprecation warning. Forwarded logs carry the same trace and span IDs as before. An environment pinned below OpenTelemetry 1.39 must upgrade it to install this release, which is why this is a minor release.

### Fixed

- **Reconfiguring log forwarding no longer leaks a thread per call.** Each `configure_opentelemetry(logs_enabled=True, ...)` call used to leave the previous log exporter running until the process exited, with any records still queued in it. Replaced exporters are now shut down, which sends those records. The first one stays up, because OpenTelemetry keeps it as the process-wide default.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.6.4)=
## [0.6.4] - 2026-12-07

### Fixed

- **The `observability` extra now caps OpenTelemetry at `<1.46`.** OpenTelemetry 1.46.0 removed and renamed parts of the logs API that log forwarding uses, so with 1.46 installed, log forwarding disabled itself at import and building a log record raised `TypeError`. A fresh `pip install kibana-py[observability]` now resolves to a working 1.45.x. The cap is temporary until log forwarding moves to the new API.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.6.3)=
## [0.6.3] - 2026-11-29

### Changed

- **Supported and release-gated: Kibana 9.5.7 and 9.4.10**, the latest patch of each supported line. The set of lines is unchanged, and the client's API is unchanged. `kibana.SUPPORTED_VERSIONS` now names the new pins, so a project that takes its supported set from the installed `kibana-py` can move to them by requiring `kibana-py>=0.6.3`.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.6.2)=
## [0.6.2] - 2026-11-14

### Changed

- **Supported and release-gated: Kibana 9.5.6 and 9.4.9**, the latest patch of each supported line. The set of lines is unchanged, and the client's API is unchanged. `kibana.SUPPORTED_VERSIONS` now names the new pins, so a project that takes its supported set from the installed `kibana-py` can move to them by requiring `kibana-py>=0.6.2`.
- **`fleet_epm.authorize_transforms()` refuses a package that is not installed with a 403 on 9.5.6.** It raises `AuthorizationException` (`Cannot reauthorize transforms from a non-registry package`) where 9.4.9 raises `NotFoundError`. Caller code that caught only `NotFoundError` needs to accept both.
- **`osquery.get_live_query()` reports an unknown ID with a 404 on 9.5.6.** It raises `NotFoundError` (`Action not found`) where 9.4.9 raises `ApiError` with status 500 (`no elements in sequence`).

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.6.1)=
## [0.6.1] - 2026-10-31

### Changed

- **Supported and release-gated: Kibana 9.5.5 and 9.4.8**, the latest patch of each supported line. The set of lines is unchanged, and the client's API is unchanged. `kibana.SUPPORTED_VERSIONS` now names the new pins, so a project that takes its supported set from the installed `kibana-py` can move to them by requiring `kibana-py>=0.6.1`.
- **`fleet_epm.delete_datastream_assets()` reports an unknown package policy with a different message on 9.5.5 and 9.4.8.** It still raises `NotFoundError`, but the text now reads `Saved object [fleet-agent-policies/<id>] not found` instead of `Package policy with id <id> not found`. Caller code that matched on the old text needs to accept both.
- **`fleet_epm.uninstall_package()` is refused on 9.5.5 and 9.4.8 when the package is used in a space the caller cannot manage.** Kibana now checks Fleet and Integrations `all` privileges in every space holding one of the package's policies, including spaces the caller cannot see. Without them the call raises `AuthorizationException` (403) and nothing is deleted; on 9.5.4 and 9.4.7 it succeeded and deleted those policies.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail, including the contributor tooling changes in this release.

(v0.6.0)=
## [0.6.0] - 2026-09-21

### Added

- **One client contract across two Kibana minor lines.** The same caller code runs on 9.5.x and 9.4.x. Where the server renamed or rewrapped a response between lines, the client carries both spellings **additively** — it never removes, renames or overwrites a key the server actually sent; where a request field is required on one line and rejected on the other (`streams.upsert()`'s `queries`), it is sent only where it is accepted; where an endpoint was removed, the call raises `KibanaVersionError` before any request instead of returning a bare `404`. No method in the client branches on a version: everything version-specific resolves through one table in `kibana/_compat.py`.
- **`client.server_version()`, `kibana.is_supported()` and `kibana.SUPPORTED_VERSIONS`.** The client can say what it is connected to and whether that is a version it claims. The version is read from `/api/status` lazily, once per client, and shared with every `options()` clone.
- **A version-support maintenance framework.** The supported set is declared once, in `kibana/_compat.py`; the CI matrixes, the release gate, the stack template and the documentation are all checked against it by `make versions`, so no statement of the supported versions can drift from the one source.

### Changed

- **Supported and release-gated: Kibana 9.5.4 and 9.4.7** — the latest patch of each of the two most recent minor lines. Both pins are run live end to end, and the release gate blocks on both.
- **Four Fleet routes answer differently on 9.4.7 and 9.5.4 than they did on 9.4.5 and 9.5.2**, on both lines at once. `fleet_agents.get_uploads()` and `fleet_policies.delete_agentless_policy()` raise `NotFoundError` for an unknown id instead of answering 200; `fleet_enrollment.rotate_message_signing_key_pair()` requires superuser and refuses an API-key-authenticated request with 403; `fleet_epm.install_package_by_upload()` refuses an archive whose package name exists in the registry or as a bundled package (400) and rate-limits repeated uploads (429). No caller code needs a version branch, but caller code that relied on the old answers needs updating.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.5.0)=
## [0.5.0] - 2026-08-03

### Changed

These are backward-incompatible — caller code that previously succeeded can now raise, and one OTLP default changes destination. That is why this is a minor bump rather than a patch: `~=0.4.2` or `^0.4.2` would have admitted a patch automatically, upgrading a running deployment into a constructor that rejects host strings it used to accept.

- **A scheme-less host string is now rejected instead of silently routing to `localhost`.** `Kibana("myhost:5601")` was parsed by `urlparse` as `scheme='myhost', host='localhost', port=5601`, so every request quietly went to localhost. Such a string now raises `ValueError` telling you to include the scheme.
- **Non-finite floats in a request body now raise `SerializationError`.** The orjson backend silently wrote `NaN`/`Infinity` as `null` and the request succeeded; the stdlib backend emitted invalid JSON. Both backends now reject them, and both serialize `UUID` consistently.
- **`close()` now translates and re-raises transport-layer errors** on both clients instead of swallowing them, so a failed close is visible rather than silent.
- **A malformed `space_id` fails identically in async and sync.** Async previously made a network call and raised `SpaceNotFoundError` (negative-caching the bad key); it now raises `InvalidSpaceIdError` locally, before any request, like sync.
- **A missing gRPC OTLP exporter raises `ImportError` instead of failing silently.** `configure_opentelemetry(protocol="grpc")` without `opentelemetry-exporter-otlp-proto-grpc` installed used to mask the error and export nothing.
- **`configure_opentelemetry(protocol="http/protobuf")` now reaches the right endpoint.** The default port changes 4317 → 4318 and `/v1/traces` is appended for explicit HTTP endpoints, so spans stop 404-ing.

### Fixed

- Response bodies logged at DEBUG are now redacted. `saved_objects.bulk_create` returns the objects it just created, attributes included, so a credential sent in a request came straight back out in cleartext. Request bodies had been redacted since 0.4.x; responses now use the same machinery, redacting the object before rendering so truncation cannot emit an unscrubbed prefix. A `bytes` body now logs its length rather than its content.
- Credentials nested in list-valued and top-level-list request bodies are redacted, closing the last gaps in request-body redaction.
- `configure_opentelemetry()` is idempotent — repeat calls no longer stack log handlers or duplicate exporters, and reconfiguring with a new endpoint is no longer a silent no-op.
- Space-validation caching is fixed: `spaces.create()`/`delete()` invalidate the cache (a created space no longer stays "missing" for the TTL), and one cache is shared per client rather than one per namespace.
- `import kibana` no longer crashes on a partial OpenTelemetry install, and a missing logs SDK no longer breaks log forwarding.
- The APM connectivity probe supports IPv6 and caps its worst-case wait.
- Developer tooling: `make audit` self-heals stale base build tools, the release pipeline depends on the integration gate directly, and the make-target vocabulary gate is consumed as a pinned hook rather than a vendored script.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.4.2)=
## [0.4.2] - 2026-07-15

### Fixed

- The async `TimelineClient` now validates space existence like the sync client. Its 19 space-scoped operations built the space path but never called `_maybe_validate_space`, so an async caller targeting a nonexistent space silently proceeded instead of raising `SpaceNotFoundError`. Each operation now awaits the space-existence check before building the path, matching the sync twin and every other async namespace.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.4.1)=
## [0.4.1] - 2026-07-12

### Fixed

- Connection, timeout, TLS, and transport errors are now catchable through the public API. The client documented `except ConnectionError / ConnectionTimeout / SSLError / TransportError`, but `elastic_transport` raised its own same-named-but-distinct classes that slipped past those handlers. Transport-layer errors are now translated to the matching `kibana.exceptions` types, and `KibanaException` gained a uniform `.message` attribute across all exception types.
- Space-existence checks no longer misfire or mis-cache. Detecting a missing space by string-matching error text under a broad `except Exception` mislabeled unrelated 400/403/500 errors as `SpaceNotFoundError` and negatively cached transient auth/network errors as "missing" for the whole cache TTL. They now catch the real `NotFoundError`; other errors propagate unchanged and are not cached.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.4.0)=
## [0.4.0] - 2026-07-11

### Changed

- **Lowered the minimum supported Python from 3.14 to 3.11.** The previous `>=3.14` floor was a tooling/policy pin, not a runtime requirement: only unparenthesized `except A, B:` (PEP 758) and self/forward-reference annotations relying on 3.14's default-deferred evaluation (PEP 649) needed it. Both are now handled in-tree (parenthesized `except` clauses; `from __future__ import annotations` across the package), so the client runs unchanged on Python 3.11–3.14, with the unit suite verified identical across all four. `requires-python`, classifiers, tooling targets, and the CI test matrix were updated to match.

(v0.3.1)=
## [0.3.1] - 2026-07-07

Examples and developer tooling only — no shipped API changes (`kibana/` is unchanged apart from the version bump, so this is a patch).

### Fixed

- Repaired a Python-2 `except` SyntaxError in `examples/utils.py` that broke `import utils` (and therefore every example) under Python 3.13 and earlier. (The unparenthesized form is valid on 3.14 via PEP 758; it is a `SyntaxError` only on 3.13 and older, which is what the project's tooling ran.)

### Changed

- Examples are now human-usable end-to-end: each run prints its results, then prompts to keep or delete the resources it created (`--cleanup` / `--no-cleanup` override; keep is the default, including non-interactively). Resources are namespaced `kbnpy-<example>-<...>` so kept resources never collide across examples, and every resource-creating example uses an idempotent start so re-running a kept example **replaces** its own copy rather than accumulating duplicates (the sole exception is `error_handling.py`, which demonstrates `ConflictError`).

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.3.0)=
## [0.3.0] - 2026-07-07

Complete Kibana 9.4.3 Fleet and Security Solution REST API coverage on top of the platform surface: **15 new namespaces, 341 new endpoints (610 total across 39 namespaces)**, full sync/async parity, all verified live against Kibana 9.4.3. The Security AI namespaces (`security_ai_assistant`, `attack_discovery`) were exercised end-to-end through a local OpenAI-compatible model.

### Added

- **Fleet (140 endpoints):** `fleet` (setup, settings, health), `fleet_agents` (agents, actions, bulk actions, status), `fleet_policies` (agent/package/agentless policies), `fleet_epm` (Elastic Package Manager: integrations, installs, assets, custom integrations), `fleet_outputs` (outputs, Fleet Server hosts, proxies, download sources, cloud connectors), and `fleet_enrollment` (enrollment keys, tokens, signing, Kubernetes).
- **Security Solution (201 endpoints):** `detection_engine` (rules, alerts, prepackaged rules, migrations), `exception_lists` (exceptions, shared/rule/endpoint exceptions), `lists` (value lists and items), `timeline` (timelines, notes, pinned events), `endpoint` (metadata, response actions, scripts library), `entity_analytics` (asset criticality, risk score, entity store, monitoring, watchlists), `osquery` (packs, saved queries, live queries), `security_ai_assistant` (conversations, prompts, knowledge base, chat), and `attack_discovery` (discoveries, generations, schedules — technical preview).

### Changed

- The `Kibana`, `AsyncKibana`, `SpaceScopedKibana`, and `AsyncSpaceScopedKibana` clients eagerly wire the 15 new Fleet and Security Solution namespaces.

See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for the full per-endpoint detail and the documented spec/live discrepancies.

(v0.2.0)=
## [0.2.0] - 2026-07-03

Complete Kibana 9.4.3 **platform** REST API coverage: 24 namespaces, 269 endpoints, full sync/async parity, all verified live against Kibana 9.4.3. Headlined by first-class clients for the new tech-preview **Dashboards** and **Visualizations** HTTP APIs. Breaking: requires Python 3.14+; async `space()` is now a coroutine; `actions` renamed to `connectors` (deprecated alias kept). See the [root CHANGELOG](https://github.com/pedro-angel/kibana-py/blob/main/CHANGELOG.md) for full detail.

(v0.1.0)=
## [0.1.0] - 2026-03-17

Initial release of kibana-py, a Python client library for Kibana following the design patterns and quality standards of elasticsearch-py.

### Core Features

#### Client Architecture

- **Synchronous Client** (`Kibana`): Thread-safe synchronous client for blocking I/O
- **Asynchronous Client** (`AsyncKibana`): Async/await support for non-blocking I/O
- **BaseClient**: Shared foundation with common functionality
- **Options Pattern**: Per-request configuration without creating new client instances
- **Context Managers**: Support for `with` and `async with` statements

#### API Coverage

##### Actions API (Connectors) ✅

Complete CRUD operations for Kibana connectors:

- `create()` - Create new connectors with configuration and secrets
- `get()` - Retrieve connector by ID
- `get_all()` - List all connectors
- `list_types()` - Get available connector types
- `update()` - Update connector configuration
- `delete()` - Remove connectors
- `execute()` - Execute connector actions

Supported connector types:

- `.index` - Elasticsearch index
- `.webhook` - HTTP webhooks
- `.slack` - Slack notifications
- `.email` - Email notifications
- `.server-log` - Server logging
- `.pagerduty` - PagerDuty incidents
- `.servicenow` - ServiceNow tickets
- And more...

##### Spaces API ✅

Multi-tenancy support with Kibana Spaces:

- `create()` - Create new spaces with customization
- `get()` - Retrieve space by ID
- `get_all()` - List all spaces
- `update()` - Update space properties
- `delete()` - Remove spaces
- Space-scoped operations for saved objects

##### Saved Objects API ✅

Manage dashboards, visualizations, and other saved objects:

- `create()` - Create saved objects with optional ID
- `get()` - Retrieve saved object by type and ID
- `update()` - Update saved object attributes
- `delete()` - Remove saved objects
- `find()` - Search saved objects with filters and pagination
- `bulk_create()` - Batch create operations
- `bulk_get()` - Batch retrieve operations
- `bulk_update()` - Batch update operations
- `export()` - Export saved objects with dependencies
- `import_objects()` - Import saved objects with conflict resolution
- Space-scoped operations support

##### Status API ✅

Health monitoring and system information:

- `get()` - Get Kibana status and version
- `get_stats()` - Get detailed system statistics

#### Authentication & Security

- **API Key Authentication**: String or tuple format
- **Basic Authentication**: Username/password
- **Bearer Token**: Token-based authentication
- **TLS/SSL Support**: Certificate verification and client certificates
- **Secure Defaults**: Automatic credential redaction in logs

#### Error Handling

Comprehensive exception hierarchy:

- `KibanaException` - Base exception class
- `ApiError` - API error responses with metadata
- `TransportError` - Transport-level errors
- `ConnectionError` - Connection failures
- `ConnectionTimeout` - Timeout errors
- `SSLError` - TLS/SSL errors
- `AuthenticationException` - 401 errors
- `AuthorizationException` - 403 errors
- `NotFoundError` - 404 errors
- `ConflictError` - 409 errors
- `BadRequestError` - 400 errors
- `SerializationError` - Data serialization failures

All exceptions include:

- Descriptive error messages
- HTTP status codes
- Response metadata
- Original response body for debugging

#### Type Safety

- **Full Type Hints**: Complete type annotations throughout
- **py.typed Marker**: PEP 561 compliance for type checkers
- **Mypy Strict Mode**: Passes strict type checking
- **Pyright Support**: Compatible with Pyright type checker
- **IDE Support**: Enhanced autocomplete and inline documentation

#### Serialization

- **JSONSerializer**: Standard library JSON implementation
- **OrjsonSerializer**: Optional high-performance serialization
- **Datetime Handling**: Automatic ISO 8601 conversion
- **Custom Serializers**: Extensible serializer interface

#### Observability

Built-in OpenTelemetry support:

- **Automatic Instrumentation**: All API calls traced automatically
- **Configurable Exporters**: OTLP, Console, and custom exporters
- **Span Attributes**: Rich metadata for each operation
- **Error Tracking**: Exception details in spans
- **Environment Variables**: Standard OTEL configuration
- **Optional Dependency**: Only loaded when needed

Configuration:

```python
from kibana import configure_opentelemetry

configure_opentelemetry(
    enabled=True,
    service_name="my-app",
    exporter="otlp",
    endpoint="http://localhost:4317"
)
```

See {doc}`user-guide/observability` for details.

#### Transport Layer

Built on elastic-transport for reliability:

- **Connection Pooling**: Efficient connection reuse
- **Automatic Retries**: Configurable retry logic
- **Node Selection**: Load balancing across nodes
- **Dead Node Handling**: Automatic node penalization
- **Timeout Management**: Request and connection timeouts
- **Thread Safety**: Safe for concurrent use

### Testing

#### Unit Tests

- 100+ unit tests covering all components
- Mock-based isolation for fast execution
- Comprehensive edge case coverage
- Pytest fixtures for common scenarios

#### Integration Tests

- 190 integration tests against real Kibana
- Automatic configuration from environment
- Resource cleanup after each test
- Support for elastic-start-local setup
- Tests for all API operations
- Error scenario validation

#### Test Coverage

- Overall: 74% code coverage
- Core clients: 100% coverage
- Exception handling: 100% coverage
- Serialization: 74% coverage
- Target: ≥90% for production release

#### Test Infrastructure

- **pytest**: Main testing framework
- **pytest-asyncio**: Async test support
- **pytest-mock**: Mocking utilities
- **pytest-cov**: Coverage reporting
- **Automatic cleanup**: No test artifacts left behind

### Documentation

#### README

- Quick start guide
- Installation instructions
- Authentication examples
- API usage examples
- Configuration options
- Error handling patterns
- Async client usage

#### Examples

20+ example scripts organized by category:

- **Actions**: Connector management examples
- **Spaces**: Space CRUD operations
- **Saved Objects**: Dashboard and visualization management
- **Status**: Health monitoring
- **Async**: Asynchronous operation patterns
- **Error Handling**: Exception handling best practices

Example categories:

- `simple_*.py` - Minimal examples for quick start
- `debug_*.py` - Detailed debugging and exploration
- `*_management.py` - Comprehensive CRUD operations
- `async_*.py` - Asynchronous patterns

#### API Documentation

- Comprehensive docstrings for all public methods
- Parameter descriptions with types
- Return value documentation
- Usage examples in docstrings
- Exception documentation

#### Contributing Guide

- Development setup instructions
- Testing guidelines
- Code quality standards
- Pull request process
- Example development strategy

### Development Tools

#### Build System

- **hatchling**: Modern build backend
- **pyproject.toml**: Centralized configuration
- **pip**: Package management
- **Python 3.10+**: Modern Python features

#### Code Quality

- **black**: Code formatting (line length: 88)
- **isort**: Import sorting (black profile)
- **ruff**: Fast linting (E, F, W, I, N, UP rules)
- **mypy**: Static type checking (strict mode)
- **pyright**: Additional type checking

#### Task Automation

- **nox**: Task runner for common operations
- Sessions: test, format, lint, docs
- Virtual environment management
- Cross-version testing support

#### CI/CD Ready

- Automated testing
- Code coverage reporting
- Linting and type checking
- Example validation

### Dependencies

- elastic-transport >= 9.1.0, < 10
- python-dateutil
- typing-extensions

### Optional Dependencies

- aiohttp >= 3, < 4 (for async support)
- orjson >= 3 (for high-performance JSON)
- opentelemetry-api >= 1.20.0 (for observability)
- opentelemetry-sdk >= 1.20.0 (for observability)
- opentelemetry-exporter-otlp-proto-grpc >= 1.20.0 (for observability)

### Requirements

- Python 3.10 or higher
- Kibana 9.x

---

## Release Notes Format

Each release should include:

### Added

- New features and capabilities

### Changed

- Changes to existing functionality

### Deprecated

- Features that will be removed in future versions

### Removed

- Features that have been removed

### Fixed

- Bug fixes

### Security

- Security-related changes

---

## Versioning

This project follows [Semantic Versioning](https://semver.org/):

- **MAJOR** version for incompatible API changes
- **MINOR** version for new functionality in a backward-compatible manner
- **PATCH** version for backward-compatible bug fixes

## Upgrade Guide

### From 0.x to 1.0 (Future)

When version 1.0 is released, this section will contain upgrade instructions.

## Support

- **Current stable**: 0.11.x
- **Python support**: 3.11+
- **Kibana support**: 9.x

## Links

- [GitHub Repository](https://github.com/pedro-angel/kibana-py)
- [Issue Tracker](https://github.com/pedro-angel/kibana-py/issues)
- [PyPI Package](https://pypi.org/project/kibana-py/)
- [Documentation](https://kibana-py.readthedocs.io/)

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
[0.1.0]: https://github.com/pedro-angel/kibana-py/releases/tag/v0.1.0
