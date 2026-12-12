"""Integration tests for the methods added to existing namespaces for Kibana 9.5/9.6.

Covers alert snooze and the rule query inspector, Osquery history, copies and
scheduled results, Fleet agent restart and collector removal, uninstall token
rotation, bulk enrollment key deletion, bulk namespace customization, data stream
data, Synthetics bulk monitors and entity store history snapshots.

Methods that exist only from 9.6 are refused before sending on 9.5;
``TestRefusedWithout`` asserts that there instead of skipping. A local stack has
no enrolled agents, no tamper-protected policy and no installed entity store, so
those methods are driven down the answer Kibana gives in that state.
"""

import uuid

import pytest
from elastic_transport import TextApiResponse

from kibana._compat import capability_available
from kibana.exceptions import BadRequestError, KibanaVersionError, NotFoundError

from .utils import (
    create_test_async_kibana_client,
    create_test_kibana_client,
    is_kibana_available,
)

pytestmark = pytest.mark.skipif(
    not is_kibana_available(),
    reason="Kibana not available. Set KIBANA_URL or start elastic-start-local stack.",
)

PREFIX = "kbnpy-add96"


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
def name():
    return f"{PREFIX}-{uuid.uuid4().hex[:10]}"


def _need(client, capability: str) -> None:
    if not capability_available(capability, client.server_version()):
        pytest.skip(f"This Kibana line does not route {capability}")


@pytest.fixture
def agent_policy_id(kibana_client, name):
    policy = kibana_client.perform_request(
        "POST",
        "/api/fleet/agent_policies",
        body={"name": name, "namespace": "default"},
    )
    policy_id = policy.body["item"]["id"]
    yield policy_id
    kibana_client.perform_request(
        "POST",
        "/api/fleet/agent_policies/delete",
        body={"agentPolicyId": policy_id, "force": True},
    )


def _create_rule(
    client, name: str, rule_type_id: str, consumer: str, params: dict
) -> str:
    rule = client.perform_request(
        "POST",
        "/api/alerting/rule",
        body={
            "name": name,
            "rule_type_id": rule_type_id,
            "consumer": consumer,
            "schedule": {"interval": "1m"},
            "enabled": False,
            "actions": [],
            "params": params,
        },
    )
    return rule.body["id"]


ES_QUERY_PARAMS = {
    "searchType": "esQuery",
    "index": [f"{PREFIX}-none"],
    "timeField": "@timestamp",
    "esQuery": '{"query":{"match_all":{}}}',
    "size": 10,
    "timeWindowSize": 5,
    "timeWindowUnit": "m",
    "thresholdComparator": ">",
    "threshold": [0],
}

CUSTOM_THRESHOLD_PARAMS = {
    "criteria": [
        {
            "comparator": ">",
            "threshold": [0],
            "timeSize": 1,
            "timeUnit": "m",
            "metrics": [{"name": "A", "aggType": "count"}],
        }
    ],
    "alertOnNoData": False,
    "alertOnGroupDisappear": False,
    "searchConfiguration": {
        "query": {"query": "", "language": "kuery"},
        "index": {"title": "logs-*", "timeFieldName": "@timestamp"},
    },
}


class TestAlertSnooze:
    def test_snooze_and_unsnooze_one_alert(self, kibana_client, name):
        rule_id = _create_rule(
            kibana_client, name, ".es-query", "stackAlerts", ES_QUERY_PARAMS
        )
        rules = kibana_client.alerting.rule
        try:
            snoozed = rules.snooze_alert(
                rule_id=rule_id,
                alert_id="a1",
                expires_at="2030-01-01T00:00:00.000Z",
                validate_alerts_existence=False,
            )
            assert snoozed.meta.status == 204
            assert (
                rules.unsnooze_alert(rule_id=rule_id, alert_id="a1").meta.status == 204
            )
            with pytest.raises(NotFoundError):
                rules.snooze_alert(
                    rule_id=rule_id,
                    alert_id="missing",
                    expires_at="2030-01-01T00:00:00.000Z",
                )
        finally:
            kibana_client.perform_request("DELETE", f"/api/alerting/rule/{rule_id}")

    def test_query_inspector(self, kibana_client, name):
        rule_id = _create_rule(
            kibana_client,
            name,
            "observability.rules.custom_threshold",
            "alerts",
            CUSTOM_THRESHOLD_PARAMS,
        )
        try:
            built = kibana_client.alerting.rule.get_query_inspector(id=rule_id).body
            assert built["queries"][0]["index"] == "logs-*"
        finally:
            kibana_client.perform_request("DELETE", f"/api/alerting/rule/{rule_id}")

    def test_query_inspector_refused_for_es_query_rules(self, kibana_client, name):
        rule_id = _create_rule(
            kibana_client, name, ".es-query", "stackAlerts", ES_QUERY_PARAMS
        )
        try:
            with pytest.raises(BadRequestError):
                kibana_client.alerting.rule.get_query_inspector(id=rule_id)
        finally:
            kibana_client.perform_request("DELETE", f"/api/alerting/rule/{rule_id}")


class TestOsquery:
    def test_history(self, kibana_client):
        body = kibana_client.osquery.get_history(page_size=5).body
        assert isinstance(body["data"], list)

    def test_history_with_several_filters(self, kibana_client):
        """Lists go to Kibana as one comma-separated value, which is what it accepts."""
        body = kibana_client.osquery.get_history(
            page_size=5,
            source_filters=["live", "scheduled"],
            user_ids=["elastic", "nobody"],
        ).body
        assert isinstance(body["data"], list)

    def test_copy_saved_query(self, kibana_client, name):
        osq = kibana_client.osquery
        original = osq.create_saved_query(
            id=name, query="select 1;", interval="3600"
        ).body
        copy = None
        try:
            copy = osq.copy_saved_query(id=original["data"]["saved_object_id"]).body
            assert copy["data"]["id"] == f"{name}_copy"
            assert copy["data"]["query"] == "select 1;"
        finally:
            try:
                if copy:
                    osq.delete_saved_query(id=copy["data"]["saved_object_id"])
            finally:
                osq.delete_saved_query(id=original["data"]["saved_object_id"])

    def test_copy_pack_and_scheduled_results(self, kibana_client, name):
        osq = kibana_client.osquery
        original = osq.create_pack(
            name=name, queries={"q1": {"query": "select 1;", "interval": 3600}}
        ).body
        copy = None
        try:
            copy = osq.copy_pack(id=original["data"]["saved_object_id"]).body
            assert copy["data"]["name"] == f"{name}_copy"
            schedule_id = original["data"]["queries"]["q1"]["schedule_id"]
            actions = osq.get_scheduled_action_results(
                schedule_id=schedule_id, execution_count="1"
            ).body
            assert actions["total"] == 0
            rows = osq.get_scheduled_query_results(
                schedule_id=schedule_id, execution_count="1"
            ).body
            assert "data" in rows
            exported = osq.export_scheduled_query_results(
                schedule_id=schedule_id, execution_count="1", format="csv"
            )
            assert exported.meta.status == 200
            # CSV comes back as text, not parsed JSON.
            assert isinstance(exported, TextApiResponse)
        finally:
            try:
                if copy:
                    osq.delete_pack(id=copy["data"]["saved_object_id"])
            finally:
                osq.delete_pack(id=original["data"]["saved_object_id"])

    def test_export_of_a_missing_live_query(self, kibana_client):
        with pytest.raises(NotFoundError):
            kibana_client.osquery.export_live_query_results(
                id="missing", action_id="missing", format="csv"
            )


class TestFleetAgents:
    def test_restart_of_a_missing_agent(self, kibana_client):
        _need(kibana_client, "fleet_agents.restarts")
        with pytest.raises(NotFoundError):
            kibana_client.fleet_agents.restart(agent_id=f"{PREFIX}-missing")

    def test_bulk_restart_returns_an_action(self, kibana_client):
        _need(kibana_client, "fleet_agents.restarts")
        body = kibana_client.fleet_agents.bulk_restart(
            agents=[f"{PREFIX}-missing"]
        ).body
        assert body["actionId"]

    def test_collector_removal(self, kibana_client):
        agents = kibana_client.fleet_agents
        with pytest.raises(NotFoundError):
            agents.remove_collector(agent_id=f"{PREFIX}-missing")
        dry = agents.bulk_remove_collectors(
            agents=[f"{PREFIX}-missing"], dry_run=True
        ).body
        assert dry["count"] == 0


class TestFleetEnrollmentAndPackages:
    def test_bulk_delete_enrollment_api_keys(self, kibana_client, agent_policy_id):
        body = kibana_client.fleet_enrollment.bulk_delete_enrollment_api_keys(
            kuery=f'policy_id:"{agent_policy_id}"'
        ).body
        assert body["count"] >= 1
        assert body["errorCount"] == 0

    def test_rotate_needs_tamper_protection(self, kibana_client, agent_policy_id):
        _need(kibana_client, "fleet_enrollment.rotate_uninstall_token")
        with pytest.raises(BadRequestError):
            kibana_client.fleet_enrollment.rotate_uninstall_token(
                agent_policy_id=agent_policy_id
            )

    def test_bulk_namespace_customization_reports_per_package(self, kibana_client):
        missing = f"{PREFIX}-not-installed"
        body = kibana_client.fleet_epm.bulk_namespace_customization(
            packages=[missing], enable=["default"]
        ).body
        assert body["items"] == [
            {
                "name": missing,
                "success": False,
                "error": f"Package {missing} is not installed",
            }
        ]

    def test_data_streams_data(self, kibana_client):
        _need(kibana_client, "fleet.get_data_streams_data")
        body = kibana_client.fleet.get_data_streams_data(
            data_streams="logs-kbnpy_add96-default", start="2026-01-01T00:00:00.000Z"
        ).body
        assert body["results"] == {"logs-kbnpy_add96-default": False}


class TestSyntheticsBulk:
    def test_bulk_create_and_update(self, kibana_client, agent_policy_id, name):
        _need(kibana_client, "synthetics.bulk_create_monitors")
        syn = kibana_client.synthetics
        location = syn.create_private_location(
            label=f"{name}-loc", agent_policy_id=agent_policy_id, tags=[name]
        ).body
        ids: list[str] = []
        try:
            created = syn.bulk_create_monitors(
                monitors=[
                    {
                        "type": "http",
                        "name": f"{name}-m{i}",
                        "url": "https://example.com",
                        "private_locations": [location["label"]],
                        "schedule": {"number": "10", "unit": "m"},
                        "tags": [name],
                    }
                    for i in range(2)
                ]
            ).body
            ids = [item["id"] for item in created["result"] if "id" in item]
            assert all(item.get("created") for item in created["result"])
            assert len(ids) == 2
            syn.bulk_update_monitors(
                updates=[
                    {"id": monitor_id, "attributes": {"enabled": False}}
                    for monitor_id in ids
                ]
            )
            monitors = syn.get_monitors(tags=[name]).body["monitors"]
            assert sorted(m["config_id"] for m in monitors) == sorted(ids)
            assert all(m["enabled"] is False for m in monitors)
        finally:
            # Clean up the ids the create returned and whatever carries the tag: a
            # create that fails partway leaves monitors whose ids the test never
            # saw, and the private location cannot be deleted while one uses it.
            try:
                leftover = set(ids)
                try:
                    found = syn.get_monitors(tags=[name]).body["monitors"]
                    leftover |= {m["config_id"] for m in found}
                finally:
                    if leftover:
                        syn.bulk_delete_monitors(ids=sorted(leftover))
            finally:
                syn.delete_private_location(id=location["id"])

    def test_bulk_update_reports_an_unknown_id(self, kibana_client):
        # Not gated: 9.5 routes the bulk update even though only 9.6 has the bulk
        # create, so this runs on every supported line.
        body = kibana_client.synthetics.bulk_update_monitors(
            updates=[{"id": "kbnpy-no-such-monitor", "attributes": {"enabled": False}}]
        ).body
        assert body["result"] == [
            {
                "id": "kbnpy-no-such-monitor",
                "updated": False,
                "error": "Monitor id kbnpy-no-such-monitor not found!",
            }
        ]


class TestEntityStore:
    def test_update_api_key(self, kibana_client):
        body = kibana_client.entity_analytics.update_entity_store_api_key().body
        assert body["ok"] is True

    def test_history_snapshot_without_a_store(self, kibana_client):
        _need(kibana_client, "entity_analytics.history_snapshot")
        status = kibana_client.entity_analytics.get_entity_store_status().body
        if status.get("status") != "not_installed":
            pytest.skip("An entity store is installed on this stack")
        ea = kibana_client.entity_analytics
        with pytest.raises(NotFoundError):
            ea.enable_entity_store_history_snapshot()
        with pytest.raises(NotFoundError):
            ea.disable_entity_store_history_snapshot()


class TestAsync:
    async def test_async_osquery_history(self, async_kibana_client):
        body = (await async_kibana_client.osquery.get_history(page_size=1)).body
        assert isinstance(body["data"], list)


class TestRefusedWithout:
    def test_9_6_methods_are_refused(self, kibana_client):
        if capability_available(
            "fleet_agents.restarts", kibana_client.server_version()
        ):
            pytest.skip("This Kibana line routes the 9.6 additions")
        k = kibana_client
        for capability, call in (
            ("fleet_agents.restarts", lambda: k.fleet_agents.restart(agent_id="x")),
            (
                "fleet_agents.restarts",
                lambda: k.fleet_agents.bulk_restart(agents=["x"]),
            ),
            (
                "fleet_enrollment.rotate_uninstall_token",
                lambda: k.fleet_enrollment.rotate_uninstall_token(agent_policy_id="x"),
            ),
            (
                "fleet.get_data_streams_data",
                lambda: k.fleet.get_data_streams_data(
                    data_streams="logs-x-default", start="2026-01-01T00:00:00.000Z"
                ),
            ),
            (
                "synthetics.bulk_create_monitors",
                lambda: k.synthetics.bulk_create_monitors(monitors=[{}]),
            ),
            (
                "entity_analytics.history_snapshot",
                lambda: k.entity_analytics.enable_entity_store_history_snapshot(),
            ),
            (
                "entity_analytics.history_snapshot",
                lambda: k.entity_analytics.disable_entity_store_history_snapshot(),
            ),
        ):
            with pytest.raises(KibanaVersionError) as excinfo:
                call()
            assert excinfo.value.capability == capability
