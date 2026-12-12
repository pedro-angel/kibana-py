"""Unit tests for AsyncFleetEpmClient: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_fleet_epm_integration.py.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.fleet_epm import AsyncFleetEpmClient

from .query_params import assert_query_params

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "bulk_namespace_customization",
        "POST",
        "/api/fleet/epm/packages/_bulk_namespace_customization",
        {"packages": ["a", "b"], "enable": ["a", "b"], "disable": ["a", "b"]},
        {"packages": ["a", "b"], "enable": ["a", "b"], "disable": ["a", "b"]},
        None,
        {"packages": ["a", "b"]},
        None,
    )
]

ID_METHODS = []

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
    assert isinstance(client.fleet_epm, AsyncFleetEpmClient)


def test_every_case_names_a_method():
    # The namespace predates these cases; its older methods are tested elsewhere,
    # so this checks only that no case names a method that does not exist.
    public = {
        name
        for name in dir(AsyncFleetEpmClient)
        if not name.startswith("_")
        and callable(getattr(AsyncFleetEpmClient, name))
        and name in vars(AsyncFleetEpmClient)
    }
    assert public >= {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
async def test_sends_the_documented_request(
    client, mock_async_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    await getattr(client.fleet_epm, name)(**kwargs)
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
    await getattr(client.fleet_epm, name)(**minimal)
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
    await getattr(client.fleet_epm, name)(
        **kwargs, space_id="ops", validate_spaces=False
    )
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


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
    await getattr(client.fleet_epm, name)(**minimal)
    sent = _api_calls(mock_async_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]
