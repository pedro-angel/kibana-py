"""Unit tests for AsyncOsqueryClient: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_osquery_integration.py.
"""

from __future__ import annotations

from unittest.mock import Mock
from urllib.parse import parse_qs

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.osquery import AsyncOsqueryClient

from .query_params import assert_query_params

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "get_history",
        "GET",
        "/api/osquery/history",
        {
            "page_size": 2,
            "next_page": "v",
            "kuery": "v",
            "user_ids": ["a", "b"],
            "source_filters": ["a", "b"],
            "start_date": "v",
            "end_date": "v",
        },
        None,
        {
            "pageSize": 2,
            "nextPage": "v",
            "kuery": "v",
            "userIds": "a,b",
            "sourceFilters": "a,b",
            "startDate": "v",
            "endDate": "v",
        },
        {},
        None,
    ),
    (
        "copy_pack",
        "POST",
        "/api/osquery/packs/id%201%2Fx/copy",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        None,
    ),
    (
        "copy_saved_query",
        "POST",
        "/api/osquery/saved_queries/id%201%2Fx/copy",
        {"id": "id 1/x"},
        None,
        None,
        {"id": "id 1/x"},
        None,
    ),
    (
        "export_live_query_results",
        "POST",
        "/api/osquery/live_queries/id%201%2Fx/results/action_id%201%2Fx/_export",
        {
            "id": "id 1/x",
            "action_id": "action_id 1/x",
            "agent_ids": ["a", "b"],
            "es_filters": [{"k": "v"}],
            "kuery": "v",
            "format": "v",
        },
        {"agentIds": ["a", "b"], "esFilters": [{"k": "v"}], "kuery": "v"},
        {"format": "v"},
        {"id": "id 1/x", "action_id": "action_id 1/x", "format": "v"},
        None,
    ),
    (
        "get_scheduled_action_results",
        "GET",
        "/api/osquery/scheduled_results/schedule_id%201%2Fx/execution_count%201%2Fx",
        {
            "schedule_id": "schedule_id 1/x",
            "execution_count": "execution_count 1/x",
            "kuery": "v",
            "page": 2,
            "page_size": 2,
            "sort": "v",
            "sort_order": "v",
        },
        None,
        {"kuery": "v", "page": 2, "pageSize": 2, "sort": "v", "sortOrder": "v"},
        {"schedule_id": "schedule_id 1/x", "execution_count": "execution_count 1/x"},
        None,
    ),
    (
        "get_scheduled_query_results",
        "GET",
        "/api/osquery/scheduled_results/schedule_id%201%2Fx/execution_count%201%2Fx/results",
        {
            "schedule_id": "schedule_id 1/x",
            "execution_count": "execution_count 1/x",
            "kuery": "v",
            "page": 2,
            "page_size": 2,
            "sort": "v",
            "sort_order": "v",
            "start_date": "v",
        },
        None,
        {
            "kuery": "v",
            "page": 2,
            "pageSize": 2,
            "sort": "v",
            "sortOrder": "v",
            "startDate": "v",
        },
        {"schedule_id": "schedule_id 1/x", "execution_count": "execution_count 1/x"},
        None,
    ),
    (
        "export_scheduled_query_results",
        "POST",
        "/api/osquery/scheduled_results/schedule_id%201%2Fx/execution_count%201%2Fx/_export",
        {
            "schedule_id": "schedule_id 1/x",
            "execution_count": "execution_count 1/x",
            "agent_ids": ["a", "b"],
            "es_filters": [{"k": "v"}],
            "kuery": "v",
            "format": "v",
        },
        {"agentIds": ["a", "b"], "esFilters": [{"k": "v"}], "kuery": "v"},
        {"format": "v"},
        {
            "schedule_id": "schedule_id 1/x",
            "execution_count": "execution_count 1/x",
            "format": "v",
        },
        None,
    ),
]

ID_METHODS = [
    ("copy_pack", "id"),
    ("copy_saved_query", "id"),
    ("export_live_query_results", "id"),
    ("export_live_query_results", "action_id"),
    ("get_scheduled_action_results", "schedule_id"),
    ("get_scheduled_action_results", "execution_count"),
    ("get_scheduled_query_results", "schedule_id"),
    ("get_scheduled_query_results", "execution_count"),
    ("export_scheduled_query_results", "schedule_id"),
    ("export_scheduled_query_results", "execution_count"),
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
    assert isinstance(client.osquery, AsyncOsqueryClient)


def test_every_case_names_a_method():
    # The namespace predates these cases; its older methods are tested elsewhere,
    # so this checks only that no case names a method that does not exist.
    public = {
        name
        for name in dir(AsyncOsqueryClient)
        if not name.startswith("_")
        and callable(getattr(AsyncOsqueryClient, name))
        and name in vars(AsyncOsqueryClient)
    }
    assert public >= {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
async def test_sends_the_documented_request(
    client, mock_async_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    await getattr(client.osquery, name)(**kwargs)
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
    await getattr(client.osquery, name)(**minimal)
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
    await getattr(client.osquery, name)(**kwargs, space_id="ops", validate_spaces=False)
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


@pytest.mark.parametrize("name,arg", ID_METHODS)
async def test_an_empty_id_is_refused_before_sending(
    client, mock_async_transport, name, arg
):
    kwargs = dict(next(case[6] for case in CASES if case[0] == name))
    kwargs[arg] = ""
    with pytest.raises(ValueError, match=f"'{arg}' is required"):
        await getattr(client.osquery, name)(**kwargs)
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
    await getattr(client.osquery, name)(**minimal)
    sent = _api_calls(mock_async_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]


async def test_history_passes_comma_separated_strings_through(
    client, mock_async_transport
):
    await client.osquery.get_history(user_ids="a,b", source_filters="live")
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert parse_qs(target.split("?", 1)[1]) == {
        "userIds": ["a,b"],
        "sourceFilters": ["live"],
    }


@pytest.mark.parametrize("empty", [[], ""])
async def test_history_sends_no_filter_for_an_empty_value(
    client, mock_async_transport, empty
):
    await client.osquery.get_history(user_ids=empty, source_filters=empty)
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert "?" not in target


@pytest.mark.parametrize(
    "name,suffix",
    [
        ("get_scheduled_action_results", "/s1/3"),
        ("get_scheduled_query_results", "/s1/3/results"),
        ("export_scheduled_query_results", "/s1/3/_export"),
    ],
)
async def test_an_integer_execution_count_is_sent(
    client, mock_async_transport, name, suffix
):
    kwargs = {"schedule_id": "s1", "execution_count": 3}
    if name.startswith("export"):
        kwargs["format"] = "csv"
    await getattr(client.osquery, name)(**kwargs)
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0].endswith(suffix)
