"""Unit tests for SyntheticsClient: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_synthetics_integration.py.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._sync.client import Kibana
from kibana._sync.client.synthetics import SyntheticsClient
from kibana.exceptions import KibanaVersionError

from .query_params import assert_query_params

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "bulk_create_monitors",
        "POST",
        "/api/synthetics/monitors/_bulk_create",
        {"monitors": [{"k": "v"}]},
        {"monitors": [{"k": "v"}]},
        None,
        {"monitors": [{"k": "v"}]},
        "synthetics.bulk_create_monitors",
    ),
    (
        "bulk_update_monitors",
        "PUT",
        "/api/synthetics/monitors/_bulk_update",
        {"updates": [{"k": "v"}]},
        {"updates": [{"k": "v"}]},
        None,
        {"updates": [{"k": "v"}]},
        None,
    ),
]

ID_METHODS = []

STATUS_OLD = {"version": {"number": "9.5.7"}}
STATUS_NEW = {"version": {"number": "9.6.0"}}


def _response(body, status=200):
    return ObjectApiResponse(body=body, meta=Mock(status=status, headers={}))


def _on_version(mock_transport, status_body):
    """Answer /api/status with *status_body* and every other call with ``{}``."""

    def respond(*_args, **kwargs):
        if kwargs.get("target", "").startswith("/api/status"):
            return _response(status_body)
        return _response({})

    mock_transport.perform_request.side_effect = respond


def _api_calls(mock_transport):
    return [
        call
        for call in mock_transport.perform_request.call_args_list
        if not call[1]["target"].startswith("/api/status")
    ]


@pytest.fixture
def client(mock_transport):
    mock_transport.perform_request.return_value = _response({})
    return Kibana(_transport=mock_transport)


def test_namespace_is_wired(client):
    assert isinstance(client.synthetics, SyntheticsClient)


def test_every_case_names_a_method():
    # The namespace predates these cases; its older methods are tested elsewhere,
    # so this checks only that no case names a method that does not exist.
    public = {
        name
        for name in dir(SyntheticsClient)
        if not name.startswith("_")
        and callable(getattr(SyntheticsClient, name))
        and name in vars(SyntheticsClient)
    }
    assert public >= {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
def test_sends_the_documented_request(
    client, mock_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    getattr(client.synthetics, name)(**kwargs)
    call = mock_transport.perform_request.call_args
    assert call[1]["method"] == verb
    assert call[1]["target"].split("?")[0] == path
    assert call[1].get("body") == body
    assert_query_params(call[1]["target"], params)


@pytest.mark.parametrize(
    "name,verb,path,_kwargs,_body,_params,minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
def test_required_arguments_alone_are_enough(
    client, mock_transport, name, verb, path, _kwargs, _body, _params, minimal, _cap
):
    getattr(client.synthetics, name)(**minimal)
    call = mock_transport.perform_request.call_args
    assert call[1]["method"] == verb
    assert call[1]["target"].split("?")[0] == path


@pytest.mark.parametrize(
    "name,_verb,path,kwargs,_body,_params,_minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
def test_space_id_prefixes_the_path(
    mock_transport, name, _verb, path, kwargs, _body, _params, _minimal, _cap
):
    mock_transport.perform_request.return_value = _response({})
    client = Kibana(_transport=mock_transport)
    getattr(client.synthetics, name)(**kwargs, space_id="ops", validate_spaces=False)
    target = mock_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


GATED = [case for case in CASES if case[7]]


@pytest.mark.parametrize(
    "name,_verb,_path,_kwargs,_body,_params,minimal,cap",
    GATED,
    ids=[c[0] for c in GATED],
)
def test_refused_on_a_supported_line_without_the_api(
    client, mock_transport, name, _verb, _path, _kwargs, _body, _params, minimal, cap
):
    _on_version(mock_transport, STATUS_OLD)
    with pytest.raises(KibanaVersionError) as excinfo:
        getattr(client.synthetics, name)(**minimal)
    assert excinfo.value.capability == cap
    assert _api_calls(mock_transport) == []


@pytest.mark.parametrize(
    "name,_verb,path,_kwargs,_body,_params,minimal,_cap",
    CASES,
    ids=[c[0] for c in CASES],
)
def test_sent_on_a_line_with_the_api(
    client, mock_transport, name, _verb, path, _kwargs, _body, _params, minimal, _cap
):
    _on_version(mock_transport, STATUS_NEW)
    getattr(client.synthetics, name)(**minimal)
    sent = _api_calls(mock_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]


UNGATED = [case for case in CASES if not case[7]]


@pytest.mark.parametrize(
    "name,_verb,path,_kwargs,_body,_params,minimal,_cap",
    UNGATED,
    ids=[c[0] for c in UNGATED],
)
def test_ungated_method_is_sent_on_the_oldest_line(
    client, mock_transport, name, _verb, path, _kwargs, _body, _params, minimal, _cap
):
    # bulk_update_monitors routes on 9.5 (measured on 9.5.7), so it is not gated.
    _on_version(mock_transport, STATUS_OLD)
    getattr(client.synthetics, name)(**minimal)
    sent = _api_calls(mock_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]
