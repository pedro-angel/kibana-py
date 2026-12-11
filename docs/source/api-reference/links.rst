LinksClient
===========

Client for the Kibana links library API, added in Kibana 9.6.

.. note::
   A links library item is a reusable dashboard panel listing links to dashboards
   or URLs. The API is **experimental** in Kibana 9.6 and may change. It works on a
   Basic license. Against Kibana 9.5 every method raises
   :class:`~kibana.KibanaVersionError`.

Every method accepts an optional ``space_id``.

.. currentmodule:: kibana._sync.client.links

.. autoclass:: LinksClient
   :members:
   :inherited-members:
   :show-inheritance:
   :special-members: __init__

Async usage
-----------

:class:`~kibana._async.client.links.AsyncLinksClient` has the same methods; await each call.
