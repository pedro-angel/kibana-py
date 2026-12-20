#!/usr/bin/env python3
"""
Streams Management Example

This example shows the minimal code needed to:
1. Enable streams (idempotent) and list the wired root streams
2. Fork a child stream off the ``logs.ecs`` root with a routing condition
3. Add a significant-events query and read the significant events (Kibana 9.5,
   when the advanced setting ``observability:streamsEnableSignificantEvents`` is
   on; skipped otherwise, and on 9.6, which has no public route for them)
4. Export the stream's content pack (ZIP), when content packs are enabled
5. Clean up (delete the child stream, restore the enabled state)

The Streams APIs are experimental in Kibana 9.5 and 9.6. Content packs are off by
default; turn on the advanced setting ``observability:streamsEnableContentPacks``
(Stack Management > Advanced Settings) for step 4 to export one.

Run this example:
    python examples/streams_management.py
"""

from datetime import UTC, datetime, timedelta

from utils import get_kibana_config

from kibana import Kibana
from kibana.exceptions import (
    AuthorizationException,
    BadRequestError,
    KibanaVersionError,
    NotFoundError,
)

ROOT = "logs.ecs"
CHILD = f"{ROOT}.kbnpyexample"


def main():
    # Automatic configuration (env vars or elastic-start-local stack)
    kibana_url, basic_auth, api_key = get_kibana_config()
    if api_key:
        client = Kibana(kibana_url, api_key=api_key)
    else:
        client = Kibana(kibana_url, basic_auth=basic_auth)

    # Remember the prior state so we can restore it at the end
    try:
        client.streams.get(name=ROOT)
        was_enabled = True
    except NotFoundError:
        was_enabled = False

    try:
        # 1. Enable streams and list the wired roots
        client.streams.enable()
        streams = client.streams.get_all()
        print(f"Streams: {[s['name'] for s in streams.body['streams']]}")

        # 2. Fork a child stream: documents with service.name == "kbnpy-example"
        #    get routed from logs.ecs into the child
        client.streams.fork(
            name=ROOT,
            stream_name=CHILD,
            where={"field": "service.name", "eq": "kbnpy-example"},
        )
        print(f"Forked child stream {CHILD}")

        # 3. Add a significant-events query and read significant events.
        #    Kibana 9.6 took these routes off the public API; there the client
        #    raises KibanaVersionError before sending anything, instead of the
        #    bare 404 the server would answer.
        esql = f'FROM {CHILD}, {CHILD}.* METADATA _id, _source | WHERE message LIKE "*error*"'
        try:
            client.streams.upsert_query(
                name=CHILD,
                query_id="kbnpy-example-errors",
                title="Error messages",
                esql=esql,
                description="Log lines mentioning errors",
            )
            # The time range must be ISO 8601 timestamps (relative "now-24h"
            # syntax is not accepted by this API)
            now = datetime.now(UTC)
            events = client.streams.get_significant_events(
                name=CHILD,
                from_=(now - timedelta(hours=24)).isoformat(),
                to=now.isoformat(),
                bucket_size="1h",
            )
            print(
                f"Significant-events queries: {len(events.body['significant_events'])}"
            )
        except KibanaVersionError as exc:
            print(
                f"Skipping significant-events queries: Kibana {exc.server_version} "
                f"has no public route for them (last on {', '.join(exc.available_on)})"
            )
        except AuthorizationException as exc:
            # Kibana 9.5 answers 403 while the advanced setting
            # observability:streamsEnableSignificantEvents is off (the default),
            # and on a license below Enterprise. Any other 403 is a real failure.
            if "streamsEnableSignificantEvents" not in str(exc) and (
                "Enterprise license" not in str(exc)
            ):
                raise
            print(f"Skipping significant-events queries: {exc.message}")

        # 4. Export the stream's content pack (a ZIP archive). Kibana refuses with
        # 400 "Content packs are not enabled" unless the advanced setting
        # observability:streamsEnableContentPacks is on; it is off by default.
        try:
            exported = client.streams.export_content(
                name=CHILD,
                content_name="kbnpy-example-pack",
                description="Example content pack",
                version="1.0.0",
            )
            print(f"Exported content pack: {len(bytes(exported.body))} bytes (ZIP)")
        except BadRequestError as exc:
            if "Content packs are not enabled" not in str(exc):
                raise
            print(
                "Skipping the content pack export: content packs are off. Turn on "
                "observability:streamsEnableContentPacks in Advanced Settings."
            )
    finally:
        # 5. Clean up: remove the child stream, restore the prior state
        try:
            client.streams.delete(name=CHILD)
            print(f"Deleted child stream {CHILD}")
        except NotFoundError:
            pass
        if not was_enabled:
            client.streams.disable()
            print("Disabled streams (restored prior state)")
        client.close()


if __name__ == "__main__":
    main()
