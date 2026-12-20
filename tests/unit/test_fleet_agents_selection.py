"""Fleet bulk actions refuse an empty agent selection before sending.

Each bulk action takes agent ids or a KQL query, and Kibana's API spec says an
empty query selects every agent. An unset variable must not act on the whole
fleet, so an empty list and an empty or blank string raise ValueError, and no
request leaves the client. A query that matches every agent on purpose still
goes through.
"""

from __future__ import annotations

import inspect
from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.fleet_agents import AsyncFleetAgentsClient
from kibana._sync.client import Kibana
from kibana._sync.client.fleet_agents import FleetAgentsClient

BULK = [
    "bulk_change_privilege_level",
    "bulk_migrate",
    "bulk_reassign",
    "bulk_remove_collectors",
    "bulk_request_diagnostics",
    "bulk_restart",
    "bulk_rollback",
    "bulk_unenroll",
    "bulk_update_tags",
    "bulk_upgrade",
]
EMPTY = ["", "   ", []]
STATUS = {"version": {"number": "9.6.0"}}


def _response(body):
    return ObjectApiResponse(body=body, meta=Mock(status=200, headers={}))


def _respond(*_args, **kwargs):
    if kwargs.get("target", "").startswith("/api/status"):
        return _response(STATUS)
    return _response({})


def _required(cls, name):
    """Placeholder values for every required keyword except ``agents``."""
    sig = inspect.signature(getattr(cls, name))
    return {
        p.name: "x"
        for p in sig.parameters.values()
        if p.kind is p.KEYWORD_ONLY and p.default is p.empty and p.name != "agents"
    }


def _api_calls(transport):
    return [
        c
        for c in transport.perform_request.call_args_list
        if not c[1]["target"].startswith("/api/status")
    ]


def test_every_method_with_an_agents_selection_is_covered():
    for cls in (FleetAgentsClient, AsyncFleetAgentsClient):
        with_agents = {
            name
            for name, fn in vars(cls).items()
            if callable(fn)
            and not name.startswith("_")
            and "agents" in inspect.signature(fn).parameters
        }
        assert with_agents == set(BULK)


@pytest.mark.parametrize("empty", EMPTY, ids=["empty", "blank", "empty-list"])
@pytest.mark.parametrize("name", BULK)
def test_sync_refuses_an_empty_selection(mock_transport, name, empty):
    mock_transport.perform_request.side_effect = _respond
    client = Kibana(_transport=mock_transport)
    with pytest.raises(ValueError, match="'agents'"):
        getattr(client.fleet_agents, name)(
            agents=empty, **_required(FleetAgentsClient, name)
        )
    assert _api_calls(mock_transport) == []


@pytest.mark.parametrize("empty", EMPTY, ids=["empty", "blank", "empty-list"])
@pytest.mark.parametrize("name", BULK)
async def test_async_refuses_an_empty_selection(mock_async_transport, name, empty):
    mock_async_transport.perform_request.side_effect = _respond
    client = AsyncKibana(_transport=mock_async_transport)
    with pytest.raises(ValueError, match="'agents'"):
        await getattr(client.fleet_agents, name)(
            agents=empty, **_required(AsyncFleetAgentsClient, name)
        )
    assert _api_calls(mock_async_transport) == []


@pytest.mark.parametrize("name", BULK)
def test_sync_sends_a_match_all_query(mock_transport, name):
    mock_transport.perform_request.side_effect = _respond
    client = Kibana(_transport=mock_transport)
    getattr(client.fleet_agents, name)(
        agents="agent.id:*", **_required(FleetAgentsClient, name)
    )
    (call,) = _api_calls(mock_transport)
    assert call[1]["body"]["agents"] == "agent.id:*"


@pytest.mark.parametrize("name", BULK)
async def test_async_sends_a_match_all_query(mock_async_transport, name):
    mock_async_transport.perform_request.side_effect = _respond
    client = AsyncKibana(_transport=mock_async_transport)
    await getattr(client.fleet_agents, name)(
        agents="agent.id:*", **_required(AsyncFleetAgentsClient, name)
    )
    (call,) = _api_calls(mock_async_transport)
    assert call[1]["body"]["agents"] == "agent.id:*"
