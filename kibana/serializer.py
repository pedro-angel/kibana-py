"""Serialization classes for Kibana client."""

from __future__ import annotations

import dataclasses
import enum
import json
import uuid
from datetime import date, datetime, time
from typing import Any

from elastic_transport import NdjsonSerializer, TextSerializer

from kibana.exceptions import SerializationError

# Message for a non-finite float in a request body (see #79). stdlib's
# C-accelerated encoder raises this exact wording itself when ``allow_nan=False``.
_NON_FINITE_FLOAT_MESSAGE = "Out of range float values are not JSON compliant"


class Serializer:
    """Base serializer class."""

    mimetype: str = ""

    def dumps(self, data: Any) -> bytes:
        """Serialize data to bytes."""
        raise NotImplementedError

    def loads(self, data: bytes) -> Any:
        """Deserialize bytes to data."""
        raise NotImplementedError


class JSONSerializer(Serializer):
    """JSON serializer using standard library json module."""

    mimetype = "application/json"

    def dumps(self, data: Any) -> bytes:
        """
        Serialize data to JSON bytes.

        Byte/string bodies are passed through untouched so pre-encoded
        payloads survive. ``datetime``/``date``/``time``, ``UUID``, ``Enum``
        and dataclass values are converted by :meth:`_default`.

        ``allow_nan=False`` makes NaN/Infinity/-Infinity raise
        :class:`~kibana.exceptions.SerializationError` instead of silently
        emitting the invalid-JSON tokens ``NaN``/``Infinity``/``-Infinity``
        (the stdlib default) -- Kibana would reject those with a 400 anyway,
        so raising client-side surfaces the problem immediately instead of
        as an opaque server error. See #79.

        Only a ``ValueError`` whose message is *actually* the out-of-range-float
        one gets ``_NON_FINITE_FLOAT_MESSAGE`` (round 3 fix): ``json.dumps``'s
        own cycle detection (``check_circular``, on by default) also raises a
        plain ``ValueError`` -- ``"Circular reference detected"`` -- for a
        self-referential body, which a blanket ``except ValueError`` used to
        mislabel as a bad float too (confirmed live). Any other ``ValueError``
        is wrapped honestly with its own message instead, matching this
        module's other error-wrapping call sites (``str(e)``, chained via
        ``from e``) rather than inventing a misleading one.

        Matched by **prefix**, not exact equality (round 4 fix): CPython
        3.11's C-accelerated encoder raises exactly
        ``"Out of range float values are not JSON compliant"``, but 3.12+
        appends the offending value's ``repr`` -- ``"...: nan"``/``"...:
        inf"``/``"...: -inf"`` (confirmed live across 3.11.15/3.12.13/
        3.13.12/3.14.3; see docs/evidence/serializer-parity-79.md's round-4
        section). An exact-equality check missed this suffix on 3.12+ and
        fell through to the "wrap honestly" branch instead, which still
        produced a *technically accurate but non-identical* message
        (`"...compliant: nan"` instead of the canonical
        ``_NON_FINITE_FLOAT_MESSAGE``) -- breaking the cross-version
        message-identity guarantee on every Python newer
        than 3.11. ``str(e).startswith(_NON_FINITE_FLOAT_MESSAGE)`` matches
        on every supported version, and the raised message is always the
        canonical constant regardless of which version's suffix (if any)
        triggered the match, so the identity guarantee holds across
        versions.

        ``.encode("utf-8")`` runs *after* the try, not inside it: a lone
        (unpaired) UTF-16 surrogate character is a valid Python ``str`` code
        point that ``json.dumps`` happily round-trips as-is with
        ``ensure_ascii=False``, but cannot be UTF-8 encoded --
        ``UnicodeEncodeError`` (itself a ``ValueError`` subclass) used to be
        caught by the same blanket handler and mislabeled as a bad float too
        (confirmed live). It now propagates as the encoding error it actually
        is, unrelated to this guard's job.
        """
        if isinstance(data, bytes):
            return data
        if isinstance(data, str):
            return data.encode("utf-8")
        try:
            encoded = json.dumps(
                data, default=self._default, ensure_ascii=False, allow_nan=False
            )
        except ValueError as e:
            if str(e).startswith(_NON_FINITE_FLOAT_MESSAGE):
                raise SerializationError(_NON_FINITE_FLOAT_MESSAGE) from e
            raise SerializationError(str(e)) from e
        return encoded.encode("utf-8")

    def loads(self, data: bytes) -> Any:
        """Deserialize JSON bytes to Python objects."""
        if not data:
            return {}
        return json.loads(data.decode("utf-8"))

    def _default(self, obj: Any) -> Any:
        """
        Default handler for objects that can't be serialized by json.

        - ``datetime``, ``date`` and ``time``: ISO 8601 strings (``isoformat()``).
        - ``uuid.UUID``: the canonical string form (see #79).
        - ``enum.Enum`` members: their ``.value``, itself serialized.
        - dataclass instances: an object of their fields, each serialized,
          leaving out fields whose name starts with ``_`` and ``init=False`` fields.

        These match what the removed orjson serializer produced, so a body that
        worked with orjson installed still works. A non-finite float
        inside an Enum value or a dataclass field still raises
        :class:`~kibana.exceptions.SerializationError`, because ``json.dumps``
        serializes the returned value with ``allow_nan=False``.
        """
        if isinstance(obj, (datetime, date, time)):
            return obj.isoformat()
        if isinstance(obj, uuid.UUID):
            return str(obj)
        if isinstance(obj, enum.Enum):
            return obj.value
        if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
            # orjson leaves out underscore-prefixed and ``init=False`` fields.
            return {
                f.name: getattr(obj, f.name)
                for f in dataclasses.fields(obj)
                if f.init and not f.name.startswith("_")
            }
        raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


class KibanaNdjsonSerializer(NdjsonSerializer):
    """NDJSON serializer registered under Kibana's ``application/ndjson``.

    Kibana's saved-objects export/import APIs use the ``application/ndjson``
    mimetype (without the ``x-`` prefix elastic-transport registers by
    default), so the same newline-delimited JSON codec is exposed under
    that name too.
    """

    mimetype = "application/ndjson"


class RawSerializer(Serializer):
    """Pass-through serializer for pre-encoded request bodies.

    Used for mimetypes where the caller builds the body bytes itself
    (multipart uploads, arbitrary binary payloads). ``loads`` returns the
    raw bytes untouched.
    """

    mimetype = "application/octet-stream"

    def dumps(self, data: Any) -> bytes:
        if isinstance(data, bytes):
            return data
        if isinstance(data, str):
            return data.encode("utf-8")
        raise TypeError(
            f"Body for mimetype {self.mimetype!r} must be bytes or str, "
            f"got {type(data).__name__}"
        )

    def loads(self, data: bytes) -> Any:
        return data


class MultipartSerializer(RawSerializer):
    """Pass-through serializer for ``multipart/form-data`` uploads.

    The caller is responsible for building the multipart body and setting a
    ``content-type`` header that includes the boundary; this serializer only
    forwards the already-encoded bytes to the transport.
    """

    mimetype = "multipart/form-data"


# Mapping of mimetypes to serializer instances
DEFAULT_SERIALIZERS = {
    "application/json": JSONSerializer(),
    "application/ndjson": KibanaNdjsonSerializer(),
    "application/x-ndjson": NdjsonSerializer(),
    "multipart/form-data": MultipartSerializer(),
    "application/octet-stream": RawSerializer(),
    "text/*": TextSerializer(),
}
