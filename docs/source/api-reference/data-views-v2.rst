DataViewsV2Client
=================

Client for the Kibana data views v2 API, added in Kibana 9.6.

.. note::
   The v2 API uses a flatter, snake_case model (``index_pattern``, ``time_field``,
   ``field_settings``) and manages the same data views as :doc:`data-views`, which
   stays available for runtime fields, the default data view and reference swaps.
   It works on a Basic license. Against Kibana 9.5 every method raises
   :class:`~kibana.KibanaVersionError` before sending anything.

Every method accepts an optional ``space_id``.

.. currentmodule:: kibana._sync.client.data_views_v2

.. autoclass:: DataViewsV2Client
   :members:
   :inherited-members:
   :show-inheritance:
   :special-members: __init__

Async usage
-----------

:class:`~kibana._async.client.data_views_v2.AsyncDataViewsV2Client` has the same methods; await each call.
