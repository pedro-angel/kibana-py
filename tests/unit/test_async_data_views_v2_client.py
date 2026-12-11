"""Unit tests for AsyncDataViewsV2Client: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_data_views_v2_integration.py.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.data_views_v2 import AsyncDataViewsV2Client
from kibana.exceptions import KibanaVersionError

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "get_all",
        "GET",
        "/api/data_views/v2",
        {"page": 2, "per_page": 2, "query": "v"},
        None,
        {"page": 2, "per_page": 2, "query": "v"},
        {},
        "data_views_v2",
    ),
    (
        "create",
        "POST",
        "/api/data_views/v2",
        {
            "index_pattern": "v",
            "name": "v",
            "time_field": "v",
            "allow_hidden_indices": True,
            "field_filters": [{"k": "v"}],
            "field_settings": {"k": "v"},
        },
        {
            "index_pattern": "v",
            "name": "v",
            "time_field": "v",
            "allow_hidden_indices": True,
            "field_filters": [{"k": "v"}],
            "field_settings": {"k": "v"},
        },
        None,
        {"index_pattern": "v"},
        "data_views_v2",
    ),
    (
        "get",
        "GET",
        "/api/data_views/v2/id%201%2Fx",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "data_views_v2",
    ),
    (
        "update",
        "PUT",
        "/api/data_views/v2/id%201%2Fx",
        {
            "id": "id 1/x",
            "index_pattern": "v",
            "name": "v",
            "time_field": "v",
            "allow_hidden_indices": True,
            "field_filters": [{"k": "v"}],
            "field_settings": {"k": "v"},
        },
        {
            "index_pattern": "v",
            "name": "v",
            "time_field": "v",
            "allow_hidden_indices": True,
            "field_filters": [{"k": "v"}],
            "field_settings": {"k": "v"},
        },
        None,
        {"id": "id 1/x", "index_pattern": "v"},
        "data_views_v2",
    ),
    (
        "delete",
        "DELETE",
        "/api/data_views/v2/id%201%2Fx",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        "data_views_v2",
    ),
]

ID_METHODS = [("get", "id"), ("update", "id"), ("delete", "id")]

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
    assert isinstance(client.data_views_v2, AsyncDataViewsV2Client)


def test_every_method_has_a_case():
    public = {
        name
        for name in dir(AsyncDataViewsV2Client)
        if not name.startswith("_")
        and callable(getattr(AsyncDataViewsV2Client, name))
        and name in vars(AsyncDataViewsV2Client)
    }
    assert public == {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
async def test_sends_the_documented_request(
    client, mock_async_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    await getattr(client.data_views_v2, name)(**kwargs)
    call = mock_async_transport.perform_request.call_args
    assert call[1]["method"] == verb
    assert call[1]["target"].split("?")[0] == path
    assert call[1].get("body") == body
    if params:
        query = call[1]["target"].split("?", 1)[1]
        for key in params:
            assert f"{key}=" in query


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
    await getattr(client.data_views_v2, name)(**minimal)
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
    await getattr(client.data_views_v2, name)(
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
        await getattr(client.data_views_v2, name)(**kwargs)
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
        await getattr(client.data_views_v2, name)(**minimal)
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
    await getattr(client.data_views_v2, name)(**minimal)
    sent = _api_calls(mock_async_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]
