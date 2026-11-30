from adcs.interceptor.proxy_interceptor import (
    InlineInterceptionProxy,
    generate_nginx_sidecar_config,
)


def test_proxy_interceptor_bypasses_non_file_routes():
    proxy = InlineInterceptionProxy()
    eval_result = proxy.evaluate_request(
        method="GET",
        path="/api/v1/auth/me",
        headers={"User-Agent": "Browser"},
        client_ip="192.168.1.100",
    )
    assert eval_result["action"] == "ALLOW"
    assert eval_result["intercepted"] is False
    assert eval_result["headers_to_add"]["X-ADCS-Proxy"] == "Bypass"


def test_proxy_interceptor_intercepts_file_request_with_allow():
    proxy = InlineInterceptionProxy()
    eval_result = proxy.evaluate_request(
        method="GET",
        path="/api/v1/files/download/financial_2026.csv",
        headers={"User-Agent": "Browser"},
        client_ip="192.168.1.100",
    )
    assert eval_result["action"] == "ALLOW"
    assert eval_result["intercepted"] is True
    assert eval_result["target_resource"] == "financial_2026.csv"
    assert eval_result["headers_to_add"]["X-ADCS-Action"] == "ALLOW"


def test_proxy_interceptor_triggers_inline_decoy():
    def mock_decision_callback(context):
        if "sensitive_payroll.xlsx" in context["filename"]:
            return {
                "action": "SERVE_DECOY",
                "trace_id": "ADCS-TRACE-9999",
                "decoy_url": "/api/v1/decoys/ADCS-TRACE-9999.xlsx",
            }
        return {"action": "ALLOW"}

    proxy = InlineInterceptionProxy(adcs_decision_callback=mock_decision_callback)
    eval_result = proxy.evaluate_request(
        method="GET",
        path="/api/v1/files/download/sensitive_payroll.xlsx",
        headers={"User-Agent": "AttackerTool/1.0"},
        client_ip="10.0.0.99",
    )
    assert eval_result["action"] == "SERVE_DECOY"
    assert eval_result["intercepted"] is True
    assert eval_result["trace_id"] == "ADCS-TRACE-9999"
    assert eval_result["headers_to_add"]["X-ADCS-Trace-ID"] == "ADCS-TRACE-9999"
    assert eval_result["redirect_or_rewrite_url"] == "/api/v1/decoys/ADCS-TRACE-9999.xlsx"


def test_generate_nginx_sidecar_config():
    config = generate_nginx_sidecar_config(listen_port=443, server_name="cyber.enterprise.local")
    assert "listen 443;" in config
    assert "server_name cyber.enterprise.local;" in config
    assert "proxy_pass http://127.0.0.1:8000/api/v1/files/;" in config
    assert "X-ADCS-Trace-ID" in config
