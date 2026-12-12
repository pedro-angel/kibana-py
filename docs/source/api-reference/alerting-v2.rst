AlertingV2Client
================

Client for the Kibana Alerting v2 API, added in Kibana 9.6.

Alerting v2 is Kibana's ES|QL-based alerting system. It runs next to the classic
alerting framework (:doc:`alerting`), which stays available. It has three
resources:

- **Rules** run an ES|QL query on a schedule and raise alerts when it breaches.
- **Action policies** match alerts and send them to destinations, with grouping,
  throttling and snoozing.
- **Alerts** can be acknowledged, activated or deactivated, assigned and tagged,
  one at a time or in bulk.

.. note::
   Alerting v2 is generally available in Kibana 9.6. Rules and alerts work
   on a free Basic license. Creating, updating, replacing or enabling an
   action policy needs an Enterprise license (Kibana answers 403 below it);
   reading, disabling, snoozing, deleting and rotating a policy's API key
   work on any license. Against a Kibana 9.5 server every method raises
   :class:`~kibana.KibanaVersionError` before sending anything.

Every method accepts an optional ``space_id``.

.. currentmodule:: kibana._sync.client.alerting_v2

.. autoclass:: AlertingV2Client
   :members:
   :inherited-members:
   :show-inheritance:
   :special-members: __init__

   .. rubric:: Rules

   An alert rule needs ``no_data`` and ``recovery`` as well as the query and the
   schedule:

   .. code-block:: python

      rule = client.alerting_v2.create_rule(
          kind="alert",
          metadata={"name": "Host CPU high", "tags": ["infra"]},
          query={
              "base": "FROM metrics-* | STATS avg_cpu = AVG(host.cpu.usage) BY host.name",
              "breach": {"segment": "WHERE avg_cpu > 0.9"},
          },
          schedule={"every": "1m", "lookback": "5m"},
          no_data={"strategy": "keep_last"},
          recovery={"strategy": "no_breach"},
      )
      client.alerting_v2.run_rule(id=rule.body["id"])

   .. rubric:: Operations by query preview first

   ``delete_rules_by_query`` and the other ``*_by_query`` methods only preview
   unless ``force=True``: the response holds ``match_count`` and a ``sample`` of
   matching ids, and nothing changes.

   .. code-block:: python

      preview = client.alerting_v2.disable_rules_by_query(search="staging")
      print(preview.body["match_count"])
      client.alerting_v2.disable_rules_by_query(search="staging", force=True)

   .. rubric:: Alerts

   .. code-block:: python

      client.alerting_v2.bulk_ack_alerts(items=[{"alert_id": "a1"}, {"alert_id": "a2"}])
      client.alerting_v2.assign_alert(id="a1", assignee_uid="u_abc123")

Async usage
-----------

:class:`~kibana._async.client.alerting_v2.AsyncAlertingV2Client` has the same
methods; await each call.
