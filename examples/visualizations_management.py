#!/usr/bin/env python3
"""
Visualizations Management Example

Demonstrates the Kibana Visualizations HTTP API (generally available since 9.5):
1. Create a Lens metric visualization
2. Get it by ID
3. Update (rename) it
4. Search visualizations by title
5. Delete it (with cleanup in finally)

Run this example:
    python examples/visualizations_management.py
"""

import uuid

from utils import create_kibana_client, print_kept, resource_prefix, should_cleanup

from kibana.exceptions import NotFoundError

PREFIX = resource_prefix(__file__)  # "kbnpy-visualizations"


def metric_config(title: str) -> dict:
    """Minimal Lens metric visualization: count of docs in an index pattern."""
    return {
        "type": "metric",
        "title": title,
        "data_source": {
            "type": "data_view_spec",
            "index_pattern": "logs-*",
        },
        "query": {"expression": "", "language": "kql"},
        "metrics": [{"type": "primary", "operation": "count"}],
    }


def main() -> None:
    client = create_kibana_client()
    title = f"{PREFIX}-{uuid.uuid4().hex[:8]}"
    viz_id = None
    created: list[tuple[str, str]] = []
    try:
        # 0. Idempotent start: this example's visualizations get server-assigned IDs,
        #    so there is no fixed ID to pre-delete. Instead clear this example's OWN
        #    leftovers from earlier kept runs by matching its title prefix (own scope
        #    only — never touches visualizations another example or you created).
        leftovers = client.visualizations.get_all(query=f"{PREFIX}*", per_page=100)
        for item in leftovers.body["data"]:
            try:
                client.visualizations.delete(id=item["id"])
            except NotFoundError:
                pass
        if leftovers.body["data"]:
            print(f"Cleared {len(leftovers.body['data'])} leftover visualization(s)")

        # 1. Create — the server assigns the ID and returns {id, data, meta}
        created_viz = client.visualizations.create(data=metric_config(title))
        viz_id = created_viz.body["id"]
        created.append(("visualization", viz_id))
        print(f"Created visualization {viz_id!r} titled {title!r}")

        # 2. Get by ID
        fetched = client.visualizations.get(id=viz_id)
        print(f"Fetched type={fetched.body['data']['type']}")
        print(f"        created_at={fetched.body['meta']['created_at']}")

        # 3. Update — the body fully replaces the stored configuration
        renamed = f"{title}-renamed"
        updated = client.visualizations.update(id=viz_id, data=metric_config(renamed))
        print(f"Renamed to {updated.body['data']['title']!r}")

        # 4. Search by title text (paginated envelope: data + meta)
        results = client.visualizations.get_all(query=f"{PREFIX}*", per_page=10)
        print(f"Search found {results.body['meta']['total']} visualization(s):")
        for item in results.body["data"]:
            print(f"  - {item['id']}: {item['data']['title']}")
    finally:
        # 5. Delete (cleanup)
        if viz_id is not None:
            if should_cleanup():
                try:
                    client.visualizations.delete(id=viz_id)
                    print(f"Deleted visualization {viz_id!r}")
                except NotFoundError:
                    pass
            else:
                print_kept(created)
        client.close()


if __name__ == "__main__":
    main()
