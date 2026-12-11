MarkdownsClient
===============

Client for the Kibana markdown library API, added in Kibana 9.6.

.. note::
   A markdown library item is a reusable dashboard panel holding Markdown text.
   The API is **experimental** in Kibana 9.6 and may change. It works on a Basic
   license. Against Kibana 9.5 every method raises :class:`~kibana.KibanaVersionError`.

Every method accepts an optional ``space_id``.

.. currentmodule:: kibana._sync.client.markdowns

.. autoclass:: MarkdownsClient
   :members:
   :inherited-members:
   :show-inheritance:
   :special-members: __init__

Async usage
-----------

:class:`~kibana._async.client.markdowns.AsyncMarkdownsClient` has the same methods; await each call.
