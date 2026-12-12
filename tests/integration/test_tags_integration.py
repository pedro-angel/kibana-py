"""Integration tests for TagsClient against a live Kibana instance."""

import uuid

import pytest

from kibana.exceptions import NotFoundError

from .utils import (
    create_test_async_kibana_client,
    create_test_kibana_client,
    is_kibana_available,
)

pytestmark = pytest.mark.skipif(
    not is_kibana_available(),
    reason="Kibana not available. Set KIBANA_URL or start elastic-start-local stack.",
)

PREFIX = "kbnpy-tags"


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


@pytest.fixture
def api(kibana_client):
    return kibana_client.tags


def _create_kwargs(name: str) -> dict:
    return {"name": name, "color": "#772299"}


def _update_kwargs(name: str) -> dict:
    return {"name": f"{name} renamed", "color": "#F04E98", "description": "changed"}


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
            assert fetched["data"]["name"] == f"{name} renamed"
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
        api = async_kibana_client.tags
        item_id = (await api.create(**_create_kwargs(name))).body["id"]
        try:
            assert (await api.get(id=item_id)).body["id"] == item_id
        finally:
            await api.delete(id=item_id)
