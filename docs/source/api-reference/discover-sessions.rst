DiscoverSessionsClient
======================

Client for the Kibana Discover sessions API, added in Kibana 9.6.

.. note::
   A Discover session (formerly a saved search) stores one or more Discover tabs.
   The API is generally available in 9.6 and works on a Basic license. Against
   Kibana 9.5 every method raises :class:`~kibana.KibanaVersionError`; there,
   Discover sessions are saved objects of type ``search``.

Every method accepts an optional ``space_id``.

.. currentmodule:: kibana._sync.client.discover_sessions

.. autoclass:: DiscoverSessionsClient
   :members:
   :inherited-members:
   :show-inheritance:
   :special-members: __init__

Async usage
-----------

:class:`~kibana._async.client.discover_sessions.AsyncDiscoverSessionsClient` has the same methods; await each call.
