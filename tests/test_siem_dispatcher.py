import json
import time
from unittest.mock import MagicMock, patch

from adcs.feedback.siem_dispatcher import AlertDispatcher, SIEMProtocol


def test_siem_dispatcher_enqueues_and_processes():
    received_payloads = []

    def mock_send(url, payload, headers=None, timeout=3.0):
        received_payloads.append((url, payload))
        return True

    dispatcher = AlertDispatcher(
        webhook_urls=["https://hooks.slack.com/services/test/123"],
        splunk_url="https://splunk.corp.net:8088/services/collector",
        splunk_token="test-splunk-token",
        elastic_url="https://es.corp.net:9200",
        elastic_api_key="test-api-key",
        worker_threads=1,
    )
    dispatcher._send_http_json = mock_send

    assert dispatcher.is_configured() is True

    dispatcher.dispatch_alert(
        alert_id=101,
        alert_type="CANARY_DOCX_TRIGGERED",
        trace_id="ADCS-A1B2C3D4",
        username="insider_bob",
        original_filename="secret_strategy.docx",
        generated_filename="decoy_secret_strategy.docx",
        severity="HIGH",
    )

    # Allow worker thread to drain queue
    dispatcher._queue.join()
    dispatcher.stop()

    assert len(received_payloads) == 3
    urls = [call[0] for call in received_payloads]
    assert "https://hooks.slack.com/services/test/123" in urls
    assert "https://splunk.corp.net:8088/services/collector" in urls
    assert "https://es.corp.net:9200/adcs-alerts/_doc" in urls

    webhook_event = [p for u, p in received_payloads if "slack" in u][0]
    assert webhook_event["alert"]["id"] == 101
    assert webhook_event["alert"]["username"] == "insider_bob"
    assert webhook_event["alert"]["severity"] == "HIGH"
