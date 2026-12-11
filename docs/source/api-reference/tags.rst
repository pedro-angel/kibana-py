TagsClient
==========

Client for the Kibana tags API (Kibana 9.5 and later).

.. note::
   Tags label dashboards, visualizations, Discover sessions and library items. The
   API is **experimental** in Kibana and may change. It works on a Basic license.

Every method accepts an optional ``space_id``.

.. currentmodule:: kibana._sync.client.tags

.. autoclass:: TagsClient
   :members:
   :inherited-members:
   :show-inheritance:
   :special-members: __init__

Async usage
-----------

:class:`~kibana._async.client.tags.AsyncTagsClient` has the same methods; await each call.
