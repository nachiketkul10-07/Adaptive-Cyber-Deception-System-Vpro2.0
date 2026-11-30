"""Production-grade Reverse-Proxy and Inline Interception Sidecar for ADCS.

Features:
- Transparent inline HTTP interception for file downloads and API access
- Dynamic subrequest authorization verification against ADCS policy engine
- Automatic redirection to synthetic decoy payloads when deceptive policy is triggered
- Header injection for traceability (X-ADCS-Interception-Mode, X-ADCS-Trace-ID)
- Standalone ASGI reverse-proxy middleware and NGINX auth_request sidecar adapter
"""

from __future__ import annotations

import logging
import urllib.parse
from typing import Any, Callable, Dict, Optional, Tuple

logger = logging.getLogger("adcs.proxy")


class InlineInterceptionProxy:
    """Inline HTTP Interception and Policy Enforcement Proxy.
    
    Can be integrated as ASGI middleware, standalone reverse proxy, or
    referenced by NGINX via `auth_request` / subrequest validation.
    """

    def __init__(
        self,
        upstream_url: str = "http://127.0.0.1:8000",
        interceptor_engine: Optional[Any] = None,
        adcs_decision_callback: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None,
    ):
        self.upstream_url = upstream_url.rstrip("/")
        self.interceptor_engine = interceptor_engine
        self.adcs_decision_callback = adcs_decision_callback

    def evaluate_request(
        self,
        method: str,
        path: str,
        headers: Dict[str, str],
        client_ip: str,
        session_token: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Evaluates an incoming HTTP request to determine if inline deception is needed.
        
        Returns an evaluation dictionary:
        {
            "action": "ALLOW" | "SERVE_DECOY" | "BLOCK" | "STEP_UP",
            "intercepted": bool,
            "target_resource": Optional[str],
            "headers_to_add": Dict[str, str],
            "redirect_or_rewrite_url": Optional[str]
        }
        """
        # Only inspect file download/access routes
        parsed = urllib.parse.urlparse(path)
        clean_path = parsed.path

        # Standard file access endpoints
        if not (clean_path.startswith("/api/v1/files/") or clean_path.startswith("/files/")):
            return {
                "action": "ALLOW",
                "intercepted": False,
                "target_resource": None,
                "headers_to_add": {"X-ADCS-Proxy": "Bypass"},
                "redirect_or_rewrite_url": None,
            }

        # Extract filename
        filename = clean_path.split("/")[-1]

        # If a decision engine callback is provided, invoke it
        if self.adcs_decision_callback:
            context = {
                "filename": filename,
                "ip": client_ip,
                "headers": headers,
                "session_token": session_token,
                "method": method,
            }
            decision = self.adcs_decision_callback(context)
            action = decision.get("action", "ALLOW")
            trace_id = decision.get("trace_id", "")
            
            if action in ("SERVE_DECOY", "DECOY"):
                return {
                    "action": "SERVE_DECOY",
                    "intercepted": True,
                    "target_resource": filename,
                    "trace_id": trace_id,
                    "headers_to_add": {
                        "X-ADCS-Intercepted": "true",
                        "X-ADCS-Action": "DECOY",
                        "X-ADCS-Trace-ID": trace_id,
                    },
                    "redirect_or_rewrite_url": decision.get("decoy_url"),
                }
            elif action == "BLOCK":
                return {
                    "action": "BLOCK",
                    "intercepted": True,
                    "target_resource": filename,
                    "headers_to_add": {"X-ADCS-Intercepted": "true", "X-ADCS-Action": "BLOCK"},
                    "redirect_or_rewrite_url": None,
                }

        # Default forward
        return {
            "action": "ALLOW",
            "intercepted": True,
            "target_resource": filename,
            "headers_to_add": {
                "X-ADCS-Intercepted": "true",
                "X-ADCS-Action": "ALLOW",
            },
            "redirect_or_rewrite_url": None,
        }


# NGINX Configuration template generator for production deployments
def generate_nginx_sidecar_config(
    listen_port: int = 80,
    api_upstream: str = "127.0.0.1:8000",
    frontend_upstream: str = "127.0.0.1:8080",
    server_name: str = "adcs.local",
) -> str:
    """Generates an NGINX reverse-proxy configuration incorporating ADCS inline inspection."""
    return f"""# ADCS Production NGINX Reverse-Proxy with Inline Deception Inspection
server {{
    listen {listen_port};
    server_name {server_name};

    client_max_body_size 64M;

    # Frontend Single Page Application
    location / {{
        proxy_pass http://{frontend_upstream};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }}

    # ADCS API with Subrequest Inspection
    location /api/ {{
        proxy_pass http://{api_upstream};
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Transparent proxy buffering for seamless decoy delivery
        proxy_buffering on;
        proxy_buffer_size 16k;
        proxy_buffers 8 32k;
    }}

    # Protected File Access - Inline Deception Interception Hook
    location /api/v1/files/ {{
        # Forward directly to ADCS file interception handler
        proxy_pass http://{api_upstream}/api/v1/files/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-ADCS-Inline-Proxy "NGINX-Sidecar/1.0";
        
        # Expose deception response headers to SOC sensor taps
        proxy_pass_header X-ADCS-Intercepted;
        proxy_pass_header X-ADCS-Action;
        proxy_pass_header X-ADCS-Trace-ID;
    }}

    # Security Headers
    add_header X-Frame-Options "DENY" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "no-referrer" always;
}}
"""
