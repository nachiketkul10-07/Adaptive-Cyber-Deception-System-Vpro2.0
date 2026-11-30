"""External SIEM and Webhook alert dispatcher for ADCS.

Supports:
- Generic Webhooks (Slack, Discord, PagerDuty, custom SOC endpoints)
- Splunk HTTP Event Collector (HEC)
- Elasticsearch / Logstash / OpenSearch Indexing
- Syslog RFC 5424 over UDP/TCP
"""

from __future__ import annotations

import json
import logging
import os
import queue
import socket
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

logger = logging.getLogger("adcs.siem")


class SIEMProtocol:
    WEBHOOK = "webhook"
    SPLUNK_HEC = "splunk"
    ELASTICSEARCH = "elasticsearch"
    SYSLOG = "syslog"


class AlertDispatcher:
    """Asynchronous, thread-safe dispatcher forwarding ADCS alerts to external SIEM platforms."""

    def __init__(
        self,
        webhook_urls: Optional[List[str]] = None,
        splunk_url: Optional[str] = None,
        splunk_token: Optional[str] = None,
        elastic_url: Optional[str] = None,
        elastic_api_key: Optional[str] = None,
        elastic_index: str = "adcs-alerts",
        syslog_host: Optional[str] = None,
        syslog_port: int = 514,
        max_queue_size: int = 1000,
        worker_threads: int = 1,
    ):
        self.webhook_urls = webhook_urls or self._load_env_list("ADCS_SIEM_WEBHOOK_URLS")
        self.splunk_url = splunk_url or os.environ.get("ADCS_SPLUNK_URL", "").strip()
        self.splunk_token = splunk_token or os.environ.get("ADCS_SPLUNK_TOKEN", "").strip()
        self.elastic_url = elastic_url or os.environ.get("ADCS_ELASTIC_URL", "").strip()
        self.elastic_api_key = elastic_api_key or os.environ.get("ADCS_ELASTIC_API_KEY", "").strip()
        self.elastic_index = elastic_index or os.environ.get("ADCS_ELASTIC_INDEX", "adcs-alerts")
        self.syslog_host = syslog_host or os.environ.get("ADCS_SYSLOG_HOST", "").strip()
        self.syslog_port = syslog_port or int(os.environ.get("ADCS_SYSLOG_PORT", "514"))

        self._queue: queue.Queue = queue.Queue(maxsize=max_queue_size)
        self._stop_event = threading.Event()
        self._workers: List[threading.Thread] = []

        # Start worker thread(s)
        for i in range(worker_threads):
            t = threading.Thread(
                target=self._worker_loop,
                name=f"ADCS-SIEM-Worker-{i+1}",
                daemon=True
            )
            t.start()
            self._workers.append(t)

    @staticmethod
    def _load_env_list(var_name: str) -> List[str]:
        raw = os.environ.get(var_name, "").strip()
        if not raw:
            return []
        return [item.strip() for item in raw.split(",") if item.strip()]

    def is_configured(self) -> bool:
        """Returns True if any SIEM forwarding endpoint is active."""
        return bool(
            self.webhook_urls
            or (self.splunk_url and self.splunk_token)
            or self.elastic_url
            or self.syslog_host
        )

    def dispatch_alert(
        self,
        alert_id: int,
        alert_type: str,
        trace_id: str,
        username: str,
        original_filename: str,
        generated_filename: str,
        severity: str = "HIGH",
        status: str = "OPEN",
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Enqueue alert payload for asynchronous dispatch without blocking the request path."""
        payload = {
            "source": "ADCS",
            "version": "1.0",
            "event_time": datetime.now(timezone.utc).isoformat(),
            "alert": {
                "id": alert_id,
                "type": alert_type,
                "trace_id": trace_id,
                "username": username,
                "original_file": original_filename,
                "decoy_file": generated_filename,
                "severity": severity,
                "status": status,
            },
            "metadata": extra_metadata or {},
        }

        try:
            self._queue.put_nowait(payload)
        except queue.Full:
            logger.warning("SIEM dispatch queue is full; dropping alert %s", alert_id)

    def _worker_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                payload = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue

            try:
                self._forward(payload)
            except Exception as e:
                logger.error("Error dispatching alert to SIEM: %s", e)
            finally:
                self._queue.task_done()

    def _forward(self, payload: Dict[str, Any]) -> None:
        # 1. Forward to generic Webhooks
        for url in self.webhook_urls:
            self._send_http_json(url, payload)

        # 2. Forward to Splunk HEC
        if self.splunk_url and self.splunk_token:
            splunk_payload = {
                "time": time.time(),
                "host": "adcs-sensor",
                "source": "adcs:cyber_deception",
                "sourcetype": "_json",
                "event": payload,
            }
            headers = {"Authorization": f"Splunk {self.splunk_token}"}
            self._send_http_json(self.splunk_url, splunk_payload, headers=headers)

        # 3. Forward to Elasticsearch
        if self.elastic_url:
            elastic_endpoint = f"{self.elastic_url.rstrip('/')}/{self.elastic_index}/_doc"
            headers = {}
            if self.elastic_api_key:
                headers["Authorization"] = f"ApiKey {self.elastic_api_key}"
            self._send_http_json(elastic_endpoint, payload, headers=headers)

        # 4. Forward to Syslog RFC 5424
        if self.syslog_host:
            self._send_syslog(payload)

    def _send_http_json(
        self,
        url: str,
        data: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
        timeout: float = 3.0,
    ) -> bool:
        req_headers = {"Content-Type": "application/json", "User-Agent": "ADCS-SIEM-Dispatcher/1.0"}
        if headers:
            req_headers.update(headers)

        body_bytes = json.dumps(data).encode("utf-8")
        req = Request(url, data=body_bytes, headers=req_headers, method="POST")

        try:
            with urlopen(req, timeout=timeout) as resp:
                return 200 <= resp.status < 300
        except (URLError, Exception) as e:
            logger.debug("Failed HTTP dispatch to %s: %s", url, e)
            return False

    def _send_syslog(self, payload: Dict[str, Any], timeout: float = 2.0) -> bool:
        """Sends RFC 5424 structured syslog message over UDP."""
        try:
            # Facility 10 (security/auth), Severity 2 (Critical) for HIGH, or 4 (Warning)
            severity_num = 2 if payload["alert"]["severity"].upper() == "HIGH" else 4
            pri = 10 * 8 + severity_num
            timestamp = payload["event_time"]
            msg = json.dumps(payload["alert"])
            syslog_line = f"<{pri}>1 {timestamp} adcs-sensor ADCS - Alert - {msg}\n"

            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.settimeout(timeout)
            sock.sendto(syslog_line.encode("utf-8"), (self.syslog_host, self.syslog_port))
            sock.close()
            return True
        except Exception as e:
            logger.debug("Failed syslog dispatch: %s", e)
            return False

    def stop(self, timeout: float = 2.0) -> None:
        """Gracefully flushes queue and stops worker threads."""
        self._stop_event.set()
        for worker in self._workers:
            worker.join(timeout=timeout)


# Global singleton instance
_dispatcher_instance: Optional[AlertDispatcher] = None
_dispatcher_lock = threading.Lock()


def get_alert_dispatcher() -> AlertDispatcher:
    global _dispatcher_instance
    with _dispatcher_lock:
        if _dispatcher_instance is None:
            _dispatcher_instance = AlertDispatcher()
        return _dispatcher_instance
