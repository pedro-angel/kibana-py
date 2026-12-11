"""Unit tests for serializer classes."""

import dataclasses
import enum
import json
import signal
import uuid
from collections import OrderedDict
from datetime import UTC, datetime

import pytest

from kibana.exceptions import SerializationError
from kibana.serializer import DEFAULT_SERIALIZERS, JSONSerializer, Serializer


class TestBaseSerializer:
    """Tests for base Serializer class."""

    def test_dumps_not_implemented(self):
        """Test that base Serializer.dumps raises NotImplementedError."""
        serializer = Serializer()

        with pytest.raises(NotImplementedError):
            serializer.dumps({"test": "data"})

    def test_loads_not_implemented(self):
        """Test that base Serializer.loads raises NotImplementedError."""
        serializer = Serializer()

        with pytest.raises(NotImplementedError):
            serializer.loads(b'{"test": "data"}')

    def test_mimetype_default(self):
        """Test that base Serializer has empty mimetype."""
        serializer = Serializer()
        assert serializer.mimetype == ""


class TestJSONSerializer:
    """Tests for JSONSerializer class."""

    def test_dumps_simple_dict(self):
        """Test serializing a simple dictionary."""
        serializer = JSONSerializer()
        data = {"key": "value", "number": 42}
        result = serializer.dumps(data)

        assert isinstance(result, bytes)
        assert json.loads(result) == data

    def test_dumps_nested_structure(self):
        """Test serializing nested data structures."""
        serializer = JSONSerializer()
        data = {"nested": {"list": [1, 2, 3], "dict": {"inner": "value"}}}
        result = serializer.dumps(data)

        assert isinstance(result, bytes)
        assert json.loads(result) == data

    def test_dumps_datetime_iso8601(self):
        """Test datetime serialization to ISO 8601 format."""
        serializer = JSONSerializer()
        dt = datetime(2024, 1, 15, 10, 30, 45, 123456, tzinfo=UTC)
        data = {"timestamp": dt}
        result = serializer.dumps(data)

        assert isinstance(result, bytes)
        parsed = json.loads(result)
        assert parsed["timestamp"] == "2024-01-15T10:30:45.123456+00:00"

    def test_dumps_datetime_naive(self):
        """Test naive datetime serialization."""
        serializer = JSONSerializer()
        dt = datetime(2024, 1, 15, 10, 30, 45)
        data = {"timestamp": dt}
        result = serializer.dumps(data)

        assert isinstance(result, bytes)
        parsed = json.loads(result)
        # Naive datetime should still be serialized
        assert "2024-01-15T10:30:45" in parsed["timestamp"]

    def test_dumps_list_with_datetimes(self):
        """Test serializing list containing datetime objects."""
        serializer = JSONSerializer()
        dt1 = datetime(2024, 1, 15, tzinfo=UTC)
        dt2 = datetime(2024, 2, 20, tzinfo=UTC)
        data = {"dates": [dt1, dt2]}
        result = serializer.dumps(data)

        assert isinstance(result, bytes)
        parsed = json.loads(result)
        assert len(parsed["dates"]) == 2
        assert "2024-01-15" in parsed["dates"][0]
        assert "2024-02-20" in parsed["dates"][1]

    def test_loads_simple_dict(self):
        """Test deserializing a simple dictionary."""
        serializer = JSONSerializer()
        data = b'{"key": "value", "number": 42}'
        result = serializer.loads(data)

        assert result == {"key": "value", "number": 42}

    def test_loads_nested_structure(self):
        """Test deserializing nested data structures."""
        serializer = JSONSerializer()
        data = b'{"nested": {"list": [1, 2, 3], "dict": {"inner": "value"}}}'
        result = serializer.loads(data)

        assert result["nested"]["list"] == [1, 2, 3]
        assert result["nested"]["dict"]["inner"] == "value"

    def test_loads_list(self):
        """Test deserializing a list."""
        serializer = JSONSerializer()
        data = b'[1, 2, 3, "four"]'
        result = serializer.loads(data)

        assert result == [1, 2, 3, "four"]

    def test_loads_invalid_json(self):
        """Test error handling with invalid JSON."""
        serializer = JSONSerializer()
        invalid_data = b"{invalid json}"

        with pytest.raises(json.JSONDecodeError):
            serializer.loads(invalid_data)

    def test_dumps_loads_roundtrip(self):
        """Test roundtrip serialization and deserialization."""
        serializer = JSONSerializer()
        original = {
            "string": "value",
            "number": 42,
            "float": 3.14,
            "bool": True,
            "null": None,
            "list": [1, 2, 3],
            "nested": {"key": "value"},
        }

        serialized = serializer.dumps(original)
        deserialized = serializer.loads(serialized)

        assert deserialized == original

    def test_mimetype(self):
        """Test that mimetype is set correctly."""
        serializer = JSONSerializer()
        assert serializer.mimetype == "application/json"

    def test_dumps_non_serializable_object_raises_type_error(self):
        """Test that non-serializable objects raise TypeError."""
        serializer = JSONSerializer()

        # Create a non-serializable object (e.g., a custom class instance)
        class CustomObject:
            pass

        data = {"obj": CustomObject()}

        with pytest.raises(TypeError) as exc_info:
            serializer.dumps(data)

        assert "is not JSON serializable" in str(exc_info.value)

    def test_dumps_set_raises_type_error(self):
        """Test that sets raise TypeError since they're not JSON serializable."""
        serializer = JSONSerializer()
        data = {"items": {1, 2, 3}}  # set is not JSON serializable

        with pytest.raises(TypeError) as exc_info:
            serializer.dumps(data)

        assert "is not JSON serializable" in str(exc_info.value)

    def test_dumps_complex_number_raises_type_error(self):
        """Test that complex numbers raise TypeError."""
        serializer = JSONSerializer()
        data = {"complex": complex(1, 2)}

        with pytest.raises(TypeError) as exc_info:
            serializer.dumps(data)

        assert "is not JSON serializable" in str(exc_info.value)


class TestDefaultSerializers:
    """Tests for DEFAULT_SERIALIZERS mapping."""

    def test_default_serializers_exists(self):
        """Test that DEFAULT_SERIALIZERS mapping exists."""
        assert DEFAULT_SERIALIZERS is not None
        assert isinstance(DEFAULT_SERIALIZERS, dict)

    def test_application_json_mapped(self):
        """Test that application/json mimetype is mapped."""
        assert "application/json" in DEFAULT_SERIALIZERS
        serializer = DEFAULT_SERIALIZERS["application/json"]
        assert serializer.mimetype == "application/json"

    def test_default_serializer_type(self):
        """The default ``application/json`` serializer is the stdlib one."""
        assert type(DEFAULT_SERIALIZERS["application/json"]) is JSONSerializer

    def test_default_serializer_works(self):
        """Test that default serializer can serialize and deserialize."""
        serializer = DEFAULT_SERIALIZERS["application/json"]
        data = {"test": "value"}

        serialized = serializer.dumps(data)
        deserialized = serializer.loads(serialized)

        assert deserialized == data


# --- #79: request-body JSON semantics -------------------------------------
#
# The bug: NaN/Infinity/-Infinity were emitted as the invalid-JSON tokens
# ``NaN``/``Infinity``/``-Infinity`` (Kibana 400s on those), and UUIDs raised
# a bare ``TypeError``. The orjson backend these tests also covered was
# removed (orjson advisories PYSEC-2026-4403 to 4406); these tests now pin
# the stdlib serializer only.


class TestNonFiniteFloatParity:
    """#79 requirement 1: NaN/Infinity/-Infinity anywhere in a body raises a
    clear, catchable ``SerializationError`` -- not a silent ``null``
    (orjson, pre-fix) or an invalid-JSON token Kibana 400s on (stdlib,
    pre-fix).
    """

    @pytest.mark.parametrize(
        "value",
        [
            pytest.param(float("nan"), id="nan"),
            pytest.param(float("inf"), id="inf"),
            pytest.param(float("-inf"), id="neg-inf"),
        ],
    )
    def test_top_level_non_finite_float_raises_serialization_error(self, value):
        serializer = JSONSerializer()
        with pytest.raises(SerializationError):
            serializer.dumps({"v": value})

    def test_nested_non_finite_float_raises_serialization_error(self):
        """NaN two levels deep, inside a list -- not just a top-level value."""
        serializer = JSONSerializer()
        with pytest.raises(SerializationError):
            serializer.dumps({"outer": {"inner": [1, 2, float("nan")]}})

    def test_non_finite_float_in_list_raises_serialization_error(self):
        serializer = JSONSerializer()
        with pytest.raises(SerializationError):
            serializer.dumps({"values": [1.0, 2.0, float("-inf")]})

    def test_non_finite_float_inside_dict_subclass_still_raises(self):
        """Regression pin: a non-finite float inside a dict *subclass* is
        rejected too, not only inside a plain ``dict``."""
        serializer = JSONSerializer()
        with pytest.raises(SerializationError):
            serializer.dumps(OrderedDict({"a": 1, "b": float("nan")}))

    def test_error_message_shape(self):
        """Pin the exact message so a refactor can't silently change the
        wording without a test catching it."""
        serializer = JSONSerializer()
        with pytest.raises(SerializationError) as exc_info:
            serializer.dumps({"v": float("nan")})
        assert str(exc_info.value) == "Out of range float values are not JSON compliant"

    def test_normal_floats_still_serialize(self):
        """Guard against a too-broad fix rejecting ordinary finite floats."""
        serializer = JSONSerializer()
        result = serializer.dumps({"v": 3.14, "neg": -2.5, "zero": 0.0})
        assert json.loads(result) == {"v": 3.14, "neg": -2.5, "zero": 0.0}


class TestUUIDSerializationParity:
    """#79 requirement 2: UUID values serialize identically (to their string
    form)."""

    def test_uuid_serializes_to_canonical_string(self):
        serializer = JSONSerializer()
        u = uuid.UUID("5284d425-7649-4ae6-baec-dfeaf0419cf7")
        result = serializer.dumps({"id": u})
        assert json.loads(result) == {"id": "5284d425-7649-4ae6-baec-dfeaf0419cf7"}

    def test_uuid_in_list_serializes_to_canonical_strings(self):
        serializer = JSONSerializer()
        ids = [uuid.UUID(int=1), uuid.UUID(int=2)]
        result = serializer.dumps({"ids": ids})
        assert json.loads(result) == {"ids": [str(ids[0]), str(ids[1])]}

    def test_nested_uuid_serializes_to_canonical_string(self):
        serializer = JSONSerializer()
        u = uuid.UUID(int=42)
        result = serializer.dumps({"outer": {"inner": {"id": u}}})
        assert json.loads(result) == {"outer": {"inner": {"id": str(u)}}}


# --- #79: dataclasses and Enum members -------------------------------------
#
# The removed orjson serializer accepted these natively; ``JSONSerializer._default``
# now converts them the same way, so such bodies keep working.


@dataclasses.dataclass
class _PointForTests:
    x: float
    y: float


@dataclasses.dataclass
class _OuterForTests:
    inner: _PointForTests
    tag: str


class _ColorForTests(enum.Enum):
    OK = 1.0
    BAD = float("nan")


class TestDataclassEnumAndDateBodies:
    """Values the removed orjson serializer accepted still serialize the same."""

    def test_dataclass_serializes_its_fields(self):
        out = JSONSerializer().dumps({"p": _PointForTests(x=1.0, y=2.0)})
        assert json.loads(out) == {"p": {"x": 1.0, "y": 2.0}}

    def test_nested_dataclass_serializes(self):
        outer = _OuterForTests(inner=_PointForTests(x=1.0, y=2.0), tag="t")
        out = JSONSerializer().dumps(outer)
        assert json.loads(out) == {"inner": {"x": 1.0, "y": 2.0}, "tag": "t"}

    def test_nan_inside_dataclass_field_raises_serialization_error(self):
        with pytest.raises(SerializationError):
            JSONSerializer().dumps({"p": _PointForTests(x=1.0, y=float("nan"))})

    def test_dataclass_leaves_out_private_and_non_init_fields_like_orjson(self):
        @dataclasses.dataclass
        class _WithHidden:
            x: int = 1
            _p: int = 5
            y: int = dataclasses.field(default=2, init=False)
            z: int = dataclasses.field(default=3, repr=False)

        assert json.loads(JSONSerializer().dumps(_WithHidden())) == {"x": 1, "z": 3}

    def test_dataclass_class_object_is_not_serialized(self):
        with pytest.raises(TypeError):
            JSONSerializer().dumps({"cls": _PointForTests})

    def test_enum_serializes_its_value(self):
        out = JSONSerializer().dumps({"c": _ColorForTests.OK})
        assert json.loads(out) == {"c": _ColorForTests.OK.value}

    def test_nan_enum_value_raises_serialization_error(self):
        with pytest.raises(SerializationError):
            JSONSerializer().dumps({"c": _ColorForTests.BAD})

    def test_date_and_time_serialize_to_iso_8601(self):
        from datetime import date, time

        out = JSONSerializer().dumps({"d": date(2026, 1, 2), "t": time(3, 4, 5)})
        assert json.loads(out) == {"d": "2026-01-02", "t": "03:04:05"}

    def test_still_rejects_unknown_types(self):
        with pytest.raises(TypeError):
            JSONSerializer().dumps({"s": {1, 2}})


# --- #79 round 3: cycles and error honesty ----------------------------------
#
# stdlib's ``except ValueError`` used to mislabel any ``ValueError`` as the
# non-finite-float message, including ``Circular reference detected`` and a
# ``UnicodeEncodeError`` from a lone surrogate. Only a real out-of-range-float
# error gets that message now; anything else keeps its own, chained via
# ``from e``.


def _run_with_alarm_timeout(seconds: int, fn, *args, **kwargs):
    """Run ``fn(*args, **kwargs)``, but fail fast instead of hanging if it
    doesn't return within *seconds*.

    Used to prove a cycle guard actually terminates rather than looping
    forever -- per the code-quality review's own instruction ("use a
    timeout guard in the test"), not an actual multi-minute hang in the
    suite. POSIX-only (``SIGALRM``); skips on a platform without it (this
    project's CI matrix doesn't include Windows -- see .github/workflows).
    """
    if not hasattr(signal, "alarm"):
        pytest.skip(
            "capability:signal-alarm -- signal.alarm not available on this platform"
        )

    class _HangTimeout(Exception):
        pass

    def _handler(signum, frame):
        raise _HangTimeout(f"did not return within {seconds}s -- suspected hang")

    old_handler = signal.signal(signal.SIGALRM, _handler)
    signal.alarm(seconds)
    try:
        return fn(*args, **kwargs)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old_handler)


class TestCycleSafety:
    """[BLOCKER 1] A self-referential dict/list must not hang the guard."""

    def test_self_referential_dict_does_not_hang_stdlib(self):
        """stdlib's own ``json.dumps`` already detects cycles
        (``check_circular``, on by default) -- this was never actually
        broken on the stdlib side, but pins it as a parity regression test
        alongside the orjson fix, and exercises the BLOCKER 2 error-honesty
        fix at the same time (see ``TestStdlibErrorHonesty`` below for the
        message-content assertion)."""
        d: dict = {}
        d["self"] = d

        with pytest.raises(Exception) as exc_info:
            _run_with_alarm_timeout(5, JSONSerializer().dumps, d)
        assert "suspected hang" not in str(exc_info.value)


class TestStdlibErrorHonesty:
    """[BLOCKER 2] stdlib's ``except ValueError`` must not mislabel an
    unrelated ``ValueError`` as the non-finite-float message.
    """

    def test_circular_dict_does_not_get_the_float_message(self):
        d: dict = {}
        d["self"] = d

        with pytest.raises(SerializationError) as exc_info:
            JSONSerializer().dumps(d)

        assert str(exc_info.value) != "Out of range float values are not JSON compliant"
        assert "circular" in str(exc_info.value).lower()

    def test_lone_surrogate_does_not_get_the_float_message(self):
        """A lone (unpaired) UTF-16 surrogate is a valid Python str code
        point but cannot be UTF-8 encoded -- ``json.dumps`` itself succeeds
        (the value passes straight through with ``ensure_ascii=False``);
        ``.encode("utf-8")`` on the result is what fails
        (``UnicodeEncodeError``, a ``ValueError`` subclass)."""
        with pytest.raises(Exception) as exc_info:
            JSONSerializer().dumps({"v": "\ud800"})

        # Whatever surfaces, it must not be mislabeled as the float message.
        assert str(exc_info.value) != "Out of range float values are not JSON compliant"
        if isinstance(exc_info.value, SerializationError):
            assert "Out of range float" not in str(exc_info.value)

    def test_normal_finite_nan_message_is_unaffected(self):
        """Regression pin: the real non-finite-float case must still get
        its own message, unchanged, after narrowing the except-ValueError
        branch to match on it specifically."""
        with pytest.raises(SerializationError) as exc_info:
            JSONSerializer().dumps({"v": float("nan")})
        assert str(exc_info.value) == "Out of range float values are not JSON compliant"
