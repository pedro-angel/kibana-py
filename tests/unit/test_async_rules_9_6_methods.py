"""Unit tests for AsyncRulesClient: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_alerting_integration.py.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.alerting import AsyncRulesClient

from .query_params import assert_query_params

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "snooze_alert",
        "POST",
        "/api/alerting/rule/rule_id%201%2Fx/alert/alert_id%201%2Fx/_snooze",
        {
            "rule_id": "rule_id 1/x",
            "alert_id": "alert_id 1/x",
            "expires_at": "v",
            "conditions": [{"k": "v"}],
            "condition_operator": "v",
            "validate_alerts_existence": True,
        },
        {"expires_at": "v", "conditions": [{"k": "v"}], "condition_operator": "v"},
        {"validate_alerts_existence": True},
        {"rule_id": "rule_id 1/x", "alert_id": "alert_id 1/x"},
        None,
    ),
    (
        "unsnooze_alert",
        "POST",
        "/api/alerting/rule/rule_id%201%2Fx/alert/alert_id%201%2Fx/_unsnooze",
        {"rule_id": "rule_id 1/x", "alert_id": "alert_id 1/x"},
        None,
        None,
        {"rule_id": "rule_id 1/x", "alert_id": "alert_id 1/x"},
        None,
    ),
    (
        "get_query_inspector",
        "GET",
        "/api/alerting/rule/id%201%2Fx/query_inspector",
        {"id": "id 1/x", "mode": "v", "alert_id": "v"},
        None,
        {"mode": "v", "alert_id": "v"},
        {"id": "id 1/x"},
        None,
    ),
]

ID_METHODS = [
    ("snooze_alert", "rule_id"),
    ("snooze_alert", "alert_id"),
    ("unsnooze_alert", "rule_id"),
    ("unsnooze_alert", "alert_id"),
    ("get_query_inspector", "id"),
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
    assert isinstance(client.alerting.rule, AsyncRulesClient)


def test_every_case_names_a_method():
    # The namespace predates these cases; its older methods are tested elsewhere,
    # so this checks only that no case names a method that does not exist.
    public = {
        name
        for name in dir(AsyncRulesClient)
        if not name.startswith("_")
        and callable(getattr(AsyncRulesClient, name))
        and name in vars(AsyncRulesClient)
    }
    assert public >= {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
async def test_sends_the_documented_request(
    client, mock_async_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    await getattr(client.alerting.rule, name)(**kwargs)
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
    await getattr(client.alerting.rule, name)(**minimal)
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
    await getattr(client.alerting.rule, name)(
        **kwargs, space_id="ops", validate_spaces=False
    )
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


@pytest.mark.parametrize("name,arg", ID_METHODS)
async def test_an_empty_id_is_refused_before_sending(
    client, mock_async_transport, name, arg
):
    kwargs = dict(next(case[6] for case in CASES if case[0] == name))
    kwargs[arg] = ""
    with pytest.raises(ValueError, match=f"'{arg}' is required"):
        await getattr(client.alerting.rule, name)(**kwargs)
    assert mock_async_transport.perform_request.call_count == 0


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
    await getattr(client.alerting.rule, name)(**minimal)
    sent = _api_calls(mock_async_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]
