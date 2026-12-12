"""Integration tests for DiscoverSessionsClient against a live Kibana instance.

The Discover sessions API exists from Kibana 9.6. On a supported line without it (9.5) the
client refuses every method before sending; ``TestRefusedWithout`` asserts that
there instead of skipping, so each supported line drives a real path.
"""

import uuid

import pytest

from kibana._compat import capability_available
from kibana.exceptions import KibanaVersionError, NotFoundError

from .utils import (
    create_test_async_kibana_client,
    create_test_kibana_client,
    is_kibana_available,
)

pytestmark = pytest.mark.skipif(
    not is_kibana_available(),
    reason="Kibana not available. Set KIBANA_URL or start elastic-start-local stack.",
)

PREFIX = "kbnpy-discover-sessions"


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


def _routed(version) -> bool:
    return capability_available("discover_sessions", version)


@pytest.fixture
def api(kibana_client):
    if not _routed(kibana_client.server_version()):
        pytest.skip("This Kibana line does not route the Discover sessions API")
    return kibana_client.discover_sessions


def _create_kwargs(name: str) -> dict:
    return {
        "title": name,
        "tabs": [
            {
                "id": "t1",
                "label": "Logs",
                "data_source": {
                    "type": "data_view_spec",
                    "index_pattern": f"{name}-*",
                    "time_field": "@timestamp",
                },
                "query": {"language": "kql", "expression": "status: 200"},
            }
        ],
    }


def _update_kwargs(name: str) -> dict:
    return {
        "title": f"{name} renamed",
        "description": "changed",
        "tabs": [
            {
                "id": "t1",
                "label": "Logs",
                "data_source": {
                    "type": "data_view_spec",
                    "index_pattern": f"{name}-*",
                    "time_field": "@timestamp",
                },
            }
        ],
    }


def _delete(api, item_id: str, space_id: str | None = None) -> None:
    try:
        api.delete(id=item_id, space_id=space_id)
    except NotFoundError:
        pass


class TestLifecycle:
    def test_create_get_list_update_delete(self, api, name):
        created = api.create(**_create_kwargs(name))
        item_id = created.body["id"]
        try:
            assert api.get(id=item_id).body["id"] == item_id

            listed = api.get_all(query=name)
            assert item_id in [item["id"] for item in listed.body["data"]]
            assert listed.body["meta"]["total"] >= 1

            updated = api.update(id=item_id, **_update_kwargs(name))
            assert updated.body["id"] == item_id
            fetched = api.get(id=item_id).body
            assert fetched["data"]["title"] == f"{name} renamed"
        finally:
            _delete(api, item_id)

        with pytest.raises(NotFoundError):
            api.get(id=item_id)

    def test_update_creates_with_a_chosen_id(self, api, name):
        item_id = f"{name}-chosen"
        try:
            stored = api.update(id=item_id, **_create_kwargs(name))
            assert stored.body["id"] == item_id
            assert api.get(id=item_id).body["id"] == item_id
        finally:
            _delete(api, item_id)

    def test_items_are_space_scoped(self, api, kibana_client, name):
        space_id = f"{name}-space"
        kibana_client.spaces.create(id=space_id, name=space_id)
        item_id = None
        try:
            item_id = api.create(space_id=space_id, **_create_kwargs(name)).body["id"]
            assert api.get(id=item_id, space_id=space_id).body["id"] == item_id
            with pytest.raises(NotFoundError):
                api.get(id=item_id)
        finally:
            try:
                if item_id:
                    _delete(api, item_id, space_id=space_id)
            finally:
                kibana_client.spaces.delete(id=space_id)


class TestAsync:
    async def test_async_round_trip(self, async_kibana_client, name):
        if not _routed(await async_kibana_client.server_version()):
            pytest.skip("This Kibana line does not route the Discover sessions API")
        api = async_kibana_client.discover_sessions
        item_id = (await api.create(**_create_kwargs(name))).body["id"]
        try:
            assert (await api.get(id=item_id)).body["id"] == item_id
        finally:
            await api.delete(id=item_id)


class TestRefusedWithout:
    def test_every_method_is_refused(self, kibana_client, name):
        if _routed(kibana_client.server_version()):
            pytest.skip("This Kibana line routes the Discover sessions API")
        api = kibana_client.discover_sessions
        for call in (
            lambda: api.get_all(),
            lambda: api.create(**_create_kwargs(name)),
            lambda: api.get(id="x"),
            lambda: api.update(id="x", **_create_kwargs(name)),
            lambda: api.delete(id="x"),
        ):
            with pytest.raises(KibanaVersionError) as excinfo:
                call()
            assert excinfo.value.capability == "discover_sessions"


class TestTagFilters:
    def test_filter_by_tag_id_and_name(self, api, kibana_client, name):
        """A one-element list filter reaches Kibana as a valid array."""
        tag_id = kibana_client.tags.create(name=f"{name}-tag").body["id"]
        item_id = None
        try:
            item_id = api.create(tags=[tag_id], **_create_kwargs(name)).body["id"]
            by_id = api.get_all(tags=[tag_id]).body["data"]
            assert [item["id"] for item in by_id] == [item_id]
            by_name = api.get_all(tag_names=[f"{name}-tag"]).body["data"]
            assert [item["id"] for item in by_name] == [item_id]
            excluded = api.get_all(excluded_tags=[tag_id], query=name).body["data"]
            assert item_id not in [item["id"] for item in excluded]
        finally:
            try:
                if item_id:
                    _delete(api, item_id)
            finally:
                kibana_client.tags.delete(id=tag_id)
