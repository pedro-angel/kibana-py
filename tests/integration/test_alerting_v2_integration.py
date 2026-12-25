"""Integration tests for AlertingV2Client against a live Kibana instance.

Alerting v2 exists from Kibana 9.6. On a supported line without it (9.5) the client
refuses every method before sending; ``TestRefusedWithoutAlertingV2`` asserts that
refusal there instead of skipping, so each supported line drives a real path. The
other classes skip on such a line.

Rules and alerts work on a Basic license (probed on 9.6.0 with
``POST _license/start_basic``). Creating, updating, replacing or enabling an
action policy needs an Enterprise license, so the two policy write tests skip
below it; ``TestActionPolicyLicense`` drives the license boundary itself.
"""

import time
import uuid

import pytest

from kibana._compat import capability_available
from kibana.exceptions import (
    AuthorizationException,
    BadRequestError,
    ConflictError,
    KibanaVersionError,
    NotFoundError,
)

from .utils import (
    create_test_async_kibana_client,
    create_test_kibana_client,
    is_kibana_available,
)

pytestmark = pytest.mark.skipif(
    not is_kibana_available(),
    reason="Kibana not available. Set KIBANA_URL or start elastic-start-local stack.",
)

PREFIX = "kbnpy-alerting-v2"


@pytest.fixture
def kibana_client():
    client = create_test_kibana_client(auth_method="auto")
    yield client
    client.close()


@pytest.fixture
async def async_kibana_client():
    client = create_test_async_kibana_client(auth_method="auto")
    yield client
    await client.close()


@pytest.fixture
def tag():
    """A tag unique to one test, so searches and by-query calls see only its rules."""
    return f"{PREFIX}-{uuid.uuid4().hex[:10]}"


def _has_alerting_v2(client) -> bool:
    return capability_available("alerting_v2", client.server_version())


@pytest.fixture
def v2(kibana_client):
    if not _has_alerting_v2(kibana_client):
        pytest.skip("Alerting v2 is not routed on this Kibana line")
    return kibana_client.alerting_v2


def _rule_args(tag: str, name: str) -> dict:
    """A rule that queries an index pattern with no data, so it never fires."""
    return {
        "kind": "alert",
        "metadata": {"name": name, "tags": [tag]},
        "query": {
            "base": f"FROM {PREFIX}-nodata-* | STATS c = COUNT(*)",
            "breach": {"segment": "WHERE c > 1000000"},
        },
        "schedule": {"every": "1h", "lookback": "5m"},
        "no_data": {"strategy": "keep_last"},
        "recovery": {"strategy": "no_breach"},
    }


def _run_when_idle(v2, rule_id: str, timeout: float = 60.0):
    """Run a rule, waiting out the execution Kibana starts when a rule is enabled.

    Enabling a rule schedules a run at once; run_rule during it answers 409
    RULE_ALREADY_RUNNING, so retry until that run ends. Any other conflict is a
    real failure and is raised at once.
    """
    deadline = time.monotonic() + timeout
    while True:
        try:
            return v2.run_rule(id=rule_id)
        except ConflictError as exc:
            body = exc.body if isinstance(exc.body, dict) else {}
            if body.get("code") != "RULE_ALREADY_RUNNING":
                raise
            if time.monotonic() > deadline:
                raise
            time.sleep(1)


def _needs_enterprise(write):
    """Run an action-policy write; skip when the license is below Enterprise.

    Kibana 9.6 answers 403 "Action policies require an active enterprise
    license" to create, update, put, enable and bulk enable below Enterprise;
    reading, disabling, snoozing, deleting and key rotation work on any license
    (measured on Basic 9.6.0 against an existing policy; see
    docs/evidence/pre-release-review-0.10.0.md). ``TestActionPolicyLicense``
    covers both sides where a Basic stack can reach them.
    """
    try:
        return write()
    except AuthorizationException as exc:
        if "enterprise license" in str(exc):
            pytest.skip("Action policy writes need an Enterprise license")
        raise


def _delete_rule(v2, rule_id: str, space_id: str | None = None) -> None:
    try:
        v2.delete_rule(id=rule_id, space_id=space_id)
    except NotFoundError:
        pass


def _delete_policy(v2, policy_id: str) -> None:
    try:
        v2.delete_action_policy(id=policy_id)
    except NotFoundError:
        pass


class TestRules:
    def test_rule_lifecycle(self, v2, tag):
        created = v2.create_rule(**_rule_args(tag, f"{tag} cpu"))
        rule_id = created.body["id"]
        try:
            assert created.meta.status == 201
            assert created.body["kind"] == "alert"
            assert created.body["enabled"] is True

            assert v2.get_rule(id=rule_id).body["metadata"]["name"] == f"{tag} cpu"

            updated = v2.update_rule(
                id=rule_id, metadata={"name": f"{tag} renamed", "tags": [tag]}
            )
            assert updated.body["metadata"]["name"] == f"{tag} renamed"
            assert updated.body["version"] == created.body["version"] + 1

            listed = v2.list_rules(search=tag, sort_field="name", sort_order="asc")
            assert [r["id"] for r in listed.body["items"]] == [rule_id]

            assert v2.disable_rule(id=rule_id).body["enabled"] is False
            assert v2.enable_rule(id=rule_id).body["enabled"] is True

            ran = _run_when_idle(v2, rule_id)
            assert ran.meta.status == 202

            history = v2.get_rule_execution_history(
                rule_ids=[rule_id], sort_field="started_at", sort_order="desc"
            )
            assert {"items", "total", "page", "per_page"} <= set(history.body)
        finally:
            _delete_rule(v2, rule_id)

        with pytest.raises(NotFoundError):
            v2.get_rule(id=rule_id)

    def test_update_rule_clears_a_field(self, v2, tag):
        args = _rule_args(tag, "clear")
        args["grouping"] = {"fields": ["host.name"]}
        args["query"] = {
            "base": f"FROM {PREFIX}-nodata-* | STATS c = COUNT(*) BY host.name",
            "breach": {"segment": "WHERE c > 1000000"},
        }
        created = v2.create_rule(**args)
        rule_id = created.body["id"]
        try:
            assert created.body["grouping"] == {"fields": ["host.name"]}
            v2.update_rule(id=rule_id, clear=["grouping"])
            assert "grouping" not in v2.get_rule(id=rule_id).body
            # An alert rule must keep recovery and no_data: Kibana refuses the null.
            with pytest.raises(BadRequestError):
                v2.update_rule(id=rule_id, clear=["recovery"])
        finally:
            _delete_rule(v2, rule_id)

    def test_an_empty_update_warns_because_kibana_writes_it(self, v2, tag):
        """Kibana accepts an empty PATCH and bumps the version: why it is deprecated."""
        rule_id = v2.create_rule(**_rule_args(tag, "empty")).body["id"]
        try:
            before = v2.get_rule(id=rule_id).body
            with pytest.warns(DeprecationWarning, match="update_rule"):
                after = v2.update_rule(id=rule_id).body
            assert after["version"] == before["version"] + 1
            assert after["updated_at"] > before["updated_at"]
        finally:
            _delete_rule(v2, rule_id)

    def test_put_rule_with_a_chosen_id(self, v2, tag):
        rule_id = f"{tag}-put"
        try:
            stored = v2.put_rule(id=rule_id, enabled=False, **_rule_args(tag, "put"))
            assert stored.body["id"] == rule_id
            assert stored.body["enabled"] is False
            replaced = v2.put_rule(id=rule_id, **_rule_args(tag, "put again"))
            assert replaced.body["metadata"]["name"] == "put again"
        finally:
            _delete_rule(v2, rule_id)

    def test_bulk_rule_operations(self, v2, tag):
        ids = [f"{tag}-bulk-{i}" for i in range(2)]
        try:
            created = v2.bulk_create_rules(
                items=[{"id": i, **_rule_args(tag, i)} for i in ids]
            )
            assert sorted(r["id"] for r in created.body["items"]) == ids

            got = v2.bulk_get_rules(ids=ids)
            assert sorted(r["id"] for r in got.body["items"]) == ids

            for op in (
                v2.bulk_disable_rules,
                v2.bulk_enable_rules,
                v2.bulk_update_rules_api_key,
            ):
                result = op(ids=ids)
                assert result.body["affected_count"] == 2
                assert result.body["errors"] == []

            assert v2.bulk_delete_rules(ids=ids).body["affected_count"] == 2
        finally:
            for i in ids:
                _delete_rule(v2, i)

    def test_by_query_previews_unless_forced(self, v2, tag):
        ids = [f"{tag}-q-{i}" for i in range(2)]
        try:
            v2.bulk_create_rules(items=[{"id": i, **_rule_args(tag, i)} for i in ids])

            for op in (
                v2.disable_rules_by_query,
                v2.enable_rules_by_query,
                v2.update_rules_api_key_by_query,
                v2.delete_rules_by_query,
            ):
                preview = op(search=tag)
                assert preview.body["match_count"] == 2
                assert sorted(preview.body["sample"]) == ids
            # Every preview changed nothing: both rules are still there.
            assert v2.list_rules(search=tag).body["total"] == 2

            disabled = v2.disable_rules_by_query(search=tag, force=True)
            assert disabled.body["affected_count"] == 2
            assert all(
                r["enabled"] is False for r in v2.bulk_get_rules(ids=ids).body["items"]
            )
            v2.delete_rules_by_query(search=tag, force=True)
            assert v2.list_rules(search=tag).body["total"] == 0
        finally:
            for i in ids:
                _delete_rule(v2, i)

    def test_rules_are_space_scoped(self, v2, kibana_client, tag):
        space_id = f"{tag}-space"
        kibana_client.spaces.create(id=space_id, name=space_id)
        rule_id = None
        try:
            rule_id = v2.create_rule(
                space_id=space_id, **_rule_args(tag, "spaced")
            ).body["id"]
            assert v2.get_rule(id=rule_id, space_id=space_id).body["id"] == rule_id
            with pytest.raises(NotFoundError):
                v2.get_rule(id=rule_id)
        finally:
            try:
                if rule_id:
                    _delete_rule(v2, rule_id, space_id=space_id)
            finally:
                kibana_client.spaces.delete(id=space_id)


class TestActionPolicies:
    def test_action_policy_lifecycle(self, v2, tag):
        created = _needs_enterprise(
            lambda: v2.create_action_policy(
                name=f"{tag} notify",
                destinations=[{"type": "workflow", "id": f"{tag}-workflow"}],
                matcher={"tags": [tag]},
            )
        )
        policy_id = created.body["id"]
        try:
            assert created.meta.status == 201
            assert v2.get_action_policy(id=policy_id).body["name"] == f"{tag} notify"
            assert (
                v2.update_action_policy(id=policy_id, description="changed").body[
                    "description"
                ]
                == "changed"
            )
            assert policy_id in [
                p["id"] for p in v2.list_action_policies(search=tag).body["items"]
            ]

            # Kibana accepts an empty PATCH and rewrites the policy.
            before = v2.get_action_policy(id=policy_id).body["updated_at"]
            with pytest.warns(DeprecationWarning, match="update_action_policy"):
                after = v2.update_action_policy(id=policy_id).body["updated_at"]
            assert after > before

            cleared = v2.update_action_policy(
                id=policy_id, clear=["description", "matcher"]
            ).body
            assert "description" not in cleared
            assert "matcher" not in cleared

            snoozed = v2.snooze_action_policy(
                id=policy_id, snoozed_until="2099-01-01T00:00:00.000Z"
            )
            assert snoozed.body["snoozed_until"] == "2099-01-01T00:00:00.000Z"
            assert "snoozed_until" not in v2.unsnooze_action_policy(id=policy_id).body

            assert v2.disable_action_policy(id=policy_id).body["enabled"] is False
            assert v2.enable_action_policy(id=policy_id).body["enabled"] is True
            assert v2.update_action_policy_api_key(id=policy_id).body["id"] == policy_id

            history = v2.get_action_policy_execution_history(
                sort_field="dispatched_at", sort_order="desc"
            )
            assert {"items", "total", "page", "per_page"} <= set(history.body)
        finally:
            _delete_policy(v2, policy_id)

        with pytest.raises(NotFoundError):
            v2.get_action_policy(id=policy_id)

    def test_bulk_action_policy_operations(self, v2, tag):
        policy_id = f"{tag}-ap"
        try:
            stored = _needs_enterprise(
                lambda: v2.put_action_policy(
                    id=policy_id,
                    name="put policy",
                    destinations=[{"type": "workflow", "id": f"{tag}-workflow"}],
                )
            )
            assert stored.body["id"] == policy_id
            ids = [policy_id]
            for result in (
                v2.bulk_snooze_action_policies(
                    ids=ids, snoozed_until="2099-01-01T00:00:00.000Z"
                ),
                v2.bulk_unsnooze_action_policies(ids=ids),
                v2.bulk_disable_action_policies(ids=ids),
                v2.bulk_enable_action_policies(ids=ids),
                v2.bulk_update_action_policies_api_key(ids=ids),
            ):
                assert result.body["affected_count"] == 1
                assert result.body["errors"] == []
            assert v2.bulk_delete_action_policies(ids=ids).body["affected_count"] == 1
        finally:
            _delete_policy(v2, policy_id)


class TestActionPolicyLicense:
    def test_reads_work_on_any_license(self, v2):
        assert "items" in v2.list_action_policies().body
        history = v2.get_action_policy_execution_history().body
        assert {"items", "total"} <= set(history)

    def test_maintenance_calls_are_not_license_gated(self, v2, tag):
        """Delete, disable, snooze and key rotation reach the policy on any license."""
        missing = f"{tag}-missing"
        for call in (
            lambda: v2.delete_action_policy(id=missing),
            lambda: v2.disable_action_policy(id=missing),
            lambda: v2.snooze_action_policy(
                id=missing, snoozed_until="2099-01-01T00:00:00.000Z"
            ),
            lambda: v2.update_action_policy_api_key(id=missing),
        ):
            with pytest.raises(NotFoundError):
                call()

    def test_writes_need_enterprise(self, v2, tag):
        try:
            created = v2.create_action_policy(
                name=f"{tag} license",
                destinations=[{"type": "workflow", "id": f"{tag}-workflow"}],
            )
        except AuthorizationException as exc:
            assert exc.meta.status == 403
            assert "enterprise license" in str(exc)
            return
        _delete_policy(v2, created.body["id"])
        pytest.skip(
            "This stack has an Enterprise-level license; the refusal is not reachable"
        )


class TestAlerts:
    """Alert actions against an id that does not exist.

    Raising a real alert needs data that breaches a rule and a scheduler run, which
    makes a test slow and timing-dependent. What these establish live is that every
    action reaches its route: one at a time Kibana answers 404 for the unknown id,
    and in bulk it reports the id under ``errors``.
    """

    @pytest.mark.parametrize(
        "action,kwargs",
        [
            ("ack_alert", {}),
            ("unack_alert", {}),
            ("activate_alert", {"reason": "test"}),
            ("deactivate_alert", {"reason": "test"}),
            ("assign_alert", {"assignee_uid": None}),
            ("tag_alert", {"tags": ["x"]}),
        ],
    )
    def test_single_actions_reach_their_route(self, v2, action, kwargs):
        with pytest.raises(NotFoundError, match="not found"):
            getattr(v2, action)(id=f"{PREFIX}-missing", **kwargs)

    @pytest.mark.parametrize(
        "action,extra",
        [
            ("bulk_ack_alerts", {}),
            ("bulk_unack_alerts", {}),
            ("bulk_activate_alerts", {"reason": "test"}),
            ("bulk_deactivate_alerts", {"reason": "test"}),
            ("bulk_assign_alerts", {"assignee_uid": None}),
            ("bulk_tag_alerts", {"tags": ["x"]}),
        ],
    )
    def test_bulk_actions_report_unknown_ids(self, v2, action, extra):
        missing = f"{PREFIX}-missing"
        result = getattr(v2, action)(items=[{"alert_id": missing, **extra}])
        assert result.body["affected_count"] == 0
        assert [e["id"] for e in result.body["errors"]] == [missing]


class TestAsync:
    async def test_async_rule_round_trip(self, async_kibana_client, tag):
        if not capability_available(
            "alerting_v2", await async_kibana_client.server_version()
        ):
            pytest.skip("Alerting v2 is not routed on this Kibana line")
        v2 = async_kibana_client.alerting_v2
        rule_id = (await v2.create_rule(**_rule_args(tag, f"{tag} async"))).body["id"]
        try:
            assert (await v2.get_rule(id=rule_id)).body["id"] == rule_id
            assert (await v2.list_rules(search=tag)).body["total"] == 1
        finally:
            await v2.delete_rule(id=rule_id)


class TestRefusedWithoutAlertingV2:
    """On a supported line without Alerting v2, nothing is sent."""

    def test_every_method_is_refused(self, kibana_client):
        if _has_alerting_v2(kibana_client):
            pytest.skip("This Kibana line routes Alerting v2")
        v2 = kibana_client.alerting_v2
        with pytest.raises(KibanaVersionError) as excinfo:
            v2.list_rules()
        assert excinfo.value.capability == "alerting_v2"
        assert excinfo.value.available_on == ("9.6",)
        with pytest.raises(KibanaVersionError):
            v2.create_rule(**_rule_args("refused", "refused"))
        with pytest.raises(KibanaVersionError):
            v2.bulk_ack_alerts(items=[{"alert_id": "x"}])
