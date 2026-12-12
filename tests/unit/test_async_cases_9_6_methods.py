"""Unit tests for AsyncCasesClient: what each method sends, and the version gate.

Each case names the request a method must send: verb, path (with path parameters
URL-encoded), JSON body and query parameters. The live behavior behind these shapes
is covered by tests/integration/test_cases_9_6_integration.py.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.cases import AsyncCasesClient
from kibana.exceptions import KibanaVersionError

from .query_params import assert_query_params

# (method, verb, path, every argument, expected body, expected query params,
#  the required arguments alone, the capability the method is gated on)
CASES = [
    (
        "find_attachments",
        "GET",
        "/api/cases/case_id%201%2Fx/attachments",
        {
            "case_id": "case_id 1/x",
            "type": "u_1",
            "page": 2,
            "per_page": 2,
            "sort_order": "v",
        },
        None,
        {"type": "u_1", "page": 2, "perPage": 2, "sortOrder": "v"},
        {"case_id": "case_id 1/x"},
        "cases.attachments",
    ),
    (
        "create_attachment",
        "POST",
        "/api/cases/case_id%201%2Fx/attachments",
        {
            "case_id": "case_id 1/x",
            "type": "v",
            "owner": "v",
            "attachment_ref_id": "u_1",
            "data": {"k": "v"},
            "metadata": {"k": "v"},
        },
        {
            "type": "v",
            "owner": "v",
            "attachmentId": "u_1",
            "data": {"k": "v"},
            "metadata": {"k": "v"},
        },
        None,
        {"case_id": "case_id 1/x", "type": "v", "owner": "v"},
        "cases.attachments",
    ),
    (
        "get_attachment",
        "GET",
        "/api/cases/case_id%201%2Fx/attachments/attachment_id%201%2Fx",
        {"case_id": "case_id 1/x", "attachment_id": "attachment_id 1/x"},
        None,
        None,
        {"case_id": "case_id 1/x", "attachment_id": "attachment_id 1/x"},
        "cases.attachments",
    ),
    (
        "replace_attachment",
        "PUT",
        "/api/cases/case_id%201%2Fx/attachments/attachment_id%201%2Fx",
        {
            "case_id": "case_id 1/x",
            "attachment_id": "attachment_id 1/x",
            "type": "v",
            "owner": "v",
            "version": "WzEsMV0=",
            "attachment_ref_id": "u_1",
            "data": {"k": "v"},
            "metadata": {"k": "v"},
        },
        {
            "type": "v",
            "owner": "v",
            "version": "WzEsMV0=",
            "attachmentId": "u_1",
            "data": {"k": "v"},
            "metadata": {"k": "v"},
        },
        None,
        {
            "case_id": "case_id 1/x",
            "attachment_id": "attachment_id 1/x",
            "type": "v",
            "owner": "v",
            "version": "WzEsMV0=",
        },
        "cases.attachments",
    ),
    (
        "delete_attachment",
        "DELETE",
        "/api/cases/case_id%201%2Fx/attachments/attachment_id%201%2Fx",
        {"case_id": "case_id 1/x", "attachment_id": "attachment_id 1/x"},
        None,
        None,
        {"case_id": "case_id 1/x", "attachment_id": "attachment_id 1/x"},
        "cases.attachments",
    ),
    (
        "delete_all_attachments",
        "DELETE",
        "/api/cases/case_id%201%2Fx/attachments",
        {"case_id": "case_id 1/x"},
        None,
        None,
        {"case_id": "case_id 1/x"},
        "cases.attachments",
    ),
    (
        "find_field_definitions",
        "GET",
        "/api/cases/field_definitions",
        {
            "owner": "u_1",
            "is_global": True,
            "page": 2,
            "per_page": 2,
            "sort_field": "v",
            "sort_order": "v",
            "search": "v",
        },
        None,
        {
            "owner": "u_1",
            "isGlobal": True,
            "page": 2,
            "perPage": 2,
            "sortField": "v",
            "sortOrder": "v",
            "search": "v",
        },
        {"owner": "u_1"},
        "cases.field_definitions",
    ),
    (
        "create_field_definition",
        "POST",
        "/api/cases/field_definitions",
        {
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "is_global": True,
            "dry_run": True,
        },
        {
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "isGlobal": True,
        },
        {"dry_run": True},
        {"definition": "v", "owner": "v"},
        "cases.field_definitions",
    ),
    (
        "get_field_definition",
        "GET",
        "/api/cases/field_definitions/field_definition_id%201%2Fx",
        {"field_definition_id": "field_definition_id 1/x"},
        None,
        None,
        {"field_definition_id": "field_definition_id 1/x"},
        "cases.field_definitions",
    ),
    (
        "update_field_definition",
        "PUT",
        "/api/cases/field_definitions/field_definition_id%201%2Fx",
        {
            "field_definition_id": "field_definition_id 1/x",
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "is_global": True,
            "dry_run": True,
        },
        {
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "isGlobal": True,
        },
        {"dry_run": True},
        {
            "field_definition_id": "field_definition_id 1/x",
            "definition": "v",
            "owner": "v",
        },
        "cases.field_definitions",
    ),
    (
        "delete_field_definition",
        "DELETE",
        "/api/cases/field_definitions/field_definition_id%201%2Fx",
        {"field_definition_id": "field_definition_id 1/x"},
        None,
        None,
        {"field_definition_id": "field_definition_id 1/x"},
        "cases.field_definitions",
    ),
    (
        "get_fields",
        "GET",
        "/api/cases/fields",
        {"owner": "v", "template_id": "v"},
        None,
        {"owner": "v", "templateId": "v"},
        {"owner": "v"},
        None,
    ),
    (
        "get_case_fields",
        "GET",
        "/api/cases/case_id%201%2Fx/fields",
        {"case_id": "case_id 1/x"},
        None,
        None,
        {"case_id": "case_id 1/x"},
        None,
    ),
    (
        "find_templates",
        "GET",
        "/api/cases/templates",
        {
            "page": 2,
            "per_page": 2,
            "sort_field": "v",
            "sort_order": "v",
            "search": "v",
            "owner": "u_1",
            "tags": "u_1",
            "author": "u_1",
            "is_enabled": True,
        },
        None,
        {
            "page": 2,
            "perPage": 2,
            "sortField": "v",
            "sortOrder": "v",
            "search": "v",
            "owner": "u_1",
            "tags": "u_1",
            "author": "u_1",
            "isEnabled": True,
        },
        {},
        None,
    ),
    (
        "create_template",
        "POST",
        "/api/cases/templates",
        {
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "is_enabled": True,
            "tags": ["a", "b"],
            "dry_run": True,
        },
        {
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "isEnabled": True,
            "tags": ["a", "b"],
        },
        {"dry_run": True},
        {"definition": "v", "owner": "v"},
        None,
    ),
    (
        "get_template",
        "GET",
        "/api/cases/templates/template_id%201%2Fx",
        {"template_id": "template_id 1/x", "version": 2},
        None,
        {"version": 2},
        {"template_id": "template_id 1/x"},
        None,
    ),
    (
        "update_template",
        "PUT",
        "/api/cases/templates/template_id%201%2Fx",
        {
            "template_id": "template_id 1/x",
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "is_enabled": True,
            "tags": ["a", "b"],
            "dry_run": True,
        },
        {
            "definition": "v",
            "owner": "v",
            "name": "v",
            "description": "v",
            "isEnabled": True,
            "tags": ["a", "b"],
        },
        {"dry_run": True},
        {"template_id": "template_id 1/x", "definition": "v", "owner": "v"},
        None,
    ),
    (
        "delete_template",
        "DELETE",
        "/api/cases/templates/template_id%201%2Fx",
        {"template_id": "template_id 1/x"},
        None,
        None,
        {"template_id": "template_id 1/x"},
        None,
    ),
]

ID_METHODS = [
    ("find_attachments", "case_id"),
    ("create_attachment", "case_id"),
    ("get_attachment", "case_id"),
    ("get_attachment", "attachment_id"),
    ("replace_attachment", "case_id"),
    ("replace_attachment", "attachment_id"),
    ("delete_attachment", "case_id"),
    ("delete_attachment", "attachment_id"),
    ("delete_all_attachments", "case_id"),
    ("get_field_definition", "field_definition_id"),
    ("update_field_definition", "field_definition_id"),
    ("delete_field_definition", "field_definition_id"),
    ("get_case_fields", "case_id"),
    ("get_template", "template_id"),
    ("update_template", "template_id"),
    ("delete_template", "template_id"),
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
    assert isinstance(client.cases, AsyncCasesClient)


def test_every_case_names_a_method():
    # The namespace predates these cases; its older methods are tested elsewhere,
    # so this checks only that no case names a method that does not exist.
    public = {
        name
        for name in dir(AsyncCasesClient)
        if not name.startswith("_")
        and callable(getattr(AsyncCasesClient, name))
        and name in vars(AsyncCasesClient)
    }
    assert public >= {case[0] for case in CASES}


@pytest.mark.parametrize(
    "name,verb,path,kwargs,body,params,_minimal,_cap", CASES, ids=[c[0] for c in CASES]
)
async def test_sends_the_documented_request(
    client, mock_async_transport, name, verb, path, kwargs, body, params, _minimal, _cap
):
    await getattr(client.cases, name)(**kwargs)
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
    await getattr(client.cases, name)(**minimal)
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
    await getattr(client.cases, name)(**kwargs, space_id="ops", validate_spaces=False)
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


@pytest.mark.parametrize("name,arg", ID_METHODS)
async def test_an_empty_id_is_refused_before_sending(
    client, mock_async_transport, name, arg
):
    kwargs = dict(next(case[6] for case in CASES if case[0] == name))
    kwargs[arg] = ""
    with pytest.raises(ValueError, match=f"'{arg}' is required"):
        await getattr(client.cases, name)(**kwargs)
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
        await getattr(client.cases, name)(**minimal)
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
    await getattr(client.cases, name)(**minimal)
    sent = _api_calls(mock_async_transport)
    assert [call[1]["target"].split("?")[0] for call in sent] == [path]
