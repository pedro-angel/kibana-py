"""The namespaces added for Kibana 9.6 are wired into the space-scoped clients.

Each one must be an attribute of ``SpaceScopedKibana`` and ``AsyncSpaceScopedKibana``
of the right class, and its calls must carry the ``/s/<space>`` prefix. A namespace
missing from the scoped client's wiring would otherwise go unnoticed: the plain
client's tests do not touch it.
"""

from __future__ import annotations

from unittest.mock import Mock

import pytest
from elastic_transport import ObjectApiResponse

from kibana._async.client import AsyncKibana
from kibana._async.client.alerting_v2 import AsyncAlertingV2Client
from kibana._async.client.data_views_v2 import AsyncDataViewsV2Client
from kibana._async.client.discover_sessions import AsyncDiscoverSessionsClient
from kibana._async.client.links import AsyncLinksClient
from kibana._async.client.markdowns import AsyncMarkdownsClient
from kibana._async.client.tags import AsyncTagsClient
from kibana._sync.client import Kibana
from kibana._sync.client.alerting_v2 import AlertingV2Client
from kibana._sync.client.data_views_v2 import DataViewsV2Client
from kibana._sync.client.discover_sessions import DiscoverSessionsClient
from kibana._sync.client.links import LinksClient
from kibana._sync.client.markdowns import MarkdownsClient
from kibana._sync.client.tags import TagsClient

# (attribute, sync class, async class, a method with no required argument, its path)
NAMESPACES = [
    (
        "alerting_v2",
        AlertingV2Client,
        AsyncAlertingV2Client,
        "list_rules",
        "/api/alerting/v2/rules",
    ),
    (
        "data_views_v2",
        DataViewsV2Client,
        AsyncDataViewsV2Client,
        "get_all",
        "/api/data_views/v2",
    ),
    (
        "discover_sessions",
        DiscoverSessionsClient,
        AsyncDiscoverSessionsClient,
        "get_all",
        "/api/discover_sessions",
    ),
    ("links", LinksClient, AsyncLinksClient, "get_all", "/api/links"),
    ("markdowns", MarkdownsClient, AsyncMarkdownsClient, "get_all", "/api/markdowns"),
    ("tags", TagsClient, AsyncTagsClient, "get_all", "/api/tags"),
]
IDS = [n[0] for n in NAMESPACES]


def _response(body):
    return ObjectApiResponse(body=body, meta=Mock(status=200, headers={}))


@pytest.mark.parametrize("attr,sync_cls,_async_cls,method,path", NAMESPACES, ids=IDS)
def test_sync_space_scoped_namespace(
    mock_transport, attr, sync_cls, _async_cls, method, path
):
    mock_transport.perform_request.return_value = _response({})
    scoped = Kibana(_transport=mock_transport).space("ops", validate=False)
    namespace = getattr(scoped, attr)
    assert isinstance(namespace, sync_cls)
    getattr(namespace, method)()
    target = mock_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path


@pytest.mark.parametrize("attr,_sync_cls,async_cls,method,path", NAMESPACES, ids=IDS)
async def test_async_space_scoped_namespace(
    mock_async_transport, attr, _sync_cls, async_cls, method, path
):
    mock_async_transport.perform_request.return_value = _response({})
    client = AsyncKibana(_transport=mock_async_transport)
    scoped = await client.space("ops", validate=False)
    namespace = getattr(scoped, attr)
    assert isinstance(namespace, async_cls)
    await getattr(namespace, method)()
    target = mock_async_transport.perform_request.call_args[1]["target"]
    assert target.split("?")[0] == "/s/ops" + path
