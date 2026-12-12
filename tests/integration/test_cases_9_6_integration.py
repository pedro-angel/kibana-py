"""Integration tests for the Cases methods added in Kibana 9.6.

Attachments and field definitions exist from Kibana 9.6. On a supported line without
them (9.5) the client refuses those methods before sending; ``TestRefusedWithout``
asserts that there instead of skipping. Templates and the field lists are not gated.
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

PREFIX = "kbnpy-cases96"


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
def case_id(kibana_client, name):
    created = kibana_client.cases.create(
        title=name,
        description="kibana-py integration test",
        owner="cases",
        tags=[],
        connector={"id": "none", "name": "none", "type": ".none", "fields": None},
        settings={"syncAlerts": False},
        severity="low",
    )
    yield created.body["id"]
    try:
        kibana_client.cases.delete(ids=[created.body["id"]])
    except NotFoundError:
        pass


def _field_yaml(field_name: str, label: str = "Priority") -> str:
    return (
        f"name: {field_name}\n"
        f"label: {label}\n"
        "type: keyword\n"
        "control: SELECT_BASIC\n"
        "metadata:\n"
        "  options: [low, medium, high]\n"
    )


def _template_yaml(name: str, severity: str = "low") -> str:
    return f"name: {name}\nseverity: {severity}\ntags: [kbnpy]\nfields: []\n"


def _routed(capability: str, version) -> bool:
    return capability_available(capability, version)


class TestAttachments:
    def test_lifecycle(self, kibana_client, case_id):
        if not _routed("cases.attachments", kibana_client.server_version()):
            pytest.skip("This Kibana line does not route case attachments")
        cases = kibana_client.cases
        created = cases.create_attachment(
            case_id=case_id, type="comment", owner="cases", data={"content": "first"}
        ).body
        attachment_id = created["id"]
        assert created["data"] == {"content": "first"}

        listed = cases.find_attachments(case_id=case_id).body["data"]
        assert [a["id"] for a in listed] == [attachment_id]

        current = cases.get_attachment(case_id=case_id, attachment_id=attachment_id)
        replaced = cases.replace_attachment(
            case_id=case_id,
            attachment_id=attachment_id,
            type="comment",
            owner="cases",
            version=current.body["version"],
            data={"content": "second"},
        ).body
        assert replaced["data"] == {"content": "second"}

        cases.delete_attachment(case_id=case_id, attachment_id=attachment_id)
        with pytest.raises(NotFoundError):
            cases.get_attachment(case_id=case_id, attachment_id=attachment_id)

    def test_delete_all(self, kibana_client, case_id):
        if not _routed("cases.attachments", kibana_client.server_version()):
            pytest.skip("This Kibana line does not route case attachments")
        cases = kibana_client.cases
        for text in ("a", "b"):
            cases.create_attachment(
                case_id=case_id, type="comment", owner="cases", data={"content": text}
            )
        cases.delete_all_attachments(case_id=case_id)
        assert cases.find_attachments(case_id=case_id).body["data"] == []


class TestFieldDefinitions:
    def test_lifecycle(self, kibana_client, name):
        if not _routed("cases.field_definitions", kibana_client.server_version()):
            pytest.skip("This Kibana line does not route case field definitions")
        cases = kibana_client.cases
        field_name = name.replace("-", "_")
        created = cases.create_field_definition(
            owner="cases", definition=_field_yaml(field_name)
        ).body
        field_id = created["fieldDefinitionId"]
        try:
            listed = cases.find_field_definitions(owner="cases").body
            assert field_id in [
                f["fieldDefinitionId"] for f in listed["fieldDefinitions"]
            ]
            assert cases.get_field_definition(field_definition_id=field_id).body[
                "name"
            ] == (field_name)
            updated = cases.update_field_definition(
                field_definition_id=field_id,
                owner="cases",
                definition=_field_yaml(field_name, label="Urgency"),
            ).body
            assert "label: Urgency" in updated["definition"]
        finally:
            cases.delete_field_definition(field_definition_id=field_id)
        with pytest.raises(NotFoundError):
            cases.get_field_definition(field_definition_id=field_id)


class TestTemplatesAndFields:
    def test_template_lifecycle(self, kibana_client, name):
        cases = kibana_client.cases
        created = cases.create_template(
            owner="cases", definition=_template_yaml(name)
        ).body
        template_id = created["templateId"]
        try:
            assert created["definition"]["severity"] == "low"
            listed = cases.find_templates(owner="cases", search=name).body
            assert template_id in [t["templateId"] for t in listed["templates"]]
            assert cases.get_template(template_id=template_id).body["name"] == name
            assert cases.get_fields(owner="cases", template_id=template_id).body == {
                "fields": []
            }
            updated = cases.update_template(
                template_id=template_id,
                owner="cases",
                definition=_template_yaml(name, severity="high"),
            ).body
            assert updated["definition"]["severity"] == "high"
        finally:
            cases.delete_template(template_id=template_id)

    def test_fields_of_a_case(self, kibana_client, case_id):
        assert "fields" in kibana_client.cases.get_case_fields(case_id=case_id).body
        assert "fields" in kibana_client.cases.get_fields(owner="cases").body


class TestAsync:
    async def test_async_attachment_round_trip(
        self, async_kibana_client, kibana_client, case_id
    ):
        if not _routed("cases.attachments", await async_kibana_client.server_version()):
            pytest.skip("This Kibana line does not route case attachments")
        cases = async_kibana_client.cases
        created = (
            await cases.create_attachment(
                case_id=case_id,
                type="comment",
                owner="cases",
                data={"content": "async"},
            )
        ).body
        try:
            listed = (await cases.find_attachments(case_id=case_id)).body["data"]
            assert [a["id"] for a in listed] == [created["id"]]
        finally:
            await cases.delete_attachment(case_id=case_id, attachment_id=created["id"])


class TestRefusedWithout:
    def test_attachment_methods_are_refused(self, kibana_client):
        if _routed("cases.attachments", kibana_client.server_version()):
            pytest.skip("This Kibana line routes case attachments")
        cases = kibana_client.cases
        for call in (
            lambda: cases.find_attachments(case_id="x"),
            lambda: cases.create_attachment(
                case_id="x", type="comment", owner="cases", data={"content": "x"}
            ),
            lambda: cases.get_attachment(case_id="x", attachment_id="y"),
            lambda: cases.replace_attachment(
                case_id="x",
                attachment_id="y",
                type="comment",
                owner="cases",
                version="v",
                data={"content": "x"},
            ),
            lambda: cases.delete_attachment(case_id="x", attachment_id="y"),
            lambda: cases.delete_all_attachments(case_id="x"),
        ):
            with pytest.raises(KibanaVersionError) as excinfo:
                call()
            assert excinfo.value.capability == "cases.attachments"

    def test_field_definition_methods_are_refused(self, kibana_client):
        if _routed("cases.field_definitions", kibana_client.server_version()):
            pytest.skip("This Kibana line routes case field definitions")
        cases = kibana_client.cases
        yaml = _field_yaml("x")
        for call in (
            lambda: cases.find_field_definitions(owner="cases"),
            lambda: cases.create_field_definition(owner="cases", definition=yaml),
            lambda: cases.get_field_definition(field_definition_id="x"),
            lambda: cases.update_field_definition(
                field_definition_id="x", owner="cases", definition=yaml
            ),
            lambda: cases.delete_field_definition(field_definition_id="x"),
        ):
            with pytest.raises(KibanaVersionError) as excinfo:
                call()
            assert excinfo.value.capability == "cases.field_definitions"
