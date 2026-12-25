"""Unit tests for AsyncAlertingV2Client: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_alerting_v2_integration.py.
"""

from __future__ import annotations

import warnings
from unittest.mock import AsyncMock, Mock, call, patch

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.alerting_v2 import AsyncAlertingV2Client
from kibana.exceptions import KibanaVersionError

from .query_params import assert_query_params

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "list_rules",
        "GET",
        "/api/alerting/v2/rules",
        {
            "page": 2,
            "per_page": 2,
            "filter": "v",
            "search": "v",
            "sort_field": "v",
            "sort_order": "v",
        },
        None,
        {
            "page": 2,
            "per_page": 2,
            "filter": "v",
            "search": "v",
            "sort_field": "v",
            "sort_order": "v",
        },
        {},
        "alerting_v2",
    ),
    (
        "get_rule",
        "GET",
        "/api/alerting/v2/rules/id%201%2Fx",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "create_rule",
        "POST",
        "/api/alerting/v2/rules",
        {
            "kind": "v",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
            "artifacts": [{"k": "v"}],
            "grouping": {"k": "v"},
            "no_data": {"k": "v"},
            "recovery": {"k": "v"},
            "state_transition": {"k": "v"},
            "time_field": "v",
        },
        {
            "kind": "v",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
            "artifacts": [{"k": "v"}],
            "grouping": {"k": "v"},
            "no_data": {"k": "v"},
            "recovery": {"k": "v"},
            "state_transition": {"k": "v"},
            "time_field": "v",
        },
        None,
        {
            "kind": "v",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
        },
        "alerting_v2",
    ),
    (
        "put_rule",
        "PUT",
        "/api/alerting/v2/rules/id%201%2Fx",
        {
            "id": "id 1/x",
            "kind": "v",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
            "artifacts": [{"k": "v"}],
            "grouping": {"k": "v"},
            "no_data": {"k": "v"},
            "recovery": {"k": "v"},
            "state_transition": {"k": "v"},
            "time_field": "v",
            "enabled": True,
        },
        {
            "kind": "v",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
            "artifacts": [{"k": "v"}],
            "grouping": {"k": "v"},
            "no_data": {"k": "v"},
            "recovery": {"k": "v"},
            "state_transition": {"k": "v"},
            "time_field": "v",
            "enabled": True,
        },
        None,
        {
            "id": "id 1/x",
            "kind": "v",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
        },
        "alerting_v2",
    ),
    (
        "update_rule",
        "PATCH",
        "/api/alerting/v2/rules/id%201%2Fx",
        {
            "id": "id 1/x",
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
            "artifacts": [{"k": "v"}],
            "grouping": {"k": "v"},
            "no_data": {"k": "v"},
            "recovery": {"k": "v"},
            "state_transition": {"k": "v"},
            "time_field": "v",
        },
        {
            "metadata": {"k": "v"},
            "query": {"k": "v"},
            "schedule": {"k": "v"},
            "artifacts": [{"k": "v"}],
            "grouping": {"k": "v"},
            "no_data": {"k": "v"},
            "recovery": {"k": "v"},
            "state_transition": {"k": "v"},
            "time_field": "v",
        },
        None,
        # An update without a field is deprecated, so the smallest call names one.
        {"id": "id 1/x", "metadata": {"k": "v"}},
        "alerting_v2",
    ),
    (
        "delete_rule",
        "DELETE",
        "/api/alerting/v2/rules/id%201%2Fx",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "enable_rule",
        "POST",
        "/api/alerting/v2/rules/id%201%2Fx/_enable",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "disable_rule",
        "POST",
        "/api/alerting/v2/rules/id%201%2Fx/_disable",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "run_rule",
        "POST",
        "/api/alerting/v2/rules/id%201%2Fx/_run",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "bulk_create_rules",
        "POST",
        "/api/alerting/v2/rules/_bulk_create",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "bulk_get_rules",
        "POST",
        "/api/alerting/v2/rules/_bulk_get",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_delete_rules",
        "POST",
        "/api/alerting/v2/rules/_bulk_delete",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_enable_rules",
        "POST",
        "/api/alerting/v2/rules/_bulk_enable",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_disable_rules",
        "POST",
        "/api/alerting/v2/rules/_bulk_disable",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_update_rules_api_key",
        "POST",
        "/api/alerting/v2/rules/_bulk_update_api_key",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "delete_rules_by_query",
        "POST",
        "/api/alerting/v2/rules/_delete_by_query",
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        None,
        {},
        "alerting_v2",
    ),
    (
        "enable_rules_by_query",
        "POST",
        "/api/alerting/v2/rules/_enable_by_query",
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        None,
        {},
        "alerting_v2",
    ),
    (
        "disable_rules_by_query",
        "POST",
        "/api/alerting/v2/rules/_disable_by_query",
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        None,
        {},
        "alerting_v2",
    ),
    (
        "update_rules_api_key_by_query",
        "POST",
        "/api/alerting/v2/rules/_update_api_key_by_query",
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        {"filter": "v", "search": "v", "match_all": True, "force": True},
        None,
        {},
        "alerting_v2",
    ),
    (
        "get_rule_execution_history",
        "GET",
        "/api/alerting/v2/execution_history/rules",
        {
            "page": 2,
            "per_page": 2,
            "sort_field": "v",
            "sort_order": "v",
            "from_": "v",
            "to": "v",
            "search": "v",
            "rule_ids": ["a", "b"],
            "outcomes": ["a", "b"],
        },
        None,
        {
            "page": 2,
            "per_page": 2,
            "sort_field": "v",
            "sort_order": "v",
            "from": "v",
            "to": "v",
            "search": "v",
            "rule_ids": ["a", "b"],
            "outcomes": ["a", "b"],
        },
        {},
        "alerting_v2",
    ),
    (
        "list_action_policies",
        "GET",
        "/api/alerting/v2/action_policies",
        {
            "page": 2,
            "per_page": 2,
            "filter": "v",
            "search": "v",
            "sort_field": "v",
            "sort_order": "v",
        },
        None,
        {
            "page": 2,
            "per_page": 2,
            "filter": "v",
            "search": "v",
            "sort_field": "v",
            "sort_order": "v",
        },
        {},
        "alerting_v2",
    ),
    (
        "get_action_policy",
        "GET",
        "/api/alerting/v2/action_policies/id%201%2Fx",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "create_action_policy",
        "POST",
        "/api/alerting/v2/action_policies",
        {
            "name": "v",
            "destinations": [{"k": "v"}],
            "description": "v",
            "grouping": {"k": "v"},
            "matcher": {"k": "v"},
            "throttle": {"k": "v"},
        },
        {
            "name": "v",
            "destinations": [{"k": "v"}],
            "description": "v",
            "grouping": {"k": "v"},
            "matcher": {"k": "v"},
            "throttle": {"k": "v"},
        },
        None,
        {"name": "v", "destinations": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "put_action_policy",
        "PUT",
        "/api/alerting/v2/action_policies/id%201%2Fx",
        {
            "id": "id 1/x",
            "name": "v",
            "destinations": [{"k": "v"}],
            "description": "v",
            "grouping": {"k": "v"},
            "matcher": {"k": "v"},
            "throttle": {"k": "v"},
        },
        {
            "name": "v",
            "destinations": [{"k": "v"}],
            "description": "v",
            "grouping": {"k": "v"},
            "matcher": {"k": "v"},
            "throttle": {"k": "v"},
        },
        None,
        {"id": "id 1/x", "name": "v", "destinations": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "update_action_policy",
        "PATCH",
        "/api/alerting/v2/action_policies/id%201%2Fx",
        {
            "id": "id 1/x",
            "name": "v",
            "destinations": [{"k": "v"}],
            "description": "v",
            "grouping": {"k": "v"},
            "matcher": {"k": "v"},
            "throttle": {"k": "v"},
        },
        {
            "name": "v",
            "destinations": [{"k": "v"}],
            "description": "v",
            "grouping": {"k": "v"},
            "matcher": {"k": "v"},
            "throttle": {"k": "v"},
        },
        None,
        {"id": "id 1/x", "name": "v"},
        "alerting_v2",
    ),
    (
        "delete_action_policy",
        "DELETE",
        "/api/alerting/v2/action_policies/id%201%2Fx",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "enable_action_policy",
        "POST",
        "/api/alerting/v2/action_policies/id%201%2Fx/_enable",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "disable_action_policy",
        "POST",
        "/api/alerting/v2/action_policies/id%201%2Fx/_disable",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "snooze_action_policy",
        "POST",
        "/api/alerting/v2/action_policies/id%201%2Fx/_snooze",
        {"id": "id 1/x", "snoozed_until": "v"},
        {"snoozed_until": "v"},
        None,
        {"id": "id 1/x", "snoozed_until": "v"},
        "alerting_v2",
    ),
    (
        "unsnooze_action_policy",
        "POST",
        "/api/alerting/v2/action_policies/id%201%2Fx/_unsnooze",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "update_action_policy_api_key",
        "POST",
        "/api/alerting/v2/action_policies/id%201%2Fx/_update_api_key",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "bulk_delete_action_policies",
        "POST",
        "/api/alerting/v2/action_policies/_bulk_delete",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_enable_action_policies",
        "POST",
        "/api/alerting/v2/action_policies/_bulk_enable",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_disable_action_policies",
        "POST",
        "/api/alerting/v2/action_policies/_bulk_disable",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_snooze_action_policies",
        "POST",
        "/api/alerting/v2/action_policies/_bulk_snooze",
        {"ids": ["a", "b"], "snoozed_until": "v"},
        {"ids": ["a", "b"], "snoozed_until": "v"},
        None,
        {"ids": ["a", "b"], "snoozed_until": "v"},
        "alerting_v2",
    ),
    (
        "bulk_unsnooze_action_policies",
        "POST",
        "/api/alerting/v2/action_policies/_bulk_unsnooze",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_update_action_policies_api_key",
        "POST",
        "/api/alerting/v2/action_policies/_bulk_update_api_key",
        {"ids": ["a", "b"]},
        {"ids": ["a", "b"]},
        None,
        {"ids": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "get_action_policy_execution_history",
        "GET",
        "/api/alerting/v2/execution_history/action_policies",
        {
            "page": 2,
            "per_page": 2,
            "sort_field": "v",
            "sort_order": "v",
            "from_": "v",
            "to": "v",
            "search": "v",
            "rule_ids": ["a", "b"],
            "outcomes": ["a", "b"],
            "alert_ids": ["a", "b"],
        },
        None,
        {
            "page": 2,
            "per_page": 2,
            "sort_field": "v",
            "sort_order": "v",
            "from": "v",
            "to": "v",
            "search": "v",
            "rule_ids": ["a", "b"],
            "outcomes": ["a", "b"],
            "alert_ids": ["a", "b"],
        },
        {},
        "alerting_v2",
    ),
    (
        "ack_alert",
        "POST",
        "/api/alerting/v2/alerts/id%201%2Fx/_ack",
        {"id": "id 1/x"},
        {},
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "unack_alert",
        "POST",
        "/api/alerting/v2/alerts/id%201%2Fx/_unack",
        {"id": "id 1/x"},
        {},
        None,
        {"id": "id 1/x"},
        "alerting_v2",
    ),
    (
        "activate_alert",
        "POST",
        "/api/alerting/v2/alerts/id%201%2Fx/_activate",
        {"id": "id 1/x", "reason": "v"},
        {"reason": "v"},
        None,
        {"id": "id 1/x", "reason": "v"},
        "alerting_v2",
    ),
    (
        "deactivate_alert",
        "POST",
        "/api/alerting/v2/alerts/id%201%2Fx/_deactivate",
        {"id": "id 1/x", "reason": "v"},
        {"reason": "v"},
        None,
        {"id": "id 1/x", "reason": "v"},
        "alerting_v2",
    ),
    (
        "assign_alert",
        "POST",
        "/api/alerting/v2/alerts/id%201%2Fx/_assign",
        {"id": "id 1/x", "assignee_uid": "u_1"},
        {"assignee_uid": "u_1"},
        None,
        {"id": "id 1/x", "assignee_uid": "u_1"},
        "alerting_v2",
    ),
    (
        "tag_alert",
        "POST",
        "/api/alerting/v2/alerts/id%201%2Fx/_tag",
        {"id": "id 1/x", "tags": ["a", "b"]},
        {"tags": ["a", "b"]},
        None,
        {"id": "id 1/x", "tags": ["a", "b"]},
        "alerting_v2",
    ),
    (
        "bulk_ack_alerts",
        "POST",
        "/api/alerting/v2/alerts/_bulk_ack",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "bulk_unack_alerts",
        "POST",
        "/api/alerting/v2/alerts/_bulk_unack",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "bulk_activate_alerts",
        "POST",
        "/api/alerting/v2/alerts/_bulk_activate",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "bulk_deactivate_alerts",
        "POST",
        "/api/alerting/v2/alerts/_bulk_deactivate",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "bulk_assign_alerts",
        "POST",
        "/api/alerting/v2/alerts/_bulk_assign",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
    (
        "bulk_tag_alerts",
        "POST",
        "/api/alerting/v2/alerts/_bulk_tag",
        {"items": [{"k": "v"}]},
        {"items": [{"k": "v"}]},
        None,
        {"items": [{"k": "v"}]},
        "alerting_v2",
    ),
]

ID_METHODS = [
    ("get_rule", "id"),
    ("put_rule", "id"),
    ("update_rule", "id"),
    ("delete_rule", "id"),
    ("enable_rule", "id"),
    ("disable_rule", "id"),
    ("run_rule", "id"),
    ("get_action_policy", "id"),
    ("put_action_policy", "id"),
    ("update_action_policy", "id"),
    ("delete_action_policy", "id"),
    ("enable_action_policy", "id"),
    ("disable_action_policy", "id"),
    ("snooze_action_policy", "id"),
    ("unsnooze_action_policy", "id"),
    ("update_action_policy_api_key", "id"),
    ("ack_alert", "id"),
    ("unack_alert", "id"),
    ("activate_alert", "id"),
    ("deactivate_alert", "id"),
    ("assign_alert", "id"),
    ("tag_alert", "id"),
]

STATUS_OLD = {"version": {"number": "9.5.7"}}
STATUS_NEW = {"version": {"number": "9.6.0"}}


def _response(body, status=200):
    return ObjectApiResponse(body=body, meta=Mock(status=status, headers={}))


def _on_version(mock_async_transport, status_body):
    """Answer /api/status with *status_body* and every other call with ``{}``."""

    def respond(*_args, **kwargs):
        if kwargs.get("target", "").startswith("/api/status"):
            return _response(status_body)
        return _response({})

    mock_async_transport.perform_request.side_effect = respond


def _api_calls(mock_async_transport):
    return [
        call
        for call in mock_async_transport.perform_request.call_args_list
        if not call[1]["target"].startswith("/api/status")
    ]


@pytest.fixture
def client(mock_async_transport):
    mock_async_transport.perform_request.return_value = _response({})
    return AsyncKibana(_transport=mock_async_transport)


def test_namespace_is_wired(client):
    assert isinstance(client.alerting_v2, AsyncAlertingV2Client)


def test_every_method_has_a_case():
    public = {
        name
        for name in dir(AsyncAlertingV2Client)
        if not name.startswith("_")
        and callable(getattr(AsyncAlertingV2Client, name))
        and name in vars(AsyncAlertingV2Client)
    }
    assert public == {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
async def test_sends_the_documented_request(
    client, mock_async_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    await getattr(client.alerting_v2, name)(**kwargs)
    call = mock_async_transport.perform_request.call_args
    assert call[1]["method"] == verb
    assert call[1]["target"].split("?")[0] == path
    assert call[1].get("body") == body
    assert_query_params(call[1]["target"], params)


@pytest.mark.parametrize(
    "name,verb,path,_kwargs,_body,_params,minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
async def test_required_arguments_alone_are_enough(
    client,
    mock_async_transport,
    name,
    verb,
    path,
    _kwargs,
    _body,
    _params,
    minimal,
    _cap,
):
    await getattr(client.alerting_v2, name)(**minimal)
    call = mock_async_transport.perform_request.call_args
    assert call[1]["method"] == verb
    assert call[1]["target"].split("?")[0] == path


@pytest.mark.parametrize(
    "name,_verb,path,kwargs,_body,_params,_minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
async def test_space_id_prefixes_the_path(
    mock_async_transport, name, _verb, path, kwargs, _body, _params, _minimal, _cap
):
    mock_async_transport.perform_request.return_value = _response({})
    client = AsyncKibana(_transport=mock_async_transport)
    await getattr(client.alerting_v2, name)(
        **kwargs, space_id="ops", validate_spaces=False
    )
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


@pytest.mark.parametrize(
    "name,_verb,_path,kwargs,_body,_params,_minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
@pytest.mark.parametrize("validate", [True, False])
async def test_validate_spaces_is_forwarded(
    mock_async_transport,
    name,
    _verb,
    _path,
    kwargs,
    _body,
    _params,
    _minimal,
    _cap,
    validate,
):
    mock_async_transport.perform_request.return_value = _response({})
    client = AsyncKibana(_transport=mock_async_transport)
    with patch.object(
        AsyncAlertingV2Client, "_validate_space_exists", new_callable=AsyncMock
    ) as exists:
        await getattr(client.alerting_v2, name)(
            **kwargs, space_id="ops", validate_spaces=validate
        )
    assert exists.await_args_list == ([call("ops")] if validate else [])


@pytest.mark.parametrize("name,arg", ID_METHODS)
async def test_an_empty_id_is_refused_before_sending(
    client, mock_async_transport, name, arg
):
    kwargs = dict(next(case[6] for case in CASES if case[0] == name))
    kwargs[arg] = ""
    with pytest.raises(ValueError, match=f"'{arg}' is required"):
        await getattr(client.alerting_v2, name)(**kwargs)
    assert mock_async_transport.perform_request.call_count == 0


GATED = [case for case in CASES if case[7]]


@pytest.mark.parametrize(
    "name,_verb,_path,_kwargs,_body,_params,minimal,cap",
    GATED,
    ids=[c[0] for c in GATED],
)
async def test_refused_on_a_supported_line_without_the_api(
    client,
    mock_async_transport,
    name,
    _verb,
    _path,
    _kwargs,
    _body,
    _params,
    minimal,
    cap,
):
    _on_version(mock_async_transport, STATUS_OLD)
    with pytest.raises(KibanaVersionError) as excinfo:
        await getattr(client.alerting_v2, name)(**minimal)
    assert excinfo.value.capability == cap
    assert _api_calls(mock_async_transport) == []


@pytest.mark.parametrize(
    "name,_verb,path,_kwargs,_body,_params,minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
async def test_sent_on_a_line_with_the_api(
    client,
    mock_async_transport,
    name,
    _verb,
    path,
    _kwargs,
    _body,
    _params,
    minimal,
    _cap,
):
    _on_version(mock_async_transport, STATUS_NEW)
    await getattr(client.alerting_v2, name)(**minimal)
    sent = _api_calls(mock_async_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]


async def test_tag_alert_sends_null_to_clear_tags(client, mock_async_transport):
    await client.alerting_v2.tag_alert(id="a1", tags=None)
    call = mock_async_transport.perform_request.call_args
    assert call[1]["body"] == {"tags": None}


# ``clear`` sends a nullable PATCH field as JSON null, the only way a partial
# update can remove it (Kibana 9.6.0 OpenAPI spec marks these fields nullable).
CLEAR_CASES = [
    (
        "update_rule",
        ["artifacts", "grouping", "no_data", "recovery", "state_transition"],
    ),
    ("update_action_policy", ["description", "grouping", "matcher", "throttle"]),
]


@pytest.mark.parametrize("name,fields", CLEAR_CASES, ids=[c[0] for c in CLEAR_CASES])
async def test_clear_sends_json_null(client, mock_async_transport, name, fields):
    await getattr(client.alerting_v2, name)(id="r1", clear=fields)
    body = mock_async_transport.perform_request.call_args[1]["body"]
    assert body == dict.fromkeys(fields)


async def test_clear_combines_with_set_fields(client, mock_async_transport):
    await client.alerting_v2.update_rule(
        id="r1", schedule={"every": "1m"}, clear=["recovery"]
    )
    body = mock_async_transport.perform_request.call_args[1]["body"]
    assert body == {"schedule": {"every": "1m"}, "recovery": None}


@pytest.mark.parametrize(
    "name,field",
    [
        ("update_rule", "query"),
        ("update_rule", "metadata"),
        ("update_action_policy", "name"),
        ("update_action_policy", "destinations"),
    ],
)
async def test_clear_refuses_a_field_that_cannot_be_cleared(
    client, mock_async_transport, name, field
):
    with pytest.raises(ValueError, match="Cannot clear"):
        await getattr(client.alerting_v2, name)(id="r1", clear=[field])
    assert _api_calls(mock_async_transport) == []


async def test_clear_refuses_a_field_that_is_also_set(client, mock_async_transport):
    with pytest.raises(ValueError, match="both set and cleared"):
        await client.alerting_v2.update_action_policy(
            id="p1", matcher={"tags": ["a"]}, clear=["matcher"]
        )
    assert _api_calls(mock_async_transport) == []


async def test_clear_refuses_a_bare_string(client, mock_async_transport):
    with pytest.raises(TypeError, match="list of field names"):
        await client.alerting_v2.update_rule(id="r1", clear="grouping")
    assert _api_calls(mock_async_transport) == []


async def test_clear_accepts_a_field_listed_twice(client, mock_async_transport):
    await client.alerting_v2.update_rule(id="r1", clear=["grouping", "grouping"])
    body = mock_async_transport.perform_request.call_args[1]["body"]
    assert body == {"grouping": None}


# Kibana 9.6.0 answers 200 to an empty PATCH body and still moves the object's
# ``updated_at`` (and a rule's ``version``). Sending one is deprecated, not refused yet.
@pytest.mark.parametrize("name", ["update_rule", "update_action_policy"])
@pytest.mark.parametrize("kwargs", [{}, {"clear": []}], ids=["none", "empty-clear"])
async def test_an_empty_update_warns_and_is_still_sent(
    client, mock_async_transport, name, kwargs
):
    with pytest.warns(DeprecationWarning, match=rf"alerting_v2\.{name}\(\)") as caught:
        await getattr(client.alerting_v2, name)(id="r1", **kwargs)
    assert caught[0].filename == __file__
    assert [call[1]["body"] for call in _api_calls(mock_async_transport)] == [{}]


@pytest.mark.parametrize(
    "name,kwargs",
    [
        ("update_rule", {"metadata": {}}),
        ("update_rule", {"clear": ["grouping"]}),
        ("update_action_policy", {"matcher": {}}),
        ("update_action_policy", {"name": "v"}),
    ],
)
async def test_an_update_that_passes_a_field_does_not_warn(
    client, mock_async_transport, name, kwargs
):
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        await getattr(client.alerting_v2, name)(id="r1", **kwargs)
    assert len(_api_calls(mock_async_transport)) == 1
