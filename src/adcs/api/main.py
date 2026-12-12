import uuid
import base64
import secrets
import sqlite3
import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from adcs.interceptor.file_interceptor import FileInterceptor
from adcs.context.location_provider import NetworkLocationProvider
from adcs.context.timezone_provider import LocationTimezoneProvider
from adcs.risk.risk_engine import RiskEngine
from adcs.models.access_event import AccessEvent
from adcs.storage.behavior_database import BehaviorDatabase
from adcs.risk.feature_engine import FeatureDataUnavailable, FeatureEngine
from adcs.decision.decision_engine import DecisionEngine
from adcs.policy.policy_engine import PolicyEngine
from adcs.deception.deception_engine import DeceptionEngine
from adcs.deception.sandbox_manager import SandboxManager
from adcs.feedback.trace_database import TraceDatabase
from adcs.feedback.trace_monitor import TraceMonitor
from adcs.feedback.alert_database import AlertDatabase
from adcs.feedback.feedback_database import FeedbackDatabase
from adcs.feedback.feedback_engine import FeedbackEngine
from adcs.storage.system_database import SystemDatabase
from adcs.trust.trust_database import TrustDatabase
from adcs.trust.trust_engine import TrustEngine
from adcs.api.live_simulator import run_live_simulation
from adcs.api.auth import (
    router as auth_router,
    ALLOWED_ORIGINS,
    require_user,
    require_analyst,
    require_admin,
    require_recent_step_up,
    audit,
    csrf_token_for_session,
    _extract_token,
    verify_audit_chain,
    list_latest_login_locations,
)
from adcs.api.responses import GeneratedArtifactResponse


# ============================================================
# REQUEST MODELS
# ============================================================

class FileAccessRequest(BaseModel):

    filename: str = Field(min_length=1, max_length=260)

    username: str = ""

    device: str = "web-client"


class TraceCheckRequest(BaseModel):

    content: str


class UserRequest(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    role: str
    department: str
    device: str = "web-client"
    location: str = "Corporate HQ"
    full_name: str | None = None
    email: str | None = None
    password: str | None = None
    account_status: str = "ACTIVE"
    must_change_password: bool = True
    mfa_required: bool = False
    sensitivity_ceiling: float = Field(default=1.0, ge=0.0, le=1.0)
    resource_scope: str = "ALL"


class UserUpdateSchema(BaseModel):
    role: str | None = None
    department: str | None = None
    device: str | None = None
    location: str | None = None
    full_name: str | None = None
    email: str | None = None
    account_status: str | None = None
    must_change_password: bool | None = None
    sensitivity_ceiling: float | None = Field(default=None, ge=0.0, le=1.0)
    resource_scope: str | None = None


class FileRegistrationRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=260)
    owner_department: str
    sensitivity: float = Field(ge=0.0, le=1.0)
    file_type: str
    access_scope: str = "ALL"
    status: str = "ENABLED"


class FileUpdateSchema(BaseModel):
    owner_department: str | None = None
    sensitivity: float | None = Field(default=None, ge=0.0, le=1.0)
    file_type: str | None = None
    access_scope: str | None = None
    status: str | None = None


class AlertStatusUpdateSchema(BaseModel):
    status: str


class SettingsUpdateSchema(BaseModel):
    settings: dict


class FeedbackRequest(BaseModel):

    username: str

    feedback_type: str

    event_id: int | None = None

    trace_id: str | None = None

    details: str = ""


# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="Adaptive Cyber Deception System Using AI",
    version="0.1.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)


@app.middleware("http")
async def response_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.middleware("http")
async def csrf_protection(request: Request, call_next):
    if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path != "/auth/login":
        session_token = _extract_token(request)
        # Leave unauthenticated requests to the authentication dependency so
        # callers receive the ordinary 401 response rather than an oracle.
        if session_token:
            origin = request.headers.get("origin")
            supplied = request.headers.get("x-adcs-csrf", "")
            expected = csrf_token_for_session(session_token)
            if origin and origin not in ALLOWED_ORIGINS:
                return JSONResponse(status_code=403, content={"detail": "Request origin is not allowed."})
            if not supplied or not secrets.compare_digest(supplied, expected):
                return JSONResponse(status_code=403, content={"detail": "CSRF validation failed."})
    return await call_next(request)


def _scope_matches(scope_value: str | None, user: dict, resource: dict) -> bool:
    """Interpret persisted scopes without trusting any request-body identity fields.

    Supported scope values are ALL, DEPARTMENT, USER:<username>, ROLE:<role>,
    or a comma-separated list of usernames/resource names/resource IDs.
    """
    if not isinstance(scope_value, str):
        return False
    scope = scope_value.strip()
    if not scope:
        return False
    if scope.upper() == "ALL":
        return True
    if scope.upper() == "DEPARTMENT":
        user_department = user.get("department")
        resource_department = resource.get("owner_department")
        if (
            not isinstance(user_department, str)
            or not user_department.strip()
            or not isinstance(resource_department, str)
            or not resource_department.strip()
        ):
            return False
        return user_department.strip().casefold() == resource_department.strip().casefold()
    entries = {part.strip().casefold() for part in scope.split(",") if part.strip()}
    username_value = user.get("username")
    username = username_value.strip().casefold() if isinstance(username_value, str) else ""
    role_value = user.get("role")
    role = role_value.strip().casefold() if isinstance(role_value, str) else ""
    resource_values = set()
    for value in (resource.get("filename"), resource.get("resource_id")):
        if isinstance(value, str) and value.strip():
            resource_values.add(value.strip().casefold())
    return (
        bool(username) and (username in entries or f"user:{username}" in entries)
        or bool(role) and (role in entries or f"role:{role}" in entries)
        or bool(resource_values & entries)
    )


def _resource_allowed(user: dict, resource: dict) -> bool:
    status = resource.get("status")
    if not isinstance(status, str) or status.strip().upper() != "ENABLED":
        return False
    try:
        if float(resource.get("sensitivity", 1.0)) > float(user.get("sensitivity_ceiling", 1.0)):
            return False
    except (TypeError, ValueError):
        return False
    return (
        _scope_matches(user.get("resource_scope"), user, resource)
        and _scope_matches(resource.get("access_scope"), user, resource)
    )


def _list_user_files(user: dict):
    username = user.get("username") or ""
    files = []
    for resource in system_database.get_files():
        is_enabled = (resource.get("status") or "").strip().upper() == "ENABLED"
        has_pre_approval = is_enabled and system_database.get_active_pre_approval(username, resource["filename"]) is not None
        if not has_pre_approval and not _resource_allowed(user, resource):
            continue
        try:
            interceptor.validate_file(resource["filename"])
        except (FileNotFoundError, PermissionError):
            continue
        files.append(resource)
    return files


def _is_user_suspicious(user: dict) -> bool:
    """Return True when an employee's account is under suspicion and must request approval per file."""
    if (user.get("role") or "").upper() != "USER":
        return False
    username = user.get("username") or ""
    if (user.get("containment_state") or "NORMAL") == "SANDBOXED":
        return True
    safety_score = system_database.get_unblock_safety_score(username)
    if safety_score is not None and safety_score < 0.70:
        return True
    try:
        if float(trust_engine.get_trust(username)) < 0.40:
            return True
    except Exception:
        pass
    try:
        open_alerts = system_database.get_alerts(status="OPEN")
        if any(a.get("username") == username for a in open_alerts):
            return True
    except Exception:
        pass
    return False


# ============================================================
# SYSTEM COMPONENTS
# ============================================================

interceptor = FileInterceptor(os.environ.get("ADCS_ORIGINALS_PATH", "data/originals"))

# One clock boundary keeps feature windows and persisted access events aligned;
# tests may inject a deterministic clock without changing production behavior.
application_clock = datetime.now

risk_engine = RiskEngine()

behavior_database = BehaviorDatabase()

system_database = SystemDatabase()

feedback_database = FeedbackDatabase()

feature_engine = FeatureEngine(
    behavior_database,
    system_database,
    clock=lambda: application_clock(),
    feedback_database=feedback_database,
)

location_provider = NetworkLocationProvider()
timezone_provider = LocationTimezoneProvider()

decision_engine = DecisionEngine()

policy_engine = PolicyEngine(
    decision_engine
)

deception_engine = DeceptionEngine(
    os.environ.get("ADCS_DECOYS_PATH", str(Path(__file__).resolve().parents[3] / "data" / "decoys"))
)
sandbox_manager = SandboxManager(
    os.environ.get("ADCS_DECOYS_PATH", str(Path(__file__).resolve().parents[3] / "data" / "decoys"))
)

trace_database = TraceDatabase()

trace_monitor = TraceMonitor(
    trace_database
)

alert_database = AlertDatabase()

trust_database = TrustDatabase()

trust_engine = TrustEngine(
    trust_database
)

feedback_engine = FeedbackEngine(
    feedback_database,
    trust_engine
)

def _validate_cached_decoy(cache_path: Path, cache_record: dict) -> None:
    if (
        not cache_path.is_file()
        or not cache_record.get("generated_sha256")
        or trace_database.sha256_file(cache_path) != cache_record["generated_sha256"]
    ):
        raise HTTPException(
            status_code=503,
            detail="The previously issued decoy is unavailable or failed integrity verification.",
        )


def _prepare_user_decoy(source_path: str | Path, username: str):
    source_path = Path(source_path)
    source_sha256 = trace_database.sha256_file(source_path)
    cache_material = (
        f"adcs-user-decoy-v1\0{username}\0{source_path.name}\0{source_sha256}"
    ).encode("utf-8")
    cache_key = trace_database.sha256_bytes(cache_material)
    cache_path = deception_engine.cached_decoy_path(source_path, cache_key)
    cache_record = trace_database.find_cached_decoy(cache_key)

    if cache_record is not None:
        _validate_cached_decoy(cache_path, cache_record)
        delivery_path = deception_engine.copy_cached_decoy_for_delivery(
            cache_path,
            source_path,
        )
        return (
            delivery_path,
            cache_record["trace_id"],
            cache_record["generated_sha256"],
            cache_key,
            cache_path,
            True,
        )

    generated_path, trace_id = deception_engine.generate_decoy(source_path)
    generated_sha256 = trace_database.sha256_file(generated_path)
    return (
        generated_path,
        trace_id,
        generated_sha256,
        cache_key,
        cache_path,
        False,
    )


def _load_trust_context(username: str) -> tuple[float, dict]:
    """Load and validate persisted trust before evaluating an access request."""
    try:
        trust_value = trust_engine.get_trust(username)
        monitoring_profile = trust_engine.monitoring_profile(trust_value)
    except (TypeError, ValueError, OverflowError, sqlite3.Error) as error:
        raise HTTPException(
            status_code=503,
            detail="Trust context is temporarily unavailable.",
        ) from error
    return float(trust_value), monitoring_profile


def _load_decision_thresholds() -> dict[str, float]:
    """Read and validate the persisted thresholds before committing a decision."""
    try:
        stored_settings = system_database.get_settings()
        thresholds = {
            "risk_threshold_moderate": float(stored_settings.get("risk_threshold_moderate", {}).get("value", 0.40)),
            "risk_threshold_high": float(stored_settings.get("risk_threshold_high", {}).get("value", 0.70)),
            "suspicious_anomaly_threshold": float(stored_settings.get("suspicious_anomaly_threshold", {}).get("value", 0.95)),
            "high_anomaly_threshold": float(stored_settings.get("high_anomaly_threshold", {}).get("value", 0.99)),
        }
    except (sqlite3.Error, AttributeError, TypeError, ValueError, OverflowError) as error:
        raise HTTPException(
            status_code=503,
            detail="Policy configuration is unavailable or invalid.",
        ) from error

    if not (0.0 < thresholds["risk_threshold_moderate"] < thresholds["risk_threshold_high"] <= 1.0):
        raise HTTPException(status_code=503, detail="Risk policy configuration is invalid.")
    if not (0.0 <= thresholds["suspicious_anomaly_threshold"] < thresholds["high_anomaly_threshold"] <= 1.0):
        raise HTTPException(status_code=503, detail="Behavior policy configuration is invalid.")
    return thresholds


def _trigger_sandbox_block(
    username: str,
    reason: str,
    target_resource: str,
    source_ip: str | None = None,
    trace_id: str | None = None,
) -> None:
    """Record suspicious controlled-environment activity, block the user, and alert SOC/SIEM."""
    system_database.record_sandbox_activity(
        username=username,
        event_type="SANDBOX_SUSPICIOUS_ACTIVITY",
        target_resource=target_resource,
        detail=reason,
        suspicious=True,
        severity="HIGH",
        source_ip=source_ip,
    )
    system_database.block_user(
        username=username,
        reason=reason,
        transaction_hook=lambda conn: audit(
            actor="SYSTEM",
            action="USER_AUTO_BLOCKED",
            target=username,
            detail=reason,
            status="BLOCKED",
            connection=conn,
        ),
    )
    alert_database.create_alert(
        alert_type="SANDBOX_AUTO_BLOCKED",
        trace_id=trace_id or f"ADCS-BLK-{uuid.uuid4().hex[:10].upper()}",
        username=username,
        original_filename=target_resource,
        generated_filename="ACCOUNT_BLOCKED",
        severity="HIGH",
    )


class SandboxActivityReport(BaseModel):
    event_type: str = Field(min_length=2, max_length=80)
    target_resource: str | None = None
    detail: str | None = None
    suspicious: bool = False
    severity: str = "MEDIUM"


UNBLOCK_REASON_PROFILES: dict[str, dict[str, float | str]] = {
    "VERIFIED_FALSE_POSITIVE": {
        "label": "Verified False Positive (Authorized Activity)",
        "safety_score": 0.90,
        "restored_trust": 0.85,
    },
    "VERIFIED_TRAVEL_OR_VPN": {
        "label": "Verified Travel / Approved VPN Context",
        "safety_score": 0.75,
        "restored_trust": 0.75,
    },
    "CREDENTIAL_RESET_AND_REMEDIATED": {
        "label": "Credential Reset & Endpoint Remediated",
        "safety_score": 0.60,
        "restored_trust": 0.65,
    },
    "PROVISIONAL_SUPERVISED_ACCESS": {
        "label": "Provisional / Supervised Business Access",
        "safety_score": 0.35,
        "restored_trust": 0.50,
    },
}


class UnblockUserRequest(BaseModel):
    category: str = "VERIFIED_FALSE_POSITIVE"
    reason: str = ""


class TimedFileAccessCreateRequest(BaseModel):
    filename: str
    device: str = "Web Browser (ADCS Frontend)"


class FileRequestDecisionBody(BaseModel):
    note: str | None = None


class TraceFileCheckRequest(BaseModel):
    filename: str
    content_base64: str


# ============================================================
# HEALTH
# ============================================================

@app.get("/health")
def health():

    return {

        "status": "ok",

        "service": "adcs"
    }


# ============================================================
# FILE ACCESS
# ============================================================

@app.post("/files/access")
def access_file(
    request: FileAccessRequest,
    http_request: Request,
    current_user: dict = Depends(require_user)
):

    generated_response_path = None

    try:

        # ----------------------------------------------------
        # 1. INTERCEPT FILE REQUEST (IDENTITY FROM SESSION)
        # ----------------------------------------------------

        request.username = current_user["username"]
        # Device is taken from the server-side account record. A body-supplied
        # device label is not trusted as an identity or authorization signal.
        request.device = current_user.get("device") or "registered-device"
        client_ip = http_request.client.host if http_request.client else None
        is_sandboxed = (current_user.get("containment_state") or "NORMAL") == "SANDBOXED"

        # If already inside the controlled deception environment and requesting a trap lure,
        # immediately detect suspicious activity, block the user, and revoke sessions.
        if is_sandboxed and sandbox_manager.is_trap_lure(request.filename):
            _trigger_sandbox_block(
                username=request.username,
                reason=f"Accessed deception trap lure '{request.filename}' inside controlled environment.",
                target_resource=request.filename,
                source_ip=client_ip,
            )
            raise HTTPException(
                status_code=403,
                detail="Suspicious activity detected in controlled environment. Account has been blocked pending administrator review.",
            )

        try:
            resource = system_database.get_file_by_filename(request.filename)
        except Exception as error:
            raise HTTPException(
                status_code=503,
                detail="Protected resource metadata is temporarily unavailable.",
            ) from error
        active_pre_approval = None
        if resource is not None and (resource.get("status") or "").strip().upper() == "ENABLED":
            active_pre_approval = system_database.get_active_pre_approval(current_user["username"], request.filename)

        if resource is None or (active_pre_approval is None and not _resource_allowed(current_user, resource)):
            audit(
                actor=current_user["username"],
                action="RESOURCE_ACCESS_DENIED",
                target=Path(request.filename).name,
                detail="Resource is unavailable or access is not permitted.",
                status="DENIED"
            )
            raise HTTPException(status_code=404, detail="Access unavailable.")

        if (current_user.get("role") or "").upper() == "USER" and active_pre_approval is None:
            open_alerts = []
            try:
                open_alerts = [
                    a for a in system_database.get_alerts(status="OPEN")
                    if a.get("username") == current_user["username"]
                ]
            except Exception:
                open_alerts = []
            if is_sandboxed or open_alerts:
                audit(
                    actor=current_user["username"],
                    action="DIRECT_ACCESS_REQUIRES_APPROVAL",
                    target=Path(request.filename).name,
                    detail="Suspicious employee attempted direct download; redirected to approval request workflow.",
                    status="DENIED",
                )
                raise HTTPException(
                    status_code=403,
                    detail="Security review active. Please submit an access request for administrator approval.",
                )
            user_dept = (current_user.get("department") or "").strip().casefold()
            file_dept = (resource.get("owner_department") or "").strip().casefold()
            file_scope = (resource.get("access_scope") or "").strip().upper()
            if file_scope != "ALL" and user_dept != file_dept:
                raise HTTPException(
                    status_code=403,
                    detail="Cross-department file access requires an administrator approval request.",
                )

        request_id = f"req-{uuid.uuid4().hex[:12]}"

        access_request = interceptor.intercept(

            request.filename,

            request.username,

            request.device
        )


        # ----------------------------------------------------
        # 2. CALCULATE BEHAVIORAL FEATURES
        # ----------------------------------------------------

        request_location = location_provider.resolve(
            http_request.client.host if http_request.client else None,
            http_request.headers.get("x-forwarded-for"),
        )
        registered_location = current_user.get("location")
        timezone_name = (
            timezone_provider.resolve(request_location)
            or timezone_provider.resolve(registered_location)
        )
        timezone_source = (
            "network_location" if request_location and timezone_provider.resolve(request_location)
            else "account_location" if timezone_provider.resolve(registered_location)
            else None
        )
        trust_value, monitoring_profile = _load_trust_context(request.username)
        try:
            features = feature_engine.calculate_features(
                request.username,
                request.device,
                request.filename,
                request_location=request_location,
                expected_location=registered_location,
                timezone_name=timezone_name,
                monitoring_refresh_interval=monitoring_profile["model_refresh_after_new_events"],
                registered_sensitivity=resource["sensitivity"],
            )
        except FeatureDataUnavailable as error:
            raise HTTPException(
                status_code=503,
                detail="Resource risk context is temporarily unavailable.",
            ) from error


        # ----------------------------------------------------
        # 3. CALCULATE RAW RISK
        # ----------------------------------------------------

        risk_score = risk_engine.calculate_risk(
            features
        )


        # ----------------------------------------------------
        # 4. TRUST AND MONITORING INTENSITY
        # ----------------------------------------------------
        # Trust was loaded before feature extraction so it can select the
        # model-refresh cadence without suppressing any request evaluation.


        # ----------------------------------------------------
        # 5. APPLY TRUST TO RISK
        # ----------------------------------------------------

        effective_risk = trust_engine.apply_trust(

            risk_score,

            trust_value
        )

        unblock_safety_score = system_database.get_unblock_safety_score(request.username)
        if unblock_safety_score is not None:
            unblock_risk_multiplier = 1.0 + round((1.0 - unblock_safety_score) * 0.4, 4)
            effective_risk = min(1.0, round(effective_risk * unblock_risk_multiplier, 4))

        thresholds = _load_decision_thresholds()


        # ----------------------------------------------------
        # 6. DETERMINE RISK LEVEL
        # ----------------------------------------------------

        risk_level = risk_engine.get_risk_level(
            effective_risk,
            medium_threshold=thresholds["risk_threshold_moderate"],
            high_threshold=thresholds["risk_threshold_high"]
        )


        # ----------------------------------------------------
        # 7. BASELINE DECISION
        # ----------------------------------------------------

        baseline_decision = decision_engine.decide(

            effective_risk,
            moderate_threshold=thresholds["risk_threshold_moderate"],
            high_threshold=thresholds["risk_threshold_high"]
        )


        # ----------------------------------------------------
        # 8. POLICY ENGINE
        # ----------------------------------------------------

        policy_result = policy_engine.evaluate(

            features,

            effective_risk,

            trust_value,
            thresholds
        )


        response_mode = policy_result[
            "response_mode"
        ]


        policy_name = policy_result[
            "policy"
        ]


        policy_reason = policy_result[
            "reason"
        ]

        if response_mode == "DECOY" and risk_level != "HIGH":
            risk_level = "HIGH"
        elif response_mode == "MODIFIED" and risk_level == "LOW":
            risk_level = "MEDIUM"

        # If the user is already inside the controlled environment and continues
        # with elevated risk or non-original access, immediately block the account.
        if is_sandboxed and (response_mode in ("DECOY", "MODIFIED") or risk_level in ("MEDIUM", "HIGH") or effective_risk >= 0.45):
            _trigger_sandbox_block(
                username=request.username,
                reason=f"Continued suspicious access to '{request.filename}' while in controlled environment (risk={effective_risk:.2f}, mode={response_mode}).",
                target_resource=request.filename,
                source_ip=client_ip,
            )
            raise HTTPException(
                status_code=403,
                detail="Suspicious activity detected in controlled environment. Account has been blocked pending administrator review.",
            )

        # Observation buffer: when progressing to DECOY while still NORMAL, allow 2
        # requests in MEDIUM (MODIFIED) mode to observe attacker behavior before
        # serving DECOY and sandboxing the account on the 3rd request.
        increment_decoy_observation = False
        if active_pre_approval is not None:
            response_mode = "ORIGINAL"
            risk_level = "LOW"
            policy_name = "ADMIN_ONE_TIME_PRE_APPROVAL"
            policy_reason = f"Pre-approved once by {active_pre_approval['approved_by']}"
        elif not is_sandboxed and response_mode == "DECOY":
            obs_count = system_database.get_decoy_observation_count(request.username)
            if obs_count < 2:
                response_mode = "MODIFIED"
                risk_level = "MEDIUM"
                policy_name = "DECOY_OBSERVATION_BUFFER"
                policy_reason = (
                    f"Observation window ({obs_count + 1}/2): serving MODIFIED to observe "
                    "activity before DECOY & sandbox"
                )
                increment_decoy_observation = True

        # Even on low-risk requests while sandboxed, never serve original files;
        # force DECOY containment and log monitored sandbox access.
        if is_sandboxed and response_mode == "ORIGINAL":
            response_mode = "DECOY"
            policy_name = "CONTROLLED_SANDBOX_CONTAINMENT"
            policy_reason = "User is isolated inside the controlled deception environment."
            system_database.record_sandbox_activity(
                username=request.username,
                event_type="SANDBOX_MONITORED_ACCESS",
                target_resource=request.filename,
                detail=f"Monitored access inside controlled environment (risk={effective_risk:.2f}).",
                suspicious=False,
                severity="MEDIUM",
                source_ip=client_ip,
            )


        # ----------------------------------------------------
        # 10. VALIDATE FILE
        # ----------------------------------------------------

        file_path = interceptor.validate_file(

            request.filename
        )


        # ----------------------------------------------------
        # VARIABLES FOR FINAL RESPONSE
        # ----------------------------------------------------

        response_path = file_path

        trace_id = None
        generated_sha256 = None
        decoy_cache_key = None
        stable_decoy_path = None


        # ====================================================
        # ORIGINAL RESPONSE
        # ====================================================

        if response_mode == "ORIGINAL":

            response_path = file_path


        # ====================================================
        # MODIFIED RESPONSE
        # ====================================================

        elif response_mode == "MODIFIED":

            try:
                modified_path, trace_id = deception_engine.generate_modified_file(file_path)
            except ValueError:
                audit(request.username, "CONTENT_TRANSFORM_FAILED", request.filename, "No safe modified response could be generated.", "FAILED")
                raise HTTPException(status_code=503, detail="A safe modified response is unavailable for this file type.")


            response_path = modified_path
            generated_response_path = modified_path


        # ====================================================
        # DECOY RESPONSE
        # ====================================================

        elif response_mode == "DECOY":

            try:
                (
                    decoy_path,
                    trace_id,
                    generated_sha256,
                    decoy_cache_key,
                    stable_decoy_path,
                    _cache_hit,
                ) = _prepare_user_decoy(file_path, request.username)
            except ValueError:
                audit(request.username, "CONTENT_TRANSFORM_FAILED", request.filename, "No safe decoy response could be generated.", "FAILED")
                raise HTTPException(status_code=503, detail="A safe decoy response is unavailable for this file type.")


            response_path = decoy_path
            generated_response_path = decoy_path


        else:

            raise HTTPException(

                status_code=500,

                detail="Unknown response mode."
            )

        if trace_id is not None and generated_sha256 is None:
            generated_sha256 = trace_database.sha256_file(response_path)


        # ----------------------------------------------------
        # 11. CREATE COMPLETE ACCESS EVENT
        # ----------------------------------------------------

        event = AccessEvent(

            username=request.username,

            device=request.device,

            filename=request.filename,

            timestamp=application_clock(),

            risk_score=risk_score,

            risk_level=risk_level,

            trust_value=trust_value,

            effective_risk=effective_risk,

            baseline_decision=baseline_decision,

            policy_name=policy_name,

            policy_reason=policy_reason,

            response_mode=response_mode,

            trace_id=trace_id,

            request_id=request_id,

            feature_snapshot={
                "scores": {
                    name: features.get(name, 0.0)
                    for name in (
                        "time_deviation",
                        "device_consistency",
                        "access_frequency",
                        "rapid_resource_access",
                        "post_deception_retry",
                        "file_sensitivity",
                        "location_consistency",
                        "anomaly_score",
                    )
                },
                "availability": features["feature_availability"],
                "policy_thresholds": thresholds,
                "model": features.get("model_provenance", {"status": "UNAVAILABLE", "model_version": None}),
                "context": {
                    "timezone_name": features.get("timezone_name"),
                    "timezone_source": timezone_source,
                    "local_hour": features.get("local_hour"),
                },
                    "monitoring": monitoring_profile,
                "history_count": features["history_count"],
                "first_access_to_resource": features["first_access_to_resource"],
            }
        )


        # ----------------------------------------------------
        # 12. SAVE ACCESS EVENT
        # ----------------------------------------------------

        # Persist the decision event, trace, EW trust update, and audit record
        # atomically. Updated trust affects subsequent requests only.
        def persist_request_state(connection, persisted_event_id):
            nonlocal trace_id, generated_sha256

            trust_engine.update_trust_from_risk(
                request.username,
                risk_score,
                connection=connection,
            )
            if decoy_cache_key is not None:
                cached = trace_database.find_cached_decoy(
                    decoy_cache_key,
                    connection=connection,
                )
                if cached is None:
                    deception_engine.persist_cached_decoy(
                        response_path,
                        stable_decoy_path,
                    )
                    trace_database.save_trace(
                        trace_id,
                        request.username,
                        file_path.name,
                        file_path.name,
                        response_mode,
                        connection=connection,
                        generated_sha256=generated_sha256,
                        cache_key=decoy_cache_key,
                    )
                else:
                    _validate_cached_decoy(stable_decoy_path, cached)
                    if trace_id != cached["trace_id"]:
                        deception_engine.replace_delivery_with_cached(
                            response_path,
                            stable_decoy_path,
                        )
                        trace_id = cached["trace_id"]
                        generated_sha256 = cached["generated_sha256"]
                        connection.execute(
                            "UPDATE access_events SET trace_id = ? WHERE id = ?",
                            (trace_id, persisted_event_id),
                        )

            if active_pre_approval is not None:
                system_database.consume_file_pre_approval(
                    active_pre_approval["pre_approval_uuid"],
                    connection=connection,
                )
            if increment_decoy_observation:
                system_database.increment_decoy_observation_count(
                    request.username,
                    connection=connection,
                )

            if response_mode == "DECOY" and not is_sandboxed:
                system_database.set_user_sandboxed(request.username, connection=connection)
                system_database.record_sandbox_activity(
                    username=request.username,
                    event_type="SANDBOX_TRAP_ENTERED",
                    target_resource=file_path.name,
                    detail=f"Transitioned to controlled deception environment (risk={effective_risk:.2f}, trace={trace_id}).",
                    suspicious=False,
                    severity="HIGH",
                    source_ip=client_ip,
                    connection=connection,
                )
            if trace_id is not None and decoy_cache_key is None:
                trace_database.save_trace(
                    trace_id,
                    request.username,
                    file_path.name,
                    response_path.name,
                    response_mode,
                    connection=connection,
                    generated_sha256=generated_sha256,
                )
            audit(
                actor=request.username,
                action="ADCS_RESPONSE_DECISION",
                target=file_path.name,
                detail=(
                    f"request_id={request_id}; event_id={persisted_event_id}; "
                    f"response_mode={response_mode}; policy={policy_name}"
                ),
                status="SUCCESS",
                connection=connection,
            )

        event_id = behavior_database.save_event(
            event,
            transaction_hook=persist_request_state,
        )


        # ----------------------------------------------------
        # 13. RESPONSE HEADERS (STRIPPED FOR NORMAL USER ROLE)
        # ----------------------------------------------------

        headers = {}

        if current_user.get("role") in ("ANALYST", "ADMIN"):

            headers = {

                "X-ADCS-Risk-Score": str(
                    risk_score
                ),

                "X-ADCS-Effective-Risk": str(
                    effective_risk
                ),

                "X-ADCS-Trust": str(
                    trust_value
                ),

                "X-ADCS-Risk-Level": risk_level,

                "X-ADCS-Baseline-Decision":
                    baseline_decision,

                "X-ADCS-Policy":
                    policy_name,

                "X-ADCS-Response-Mode":
                    response_mode
            }


            if trace_id is not None:
                headers["X-ADCS-Trace-ID"] = trace_id



        # ----------------------------------------------------
        # 15. RETURN FILE
        # ----------------------------------------------------

        response_class = GeneratedArtifactResponse if generated_response_path is not None else FileResponse
        return response_class(
            path=response_path,
            filename=file_path.name,
            headers=headers,
        )


    except FileNotFoundError:

        if generated_response_path is not None:
            try:
                Path(generated_response_path).unlink(missing_ok=True)
            except OSError:
                pass

        raise HTTPException(

            status_code=404,

            detail="Requested file is unavailable"
        )


    except PermissionError:

        if generated_response_path is not None:
            try:
                Path(generated_response_path).unlink(missing_ok=True)
            except OSError:
                pass

        raise HTTPException(

            status_code=403,

            detail="Requested file is not accessible"
        )

    except Exception:
        if generated_response_path is not None:
            try:
                Path(generated_response_path).unlink(missing_ok=True)
            except OSError:
                pass
        raise


# ============================================================
# USERS
# ============================================================

@app.get("/users")
def get_users(current_user: dict = Depends(require_admin)):
    users = system_database.get_users()
    return {
        "count": len(users),
        "users": users
    }


@app.get("/users/login-locations")
def get_user_login_locations(current_user: dict = Depends(require_admin)):
    locations = list_latest_login_locations()
    return {"count": len(locations), "locations": locations}


@app.get("/users/{user_id}")
def get_user_by_id(user_id: int, current_user: dict = Depends(require_admin)):
    user = system_database.get_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": user}


@app.post("/users")
def create_user(
    request: UserRequest,
    current_user: dict = Depends(require_recent_step_up)
):
    from adcs.api.auth import hash_password, encrypt_totp_secret
    import pyotp
    if request.password:
        raise HTTPException(status_code=400, detail="Supply no password; ADCS generates a one-time temporary credential.")
    plain_pw = secrets.token_urlsafe(24)
    pw_hash = hash_password(plain_pw)
    temporary_expires_at = (datetime.now().astimezone() + __import__("datetime").timedelta(hours=24)).isoformat()

    if request.role not in {"USER", "ANALYST", "ADMIN"}:
        raise HTTPException(status_code=422, detail="Unsupported role.")
    if request.account_status != "ACTIVE":
        raise HTTPException(status_code=422, detail="New accounts must be created ACTIVE and receive a temporary credential.")
    if not 0 <= request.sensitivity_ceiling <= 1:
        raise HTTPException(status_code=422, detail="Sensitivity ceiling must be between 0 and 1.")
    if not isinstance(request.resource_scope, str) or not request.resource_scope.strip():
        raise HTTPException(status_code=422, detail="Resource scope must be a non-empty explicit value.")

    mfa_required = request.mfa_required or request.role == "ADMIN"

    try:
        u_id = system_database.add_user(
            username=request.username,
            role=request.role,
            department=request.department,
            device=request.device,
            location=request.location,
            full_name=request.full_name,
            email=request.email,
            password_hash=pw_hash,
            account_status=request.account_status,
            must_change_password=1,
            mfa_enabled=1 if mfa_required else 0,
            sensitivity_ceiling=request.sensitivity_ceiling,
            resource_scope=request.resource_scope,
            temporary_password_expires_at=temporary_expires_at,
            mfa_secret_encrypted=None,
            transaction_hook=lambda connection, created_id, formatted_uid: audit(
                actor=current_user["username"],
                action="USER_CREATED",
                target=request.username,
                detail=f"Created user {request.username} ({formatted_uid}) with role {request.role}",
                status="OK",
                connection=connection,
            ),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="Username already exists.")

    formatted_uid = f"ADCS-U-{u_id:06d}"
    return {
        "message": "User created successfully",
        "username": request.username,
        "user_id": formatted_uid,
        "temporary_password": plain_pw,
    }


@app.patch("/users/{user_id}")
def update_user(
    user_id: int,
    data: UserUpdateSchema,
    current_user: dict = Depends(require_recent_step_up)
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    updates = data.model_dump(exclude_unset=True)
    if "account_status" in updates and updates["account_status"] not in {"ACTIVE", "DISABLED"}:
        raise HTTPException(status_code=422, detail="Account status must be ACTIVE or DISABLED.")
    if "role" in updates and updates["role"] not in {"USER", "ANALYST", "ADMIN"}:
        raise HTTPException(status_code=422, detail="Unsupported role.")
    if "resource_scope" in updates and (
        not isinstance(updates["resource_scope"], str) or not updates["resource_scope"].strip()
    ):
        raise HTTPException(status_code=422, detail="Resource scope must be a non-empty explicit value.")

    def update_user_and_audit(connection):
        if updates:
            connection.execute("DELETE FROM sessions WHERE username = ?", (target_user["username"],))
        audit(
            actor=current_user["username"], action="USER_UPDATED",
            target=target_user["username"], detail=f"Updated user ID {user_id}",
            status="OK", connection=connection,
        )

    system_database.update_user(
        user_id,
        updates,
        transaction_hook=update_user_and_audit,
    )
    return {"message": "User updated successfully", "user_id": user_id}


@app.post("/users/{user_id}/disable")
def disable_user_route(
    user_id: int,
    current_user: dict = Depends(require_recent_step_up)
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    def disable_user_and_audit(connection):
        connection.execute("DELETE FROM sessions WHERE username = ?", (target_user["username"],))
        audit(
            actor=current_user["username"], action="USER_DISABLED",
            target=target_user["username"], detail=f"Disabled user {target_user['username']}",
            status="OK", connection=connection,
        )

    system_database.deactivate_user(
        user_id,
        transaction_hook=disable_user_and_audit,
    )
    return {"message": "User disabled successfully", "user_id": user_id}


@app.post("/users/{user_id}/enable")
def enable_user_route(
    user_id: int,
    current_user: dict = Depends(require_recent_step_up)
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    def enable_user_and_audit(connection):
        connection.execute("DELETE FROM sessions WHERE username = ?", (target_user["username"],))
        audit(
            actor=current_user["username"], action="USER_ENABLED",
            target=target_user["username"], detail=f"Enabled user {target_user['username']}",
            status="OK", connection=connection,
        )

    system_database.activate_user(
        user_id,
        transaction_hook=enable_user_and_audit,
    )
    return {"message": "User enabled successfully", "user_id": user_id}


@app.post("/users/{user_id}/unblock")
def unblock_user_route(
    user_id: int,
    data: UnblockUserRequest | None = None,
    current_user: dict = Depends(require_recent_step_up),
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    if data is None:
        raise HTTPException(
            status_code=422,
            detail="A valid unblock category and verification report (minimum 10 characters) are required.",
        )
    category = (data.category or "").strip()
    if category not in UNBLOCK_REASON_PROFILES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid unblock category. Choose one of: {', '.join(UNBLOCK_REASON_PROFILES.keys())}.",
        )
    reason = (data.reason or "").strip()
    if len(reason) < 10:
        raise HTTPException(
            status_code=422,
            detail="Please provide a valid verification report or justification (at least 10 characters).",
        )

    profile = UNBLOCK_REASON_PROFILES[category]
    safety_score = float(profile["safety_score"])
    restored_trust = float(profile["restored_trust"])

    def unblock_user_and_audit(connection):
        connection.execute("DELETE FROM sessions WHERE username = ?", (target_user["username"],))
        audit(
            actor=current_user["username"],
            action="USER_UNBLOCKED",
            target=target_user["username"],
            detail=(
                f"Removed {target_user['username']} from block [{category}, "
                f"safety_score={safety_score:.2f}]: {reason}"
            ),
            status="OK",
            connection=connection,
        )

    system_database.unblock_user(
        user_id,
        admin_username=current_user["username"],
        unblock_category=category,
        unblock_reason=reason,
        unblock_safety_score=safety_score,
        transaction_hook=unblock_user_and_audit,
    )
    trust_engine.trust_database.save_trust(
        target_user["username"], restored_trust, 0.0, datetime.now().astimezone().isoformat()
    )
    system_database.record_sandbox_activity(
        username=target_user["username"],
        event_type="ADMIN_UNBLOCKED",
        target_resource=None,
        detail=(
            f"Unblocked by {current_user['username']} [{category}, "
            f"safety_score={safety_score:.2f}]: {reason}"
        ),
        suspicious=False,
        severity="LOW",
    )
    return {
        "message": "User unblocked successfully",
        "user_id": user_id,
        "username": target_user["username"],
        "category": category,
        "safety_score": safety_score,
        "restored_trust": restored_trust,
    }


@app.post("/users/{user_id}/unsandbox")
def unsandbox_user_route(
    user_id: int,
    data: UnblockUserRequest | None = None,
    current_user: dict = Depends(require_recent_step_up),
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    if (target_user.get("containment_state") or "NORMAL") != "SANDBOXED":
        raise HTTPException(status_code=400, detail="User is not currently sandboxed.")

    if data is None:
        raise HTTPException(
            status_code=422,
            detail="A valid reason category and verification report (minimum 10 characters) are required.",
        )
    category = (data.category or "").strip()
    if category not in UNBLOCK_REASON_PROFILES:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid category. Choose one of: {', '.join(UNBLOCK_REASON_PROFILES.keys())}.",
        )
    reason = (data.reason or "").strip()
    if len(reason) < 10:
        raise HTTPException(
            status_code=422,
            detail="Please provide a valid verification report or justification (at least 10 characters).",
        )

    profile = UNBLOCK_REASON_PROFILES[category]
    safety_score = float(profile["safety_score"])
    restored_trust = float(profile["restored_trust"])

    def unsandbox_user_and_audit(connection):
        audit(
            actor=current_user["username"],
            action="USER_UNSANDBOXED",
            target=target_user["username"],
            detail=(
                f"Released {target_user['username']} from sandbox [{category}, "
                f"safety_score={safety_score:.2f}]: {reason}"
            ),
            status="OK",
            connection=connection,
        )

    system_database.unsandbox_user(
        user_id,
        admin_username=current_user["username"],
        unblock_category=category,
        unblock_reason=reason,
        unblock_safety_score=safety_score,
        transaction_hook=unsandbox_user_and_audit,
    )
    trust_engine.trust_database.save_trust(
        target_user["username"], restored_trust, 0.0, datetime.now().astimezone().isoformat()
    )
    system_database.record_sandbox_activity(
        username=target_user["username"],
        event_type="ADMIN_UNSANDBOXED",
        target_resource=None,
        detail=(
            f"Un-sandboxed by {current_user['username']} [{category}, "
            f"safety_score={safety_score:.2f}]: {reason}"
        ),
        suspicious=False,
        severity="LOW",
    )
    return {
        "message": "User released from sandbox successfully",
        "user_id": user_id,
        "username": target_user["username"],
        "containment_state": "NORMAL",
        "category": category,
        "safety_score": safety_score,
        "restored_trust": restored_trust,
    }


@app.post("/users/{user_id}/reset-password")
def reset_user_password_route(
    user_id: int,
    current_user: dict = Depends(require_recent_step_up)
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    from adcs.api.auth import hash_password
    temp_pw = secrets.token_urlsafe(24)
    pw_hash = hash_password(temp_pw)

    expires_at = (datetime.now().astimezone() + __import__("datetime").timedelta(hours=24)).isoformat()

    def reset_password_and_audit(connection):
        connection.execute("DELETE FROM sessions WHERE username = ?", (target_user["username"],))
        audit(
            actor=current_user["username"], action="PASSWORD_RESET",
            target=target_user["username"],
            detail=f"Admin reset password for user {target_user['username']}",
            status="OK", connection=connection,
        )

    system_database.update_user_security_fields(
        user_id,
        {
            "password_hash": pw_hash,
            "temporary_password_expires_at": expires_at,
            "must_change_password": 1,
        },
        transaction_hook=reset_password_and_audit,
    )
    return {
        "message": "Password reset successfully",
        "temporary_password": temp_pw
    }


@app.post("/users/{user_id}/reset-mfa")
def reset_user_mfa_route(
    user_id: int,
    current_user: dict = Depends(require_recent_step_up)
):
    target_user = system_database.get_user_by_id(user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")

    def reset_mfa_and_audit(connection):
        connection.execute("DELETE FROM sessions WHERE username = ?", (target_user["username"],))
        audit(
            actor=current_user["username"], action="MFA_RESET",
            target=target_user["username"],
            detail=f"Admin reset MFA for user {target_user['username']}",
            status="OK", connection=connection,
        )

    system_database.update_user_security_fields(
        user_id,
        {"mfa_secret_encrypted": None, "mfa_enabled": 1},
        transaction_hook=reset_mfa_and_audit,
    )
    return {"message": "MFA reset successfully"}


@app.delete("/users/{user_id}")
def deactivate_user(
    user_id: int,
    current_user: dict = Depends(require_recent_step_up)
):
    return disable_user_route(user_id, current_user)


# ============================================================
# PROTECTED FILES
# ============================================================

@app.get("/files")
def get_files(http_request: Request, current_user: dict = Depends(require_user)):
    if current_user.get("role") == "USER" and (current_user.get("containment_state") or "NORMAL") == "SANDBOXED":
        lures = sandbox_manager.list_trap_catalog()
        system_database.record_sandbox_activity(
            username=current_user["username"],
            event_type="SANDBOX_FILE_LISTING",
            target_resource="sandbox_catalog",
            detail="Sandboxed user listed controlled deception trap files.",
            suspicious=False,
            severity="MEDIUM",
            source_ip=http_request.client.host if http_request.client else None,
        )
        return {
            "count": len(lures),
            "files": lures,
            "controlled_environment": True,
            "suspicious_mode": True,
        }
    files = system_database.get_files() if current_user.get("role") == "ADMIN" else _list_user_files(current_user)
    if current_user.get("role") == "ADMIN":
        counts_by_file: dict[str, dict[str, int]] = {}
        try:
            for tr in trace_database.get_all_traces():
                fname = tr.get("original_filename") or ""
                mode = (tr.get("response_mode") or "").upper()
                bucket = counts_by_file.setdefault(fname, {"MODIFIED": 0, "DECOY": 0})
                if mode in bucket:
                    bucket[mode] += 1
        except Exception:
            counts_by_file = {}
        enriched = []
        for f in files:
            item = dict(f)
            c = counts_by_file.get(item["filename"], {"MODIFIED": 0, "DECOY": 0})
            item["modified_count"] = c["MODIFIED"]
            item["decoy_count"] = c["DECOY"]
            enriched.append(item)
        files = enriched
    pre_approved_files = [
        p["filename"]
        for p in system_database.list_file_pre_approvals(username=current_user["username"], status="ACTIVE")
    ]
    return {
        "count": len(files),
        "files": files,
        "suspicious_mode": _is_user_suspicious(current_user),
        "pre_approved_files": pre_approved_files,
    }


@app.get("/sandbox/status")
def get_sandbox_status(current_user: dict = Depends(require_user)):
    return {
        "username": current_user["username"],
        "containment_state": current_user.get("containment_state") or "NORMAL",
        "account_status": current_user.get("account_status") or "ACTIVE",
    }


@app.post("/sandbox/activity")
def report_sandbox_activity(
    data: SandboxActivityReport,
    http_request: Request,
    current_user: dict = Depends(require_user),
):
    client_ip = http_request.client.host if http_request.client else None
    is_sandboxed = (current_user.get("containment_state") or "NORMAL") == "SANDBOXED"
    should_block = bool(data.suspicious) or (is_sandboxed and data.severity.upper() == "HIGH")

    if should_block:
        reason = data.detail or f"Suspicious activity '{data.event_type}' detected in controlled environment."
        _trigger_sandbox_block(
            username=current_user["username"],
            reason=reason,
            target_resource=data.target_resource or "controlled_environment",
            source_ip=client_ip,
        )
        raise HTTPException(
            status_code=403,
            detail="Suspicious activity detected in controlled environment. Account has been blocked pending administrator review.",
        )

    event_id = system_database.record_sandbox_activity(
        username=current_user["username"],
        event_type=data.event_type,
        target_resource=data.target_resource,
        detail=data.detail,
        suspicious=False,
        severity=data.severity,
        source_ip=client_ip,
    )
    return {"status": "recorded", "id": event_id, "blocked": False}


@app.get("/sandbox/activity")
def list_sandbox_activity(
    username: str | None = None,
    limit: int = 100,
    current_user: dict = Depends(require_analyst),
):
    events = system_database.get_sandbox_activity(username=username, limit=limit)
    return {"count": len(events), "activity": events}


class FileUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)
    owner_department: str = Field(min_length=1, max_length=80)
    sensitivity: float = Field(ge=0.0, le=1.0)
    file_type: str = Field(min_length=1, max_length=20)
    access_scope: str = "ALL"
    status: str = "ENABLED"


@app.post("/files/upload")
def upload_protected_file(
    request: FileUploadRequest,
    current_user: dict = Depends(require_recent_step_up),
):
    if not request.access_scope.strip():
        raise HTTPException(status_code=422, detail="Resource access scope must be a non-empty explicit value.")
    if request.status not in {"ENABLED", "DISABLED"}:
        raise HTTPException(status_code=422, detail="Resource status must be ENABLED or DISABLED.")

    safe_name = Path(request.filename.strip()).name
    if not safe_name or safe_name in {".", ".."} or any(sep in request.filename for sep in ("/", "\\")):
        raise HTTPException(status_code=422, detail="Filename must be a plain filename without directory paths.")

    try:
        raw_bytes = base64.b64decode(request.content_base64, validate=True)
    except Exception:
        raise HTTPException(status_code=422, detail="Invalid base64 file content.")

    if len(raw_bytes) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 25 MB limit.")

    target_path = (interceptor.protected_folder / safe_name).resolve()
    if interceptor.protected_folder not in target_path.parents:
        raise HTTPException(status_code=403, detail="Invalid target path.")

    interceptor.protected_folder.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(raw_bytes)

    try:
        resource_id = system_database.add_file(
            safe_name,
            request.owner_department,
            request.sensitivity,
            request.file_type,
            request.access_scope,
            request.status,
            transaction_hook=lambda connection, created_id, res_id: audit(
                actor=current_user["username"],
                action="FILE_UPLOADED",
                target=safe_name,
                detail=f"Uploaded and registered protected file {safe_name} ({len(raw_bytes)} bytes)",
                status="OK",
                connection=connection,
            ),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="A protected file with that filename already exists.")

    return {
        "message": "Protected file uploaded and registered successfully",
        "filename": safe_name,
        "resource_id": resource_id,
        "bytes": len(raw_bytes),
    }


@app.post("/files")
def register_file(
    request: FileRegistrationRequest,
    current_user: dict = Depends(require_recent_step_up)
):
    if not request.access_scope.strip():
        raise HTTPException(status_code=422, detail="Resource access scope must be a non-empty explicit value.")
    if request.status not in {"ENABLED", "DISABLED"}:
        raise HTTPException(status_code=422, detail="Resource status must be ENABLED or DISABLED.")
    try:
        interceptor.validate_file(request.filename)
        system_database.add_file(
            request.filename,
            request.owner_department,
            request.sensitivity,
            request.file_type,
            request.access_scope,
            request.status,
            transaction_hook=lambda connection, created_id, resource_id: audit(
                actor=current_user["username"], action="FILE_REGISTERED",
                target=request.filename, detail=f"Registered file {request.filename}",
                status="OK", connection=connection,
            ),
        )
    except FileNotFoundError:
        raise HTTPException(status_code=422, detail="The selected file is not available in protected storage.")
    except PermissionError:
        raise HTTPException(status_code=422, detail="The selected file is outside protected storage.")
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="A resource with that name is already registered.")
    return {
        "message": "File registered successfully",
        "filename": request.filename
    }


@app.patch("/files/{file_id}")
def update_file(
    file_id: int,
    data: FileUpdateSchema,
    current_user: dict = Depends(require_recent_step_up)
):
    updates = data.model_dump(exclude_unset=True)
    if "access_scope" in updates and (
        not isinstance(updates["access_scope"], str) or not updates["access_scope"].strip()
    ):
        raise HTTPException(status_code=422, detail="Resource access scope must be a non-empty explicit value.")
    if "status" in updates and updates["status"] not in {"ENABLED", "DISABLED"}:
        raise HTTPException(status_code=422, detail="Resource status must be ENABLED or DISABLED.")
    if system_database.get_file_by_id(file_id) is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    system_database.update_file(
        file_id,
        updates,
        transaction_hook=lambda connection: audit(
            actor=current_user["username"], action="FILE_UPDATED",
            target=str(file_id), detail=f"Updated file ID {file_id}",
            status="OK", connection=connection,
        ),
    )
    return {"message": "File updated successfully", "file_id": file_id}


@app.get("/files/{file_id}/preview")
def preview_protected_file(
    file_id: int,
    current_user: dict = Depends(require_admin),
):
    resource = system_database.get_file_by_id(file_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    try:
        file_path = Path(interceptor.validate_file(resource["filename"]))
    except (FileNotFoundError, PermissionError) as exc:
        raise HTTPException(status_code=404, detail="Uploaded file not found on disk.") from exc

    raw = file_path.read_bytes()
    size_bytes = len(raw)
    ext = file_path.suffix.lstrip(".").lower()
    text_exts = {"txt", "csv", "json", "log", "md", "yaml", "yml", "env", "py", "sql", "xml", "html", "ini", "conf"}
    is_binary = ext not in text_exts
    text_preview = None
    if not is_binary:
        text_preview = raw[:65536].decode("utf-8", errors="replace")
        if len(raw) > 65536:
            text_preview += "\n\n… (preview truncated at 64 KB; download original for full file)"

    return {
        "file_id": file_id,
        "filename": resource["filename"],
        "file_type": resource["file_type"],
        "owner_department": resource["owner_department"],
        "sensitivity": resource["sensitivity"],
        "access_scope": resource["access_scope"],
        "size_bytes": size_bytes,
        "is_binary": is_binary,
        "text_preview": text_preview,
    }


@app.get("/files/{file_id}/download")
def download_protected_file_admin(
    file_id: int,
    current_user: dict = Depends(require_admin),
):
    resource = system_database.get_file_by_id(file_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    try:
        file_path = Path(interceptor.validate_file(resource["filename"]))
    except (FileNotFoundError, PermissionError) as exc:
        raise HTTPException(status_code=404, detail="Uploaded file not found on disk.") from exc

    return FileResponse(path=str(file_path), filename=file_path.name)


@app.get("/files/{file_id}/variants")
def list_file_variants_admin(
    file_id: int,
    current_user: dict = Depends(require_admin),
):
    resource = system_database.get_file_by_id(file_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    filename = resource["filename"]
    variants = []
    modified_count = 0
    decoy_count = 0
    for tr in trace_database.get_all_traces():
        if tr.get("original_filename") != filename:
            continue
        mode = (tr.get("response_mode") or "").upper()
        if mode == "MODIFIED":
            modified_count += 1
        elif mode == "DECOY":
            decoy_count += 1
        cache_key = tr.get("cache_key")
        cached_exists = False
        if cache_key:
            try:
                cached_exists = deception_engine.cached_decoy_path(cache_key).is_file()
            except Exception:
                cached_exists = False
        variants.append({
            "trace_id": tr.get("trace_id"),
            "username": tr.get("username"),
            "response_mode": mode,
            "generated_file": tr.get("generated_filename"),
            "timestamp": tr.get("created_at"),
            "status": tr.get("status") or "ACTIVE",
            "has_cached_artifact": cached_exists,
        })
    return {
        "file_id": file_id,
        "filename": filename,
        "modified_count": modified_count,
        "decoy_count": decoy_count,
        "variants": variants,
    }


@app.get("/files/{file_id}/variants/{trace_id}/preview")
def preview_file_variant_admin(
    file_id: int,
    trace_id: str,
    current_user: dict = Depends(require_admin),
):
    resource = system_database.get_file_by_id(file_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    tr = trace_database.find_trace(trace_id)
    if tr is None or tr.get("original_filename") != resource["filename"]:
        raise HTTPException(status_code=404, detail="Variant trace record not found.")

    mode = (tr.get("response_mode") or "MODIFIED").upper()
    cache_key = tr.get("cache_key")
    stored_on_disk = False
    raw = None
    ext = Path(resource["filename"]).suffix.lstrip(".").lower()

    if cache_key:
        try:
            cached_path = deception_engine.cached_decoy_path(cache_key)
            if cached_path.is_file():
                raw = cached_path.read_bytes()
                stored_on_disk = True
        except Exception:
            raw = None

    if raw is None:
        try:
            orig_path = Path(interceptor.validate_file(resource["filename"]))
            if mode == "DECOY":
                gen_path, _ = deception_engine.generate_decoy(str(orig_path))
            else:
                gen_path, _ = deception_engine.generate_modified_file(str(orig_path))
            try:
                raw = Path(gen_path).read_bytes()
            finally:
                Path(gen_path).unlink(missing_ok=True)
        except Exception as exc:
            raise HTTPException(status_code=404, detail="Original file unavailable for variant preview.") from exc

    text_exts = {"txt", "csv", "json", "log", "md", "yaml", "yml", "env", "py", "sql", "xml", "html", "ini", "conf"}
    is_binary = ext not in text_exts
    text_preview = None if is_binary else raw[:65536].decode("utf-8", errors="replace")
    return {
        "file_id": file_id,
        "filename": resource["filename"],
        "trace_id": trace_id,
        "response_mode": mode,
        "username": tr.get("username"),
        "timestamp": tr.get("created_at"),
        "stored_on_disk": stored_on_disk,
        "size_bytes": len(raw),
        "is_binary": is_binary,
        "text_preview": text_preview,
    }


@app.delete("/files/{file_id}")
def delete_file(
    file_id: int,
    current_user: dict = Depends(require_recent_step_up)
):
    resource = system_database.get_file_by_id(file_id)
    if resource is None:
        raise HTTPException(status_code=404, detail="Resource not found.")
    filename = resource["filename"]
    system_database.delete_file(
        file_id,
        transaction_hook=lambda connection: audit(
            actor=current_user["username"], action="FILE_DELETED",
            target=filename, detail=f"Deleted file '{filename}' (ID {file_id})",
            status="OK", connection=connection,
        ),
    )
    try:
        file_path = Path(interceptor.validate_file(filename))
        if file_path.is_file():
            file_path.unlink()
    except (FileNotFoundError, PermissionError, OSError):
        pass
    return {"message": "File deleted successfully", "file_id": file_id}


# ============================================================
# TRACES
# ============================================================

@app.get("/traces")
def get_traces(current_user: dict = Depends(require_analyst)):
    traces = trace_database.get_all_traces()
    for trace in traces:
        correlation = behavior_database.get_event_correlation_by_trace_id(trace["trace_id"])
        trace["request_id"] = correlation["request_id"] if correlation else None
    return {
        "count": len(traces),
        "traces": traces
    }


# ============================================================
# TRACE CHECK
# ============================================================

@app.post("/trace/check-file")
def check_trace_file(
    request: TraceFileCheckRequest,
    current_user: dict = Depends(require_analyst),
):
    import base64
    try:
        raw_bytes = base64.b64decode(request.content_base64, validate=True)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Invalid base64 file content.") from exc

    matching_traces = trace_database.find_traces_by_sha256(
        TraceDatabase.sha256_bytes(raw_bytes)
    )
    if matching_traces:
        detection = check_trace(
            TraceCheckRequest(
                content="\n".join(trace["trace_id"] for trace in matching_traces)
            ),
            current_user,
        )
        if detection["detected"]:
            detection["matched_by"] = "exact_file_sha256"
        return detection

    trace_ids = DeceptionEngine.extract_trace_ids_from_bytes(request.filename, raw_bytes)
    if not trace_ids:
        return {
            "detected": False,
            "message": "No registered file fingerprint or legacy trace marker detected.",
        }

    detection = check_trace(
        TraceCheckRequest(content="\n".join(trace_ids)),
        current_user,
    )
    if detection["detected"]:
        detection["matched_by"] = "legacy_embedded_trace"
    return detection


@app.post("/trace/check")
def check_trace(
    request: TraceCheckRequest,
    current_user: dict = Depends(require_analyst)
):

    results = trace_monitor.check_text(
        request.content
    )

    if len(results) == 0:
        return {
            "detected": False,
            "message": "No registered ADCS trace ID detected."
        }

    alerts = []

    for result in results:
        record = result["record"]

        prior_alert = alert_database.get_alert_by_trace_id(result["trace_id"])
        if record.get("status") == "DETECTED" and prior_alert:
            alerts.append({
                "alert_id": prior_alert["id"],
                "trace_id": prior_alert["trace_id"],
                "username": prior_alert["username"],
                "original_filename": prior_alert["original_filename"],
                "generated_filename": prior_alert["generated_filename"],
                "request_id": (behavior_database.get_event_correlation_by_trace_id(result["trace_id"]) or {}).get("request_id"),
                "severity": prior_alert["severity"],
                "status": prior_alert["status"],
                "duplicate": True
            })
            continue

        event_id = behavior_database.get_event_by_trace_id(
            result["trace_id"]
        )
        correlation = behavior_database.get_event_correlation_by_trace_id(result["trace_id"])
        connection = sqlite3.connect(system_database.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            # A concurrent checker may have completed this trace after the
            # initial read. Recheck under the write lock before creating rows.
            prior_alert_row = connection.execute(
                "SELECT id FROM security_alerts WHERE trace_id = ? ORDER BY id DESC LIMIT 1",
                (result["trace_id"],),
            ).fetchone()
            current_trace = connection.execute(
                "SELECT status FROM trace_records WHERE trace_id = ?",
                (result["trace_id"],),
            ).fetchone()
            if current_trace and current_trace[0] == "DETECTED" and prior_alert_row:
                connection.rollback()
                prior_alert = alert_database.get_alert_by_id(prior_alert_row[0])
                alerts.append({
                    "alert_id": prior_alert["id"],
                    "trace_id": prior_alert["trace_id"],
                    "request_id": correlation["request_id"] if correlation else None,
                    "username": prior_alert["username"],
                    "original_filename": prior_alert["original_filename"],
                    "generated_filename": prior_alert["generated_filename"],
                    "severity": prior_alert["severity"],
                    "status": prior_alert["status"],
                    "duplicate": True,
                })
                continue

            alert_id = alert_database.create_alert(
                alert_type="DECEPTION_TRACE_DETECTED",
                trace_id=result["trace_id"],
                username=record["username"],
                original_filename=record["original_filename"],
                generated_filename=record["generated_filename"],
                severity="HIGH",
                connection=connection,
            )
            trace_updated = trace_database.update_status(
                result["trace_id"], "DETECTED", connection=connection
            )
            if not trace_updated:
                raise ValueError("The registered trace could not be updated.")
            feedback_result = feedback_engine.process_feedback(
                username=record["username"],
                feedback_type="TRACE_DETECTED",
                event_id=event_id,
                trace_id=result["trace_id"],
                details="ADCS deception trace was detected.",
                connection=connection,
                transaction_hook=lambda conn, feedback_id: audit(
                    actor=current_user["username"],
                    action="TRACE_DETECTED",
                    target=result["trace_id"],
                    detail=(
                        f"Trace detected for request "
                        f"{correlation['request_id'] if correlation else 'unknown'}; "
                        f"event={event_id}; feedback={feedback_id}; alert={alert_id}."
                    ),
                    status="OK",
                    connection=conn,
                ),
            )
            connection.commit()
        except Exception as error:
            connection.rollback()
            if isinstance(error, ValueError):
                raise HTTPException(status_code=409, detail=str(error))
            raise
        finally:
            connection.close()

        alert = {
            "alert_id": alert_id,
            "trace_id": result["trace_id"],
            "request_id": correlation["request_id"] if correlation else None,
            "username": record["username"],
            "original_filename": record["original_filename"],
            "generated_filename": record["generated_filename"],
            "severity": "HIGH",
            "status": "OPEN",
            "trust_after_feedback": feedback_result["new_trust"]
        }

        alerts.append(alert)

    return {
        "detected": True,
        "alerts": alerts
    }


# ============================================================
# CANARY / HONEYTOKEN EXPLORER TRIGGERS
# ============================================================

class CanaryTriggerRequest(BaseModel):
    filename: str = "Confidential_Executive_Payroll.docx"
    source: str = "Windows File Explorer"
    username: str = "workstation_insider"
    trace_id: str | None = None


@app.post("/canary/trigger")
def trigger_canary_post(data: CanaryTriggerRequest):
    trace_id = data.trace_id or f"CANARY-{secrets.token_hex(4).upper()}"
    alert_id = alert_database.create_alert(
        alert_type="CANARY_HONEYTOKEN_ACCESSED",
        trace_id=trace_id,
        username=data.username,
        original_filename=data.filename,
        generated_filename="canary_decoy_open",
        severity="CRITICAL",
    )
    audit(
        actor=data.username,
        action="CANARY_HONEYTOKEN_TRIGGERED",
        target=data.filename,
        detail=f"Honeytoken decoy accessed via {data.source}; trace={trace_id}; alert={alert_id}",
        status="ALERT",
    )
    return {
        "status": "ALERT_TRIGGERED",
        "alert_id": alert_id,
        "trace_id": trace_id,
        "filename": data.filename,
        "message": f"Canary honeytoken '{data.filename}' access detected via {data.source}.",
    }


@app.get("/canary/trigger")
def trigger_canary_get(
    filename: str = "Confidential_Executive_Payroll.docx",
    source: str = "Windows File Explorer (Web Beacon)",
    username: str = "workstation_insider",
    trace_id: str | None = None,
):
    req = CanaryTriggerRequest(filename=filename, source=source, username=username, trace_id=trace_id)
    return trigger_canary_post(req)


# ============================================================
# ALERTS
# ============================================================

@app.get("/alerts")
def get_alerts(current_user: dict = Depends(require_analyst)):
    alerts = alert_database.get_alerts()
    for alert in alerts:
        correlation = behavior_database.get_event_correlation_by_trace_id(alert["trace_id"])
        alert["request_id"] = correlation["request_id"] if correlation else None
    return {
        "count": len(alerts),
        "alerts": alerts
    }


@app.get("/alerts/{alert_id}/history")
def get_alert_status_history(
    alert_id: int,
    current_user: dict = Depends(require_analyst),
):
    if alert_database.get_alert_by_id(alert_id) is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    integrity = verify_audit_chain()
    if not integrity.get("valid"):
        raise HTTPException(status_code=503, detail="Alert history is unavailable because audit integrity could not be verified.")
    history = system_database.get_alert_status_history(alert_id)
    return {
        "alert_id": alert_id,
        "count": len(history),
        "history": history,
        "integrity_verified": True,
    }


@app.patch("/alerts/{alert_id}")
def update_alert_status(
    alert_id: int,
    data: AlertStatusUpdateSchema,
    current_user: dict = Depends(require_analyst)
):
    if data.status not in {"OPEN", "INVESTIGATING", "RESOLVED", "DISMISSED"}:
        raise HTTPException(status_code=422, detail="Unsupported alert status.")
    alert = alert_database.update_alert_status(
        alert_id,
        data.status,
        transaction_hook=lambda connection, prior_status: audit(
            actor=current_user["username"],
            action="ALERT_STATUS_UPDATED",
            target=str(alert_id),
            detail=f"Alert status transition {prior_status} -> {data.status}",
            status="OK",
            connection=connection,
        ),
    )
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert


# ============================================================
# ACCESS EVENTS
# ============================================================

@app.get("/access-events")
def get_access_events(current_user: dict = Depends(require_user)):
    events = behavior_database.get_all_events()
    if current_user.get("role") == "USER":
        username = current_user.get("username")
        events = [
            {
                "id": event["id"],
                "request_id": event.get("request_id"),
                "filename": event["filename"],
                "timestamp": event["timestamp"],
                "status": "COMPLETED",
                "outcome": "Request completed",
            }
            for event in events
            if event.get("username") == username
        ]
    return {
        "count": len(events),
        "events": events
    }


# ============================================================
# TRUST
# ============================================================

@app.get("/trust")
def get_trust(current_user: dict = Depends(require_analyst)):
    trust_records = trust_database.get_all_trust()
    return {
        "count": len(trust_records),
        "trust": trust_records
    }


# ============================================================
# FEEDBACK
# ============================================================

@app.post("/feedback")
def submit_feedback(
    request: FeedbackRequest,
    current_user: dict = Depends(require_analyst)
):
    if request.feedback_type not in {"MANUAL_SUSPICIOUS", "MANUAL_NORMAL"}:
        raise HTTPException(status_code=400, detail="Analyst feedback must be an explicit manual assessment.")
    if request.event_id is None:
        raise HTTPException(status_code=422, detail="An access event is required for analyst feedback.")
    event = behavior_database.get_event_identity(request.event_id)
    if event is None or event["username"] != request.username:
        raise HTTPException(status_code=404, detail="Access event not found.")
    if request.trace_id and request.trace_id != event.get("trace_id"):
        raise HTTPException(status_code=400, detail="Trace reference does not match the access event.")
    try:
        result = feedback_engine.process_feedback(
            username=request.username,
            feedback_type=request.feedback_type,
            event_id=request.event_id,
            trace_id=request.trace_id,
            details=request.details,
            transaction_hook=lambda connection, feedback_id: audit(
                actor=current_user["username"],
                action="ANALYST_FEEDBACK_SUBMITTED",
                target=request.username,
                detail=(
                    f"Feedback record {feedback_id} ({request.feedback_type}) "
                    f"was submitted for event {request.event_id}."
                ),
                status="OK",
                connection=connection,
            ),
        )
        return {
            "message": "Feedback processed successfully",
            "feedback": result
        }
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/feedback")
def get_feedback(current_user: dict = Depends(require_analyst)):
    feedback = feedback_database.get_all_feedback()
    return {
        "count": len(feedback),
        "feedback": feedback
    }


# ============================================================
# SETTINGS
# ============================================================

@app.get("/settings")
def get_settings(current_user: dict = Depends(require_admin)):
    settings = system_database.get_settings()
    return {"settings": settings}


@app.patch("/settings")
def update_settings(
    data: SettingsUpdateSchema,
    current_user: dict = Depends(require_recent_step_up)
):
    allowed = {
        "risk_threshold_moderate",
        "risk_threshold_high",
        "suspicious_anomaly_threshold",
        "high_anomaly_threshold",
    }
    unknown = set(data.settings) - allowed
    if unknown:
        raise HTTPException(status_code=400, detail="Unsupported setting.")

    current = system_database.get_settings()
    try:
        values = {}
        for key in allowed:
            supplied = data.settings.get(key, current[key]["value"])
            values[key] = float(supplied.get("value") if isinstance(supplied, dict) else supplied)
    except (TypeError, ValueError, AttributeError):
        raise HTTPException(status_code=422, detail="Policy thresholds must be numeric.")
    if not (0.0 < values["risk_threshold_moderate"] < values["risk_threshold_high"] <= 1.0):
        raise HTTPException(status_code=422, detail="Risk thresholds must satisfy 0 < moderate < high <= 1.")
    if not (0.0 <= values["suspicious_anomaly_threshold"] < values["high_anomaly_threshold"] <= 1.0):
        raise HTTPException(status_code=422, detail="Anomaly thresholds must satisfy 0 <= suspicious < high <= 1.")
    settings = system_database.update_settings(
        data.settings,
        transaction_hook=lambda connection: audit(
            actor=current_user["username"],
            action="SETTINGS_UPDATED",
            target="system",
            detail="Updated policy thresholds: " + ", ".join(
                f"{key}={values[key]:.6f}" for key in sorted(data.settings)
            ),
            status="OK",
            connection=connection,
        ),
    )
    policy_engine.update_thresholds(values)
    return {"settings": settings}


# ============================================================
# AUDIT LOG
# ============================================================

@app.get("/audit-log")
def get_audit_log(
    limit: int = 100,
    offset: int = 0,
    current_user: dict = Depends(require_admin)
):
    result = system_database.get_audit_logs(limit=limit, offset=offset)
    result["integrity"] = verify_audit_chain()
    return result


# ============================================================
# STATISTICS
# ============================================================

@app.get("/stats")
def get_stats(current_user: dict = Depends(require_analyst)):
    users = system_database.get_users()
    files = system_database.get_files()
    events = behavior_database.get_all_events()
    alerts = alert_database.get_alerts()

    low_count = sum(1 for e in events if e.get("risk_level") == "LOW")
    medium_count = sum(1 for e in events if e.get("risk_level") == "MEDIUM")
    high_count = sum(1 for e in events if e.get("risk_level") == "HIGH")

    original_count = sum(1 for e in events if e.get("response_mode") == "ORIGINAL")
    modified_count = sum(1 for e in events if e.get("response_mode") == "MODIFIED")
    decoy_count = sum(1 for e in events if e.get("response_mode") == "DECOY")

    feedback_records = feedback_database.get_all_feedback()
    trace_feedback_count = sum(1 for f in feedback_records if f.get("feedback_type") == "TRACE_DETECTED")
    suspicious_feedback_count = sum(1 for f in feedback_records if f.get("feedback_type") == "MANUAL_SUSPICIOUS")

    return {
        "users": len(users),
        "files": len(files),
        "access_requests": len(events),
        "open_alerts": len(alerts),
        "risk": {
            "low": low_count,
            "medium": medium_count,
            "high": high_count
        },
        "responses": {
            "original": original_count,
            "modified": modified_count,
            "decoy": decoy_count
        },
        "feedback": {
            "trace_detected": trace_feedback_count,
            "manual_suspicious": suspicious_feedback_count
        }
    }


class SimulationRunRequest(BaseModel):
    scenario_id: str = "ALL"


def _load_approval_timeout_seconds() -> int:
    try:
        settings = system_database.get_settings()
        raw = settings.get("approval_timeout_seconds", {}).get("value", "120")
        val = int(float(raw))
        return max(10, min(3600, val))
    except Exception:
        return 120


def _compute_remaining_seconds(expires_at_iso: str) -> int:
    try:
        exp = datetime.fromisoformat(expires_at_iso.replace("Z", "+00:00"))
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return max(0, int((exp - now).total_seconds()))
    except Exception:
        return 0


def _serialize_file_request(row: dict, include_internal: bool = False) -> dict:
    payload = {
        "request_uuid": row["request_uuid"],
        "username": row["username"],
        "user_department": row["user_department"],
        "filename": row["filename"],
        "file_department": row["file_department"],
        "cross_department": row["cross_department"],
        "status": row["status"],
        "approval_timeout_seconds": row["approval_timeout_seconds"],
        "created_at": row["created_at"],
        "expires_at": row["expires_at"],
        "remaining_seconds": _compute_remaining_seconds(row["expires_at"]) if row["status"] == "PENDING_ADMIN" else 0,
        "resolved_at": row["resolved_at"],
        "resolved_by": row["resolved_by"],
        "admin_note": row["admin_note"],
        "downloaded": row["downloaded"],
    }
    if include_internal:
        payload.update({
            "risk_score": row["risk_score"],
            "effective_risk": row["effective_risk"],
            "trust_score": row["trust_score"],
            "response_mode": row["response_mode"],
            "trace_id": row["trace_id"],
        })
    return payload


def _resolve_file_request_if_expired(row: dict) -> dict:
    if row["status"] != "PENDING_ADMIN":
        return row
    if _compute_remaining_seconds(row["expires_at"]) > 0:
        return row

    username = row["username"]
    filename = row["filename"]
    resource = system_database.get_file_by_filename(filename)
    file_path = Path(interceptor.validate_file(filename)) if resource else None

    effective_risk = float(row["effective_risk"] or 0.0)
    risk_score = float(row["risk_score"] or 0.0)
    trust_score = float(row["trust_score"] or 0.8)
    cross_dept = bool(row["cross_department"])

    thresholds = _load_decision_thresholds()
    moderate_thresh = float(thresholds.get("risk_threshold_moderate", 0.40))

    if cross_dept:
        prior_modified = system_database.count_user_modified_requests(
            username, cross_department_only=True
        )
        response_mode = "MODIFIED" if prior_modified < 2 else "DECOY"
    else:
        # Same-department user: evaluate behavior via location, number of requests,
        # time outside usual local working hours, new machine, and previous trust/risk scores.
        from adcs.api.auth import get_user_by_username
        user_record = get_user_by_username(username) or {}
        registered_location = user_record.get("location")
        timezone_name = timezone_provider.resolve(registered_location)
        try:
            features = feature_engine.calculate_features(
                username,
                row["device"] or "Web Browser (ADCS Frontend)",
                filename,
                request_location=registered_location,
                expected_location=registered_location,
                timezone_name=timezone_name,
                registered_sensitivity=resource["sensitivity"] if resource else 0.5,
            )
            policy_out = policy_engine.evaluate(features, effective_risk, trust_score, thresholds)
            response_mode = policy_out["response_mode"]
        except Exception:
            if effective_risk >= float(thresholds.get("risk_threshold_high", 0.70)):
                response_mode = "DECOY"
            elif effective_risk >= moderate_thresh:
                response_mode = "MODIFIED"
            else:
                response_mode = "ORIGINAL"

        if (
            response_mode == "DECOY"
            and (user_record.get("containment_state") or "NORMAL") != "SANDBOXED"
        ):
            obs_count = system_database.get_decoy_observation_count(username)
            if obs_count < 2:
                response_mode = "MODIFIED"
                system_database.increment_decoy_observation_count(username)
            else:
                system_database.set_user_sandboxed(username)

    trace_id = None
    generated_path = None
    generated_sha256 = None
    decoy_cache_key = None
    stable_decoy_path = None
    if file_path is not None and file_path.is_file():
        if response_mode == "MODIFIED":
            out_path, trace_id = deception_engine.generate_modified_file(str(file_path))
            generated_path = str(out_path)
        elif response_mode == "DECOY":
            (
                out_path,
                trace_id,
                generated_sha256,
                decoy_cache_key,
                stable_decoy_path,
                cache_hit,
            ) = _prepare_user_decoy(file_path, username)
            cache_connection = sqlite3.connect(system_database.database_path)
            try:
                cache_connection.execute("BEGIN IMMEDIATE")
                cached = trace_database.find_cached_decoy(
                    decoy_cache_key,
                    connection=cache_connection,
                )
                if cached is not None:
                    _validate_cached_decoy(stable_decoy_path, cached)
                    trace_id = cached["trace_id"]
                    generated_sha256 = cached["generated_sha256"]
                else:
                    if cache_hit:
                        raise HTTPException(
                            status_code=503,
                            detail="The previously issued decoy record is unavailable.",
                        )
                    deception_engine.persist_cached_decoy(out_path, stable_decoy_path)
                    trace_database.save_trace(
                        trace_id,
                        username,
                        filename,
                        filename,
                        response_mode,
                        connection=cache_connection,
                        generated_sha256=generated_sha256,
                        cache_key=decoy_cache_key,
                    )
                cache_connection.commit()
            except Exception:
                cache_connection.rollback()
                raise
            finally:
                cache_connection.close()
            out_path.unlink(missing_ok=True)
            generated_path = str(stable_decoy_path)
            system_database.set_user_sandboxed(username)
        else:
            generated_path = str(file_path)

    if trace_id and response_mode == "MODIFIED":
        trace_database.save_trace(
            trace_id,
            username,
            filename,
            Path(generated_path).name if generated_path else filename,
            response_mode,
            generated_sha256=trace_database.sha256_file(generated_path),
        )
    if trace_id:
        if response_mode in {"MODIFIED", "DECOY"}:
            alert_database.create_alert(
                alert_type="CROSS_DEPT_TIMEOUT_DECEPTION" if cross_dept else f"TIMEOUT_{response_mode}_ISSUED",
                trace_id=trace_id,
                username=username,
                original_filename=filename,
                generated_filename=Path(generated_path).name if generated_path else filename,
                severity="HIGH" if response_mode == "DECOY" or cross_dept else "MEDIUM",
            )

    behavior_database.save_event(
        AccessEvent(
            username=username,
            device=row["device"] or "Web Browser",
            filename=filename,
            timestamp=datetime.now(timezone.utc),
            risk_score=risk_score,
            risk_level="HIGH" if effective_risk >= 0.7 else "MEDIUM" if effective_risk >= 0.4 else "LOW",
            trust_value=trust_score,
            effective_risk=effective_risk,
            baseline_decision=response_mode,
            policy_name="CROSS_DEPT_TIMEOUT_POLICY" if cross_dept else "TIMED_APPROVAL_POLICY",
            policy_reason="Resolved automatically after admin approval timer expired",
            response_mode=response_mode,
            trace_id=trace_id,
            request_id=row["request_uuid"],
            feature_snapshot={"cross_department": cross_dept},
        )
    )
    audit(
        actor="ADCS_TIMEOUT_ENGINE",
        action="FILE_REQUEST_TIMEOUT_RESOLVED",
        target=filename,
        detail=f"Request {row['request_uuid']} for {username} timed out -> {response_mode} (cross_dept={cross_dept})",
        status="OK",
    )

    updated = system_database.resolve_file_access_request(
        row["request_uuid"],
        status="TIMED_OUT_RESOLVED",
        resolved_by="ADCS_TIMEOUT_ENGINE",
        response_mode=response_mode,
        admin_note="Admin unavailable within approval window; resolved automatically by ADCS.",
        trace_id=trace_id,
        generated_path=generated_path,
    )
    return updated or row


@app.post("/file-requests")
def create_timed_file_request(
    request: TimedFileAccessCreateRequest,
    http_request: Request,
    current_user: dict = Depends(require_user),
):
    username = current_user["username"]
    account_status = (current_user.get("account_status") or "ACTIVE").upper()
    if account_status == "BLOCKED":
        raise HTTPException(
            status_code=403,
            detail="Account is blocked due to suspicious activity. Contact an administrator to unblock.",
        )

    resource = system_database.get_file_by_filename(request.filename)
    if not resource:
        raise HTTPException(status_code=404, detail="Protected file not found.")

    try:
        file_path = Path(interceptor.validate_file(request.filename))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Protected file is missing on disk.") from exc

    is_enabled = (resource.get("status") or "").strip().upper() == "ENABLED"
    active_pre_approval = (
        system_database.get_active_pre_approval(username, request.filename)
        if is_enabled
        else None
    )

    # Static sensitivity & scope checks (bypassed only when explicit active admin pre-approval exists)
    if not current_user.get("role") == "ADMIN" and active_pre_approval is None:
        ceiling = float(current_user.get("sensitivity_ceiling") if current_user.get("sensitivity_ceiling") is not None else 1.0)
        if float(resource["sensitivity"]) > ceiling:
            audit(username, "FILE_ACCESS_DENIED", request.filename, "Sensitivity exceeds user ceiling", "DENIED")
            raise HTTPException(status_code=403, detail="Access denied: file sensitivity exceeds your clearance.")
        if not _scope_matches(resource.get("access_scope"), current_user, resource):
            audit(username, "FILE_ACCESS_DENIED", request.filename, "Scope restriction denied request", "DENIED")
            raise HTTPException(status_code=403, detail="Access denied by resource scope policy.")

    user_dept = (current_user.get("department") or "General").strip()
    file_dept = (resource.get("owner_department") or "General").strip()
    cross_department = user_dept.casefold() != file_dept.casefold()

    # Evaluate internal Trust & Risk while timer starts
    trust_value, monitoring_profile = _load_trust_context(username)
    request_location = location_provider.resolve(
        http_request.client.host if http_request.client else None,
        http_request.headers.get("x-forwarded-for"),
    )
    registered_location = current_user.get("location")
    timezone_name = timezone_provider.resolve(request_location) or timezone_provider.resolve(registered_location)

    try:
        features = feature_engine.calculate_features(
            username,
            request.device,
            request.filename,
            request_location=request_location,
            expected_location=registered_location,
            timezone_name=timezone_name,
            monitoring_refresh_interval=monitoring_profile["model_refresh_after_new_events"],
            registered_sensitivity=resource["sensitivity"],
        )
        risk_score = float(risk_engine.calculate_risk(features))
    except Exception:
        risk_score = float(resource["sensitivity"]) * 0.7

    effective_risk = float(trust_engine.apply_trust(risk_score, trust_value))
    unblock_safety_score = system_database.get_unblock_safety_score(username)
    if unblock_safety_score is not None:
        effective_risk = min(1.0, round(effective_risk * (1.0 + (1.0 - unblock_safety_score) * 0.4), 4))

    # Cross-department requests always have HIGH risk score
    if cross_department:
        risk_score = max(risk_score, 0.88)
        effective_risk = max(effective_risk, 0.85)

    timeout_seconds = _load_approval_timeout_seconds()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=timeout_seconds)
    request_uuid = f"REQ-{secrets.token_hex(8).upper()}"

    row = system_database.create_file_access_request(
        request_uuid=request_uuid,
        username=username,
        user_department=user_dept,
        filename=request.filename,
        file_department=file_dept,
        cross_department=cross_department,
        device=request.device,
        approval_timeout_seconds=timeout_seconds,
        created_at=now.isoformat(),
        expires_at=expires_at.isoformat(),
        risk_score=round(risk_score, 4),
        effective_risk=round(effective_risk, 4),
        trust_score=round(trust_value, 4),
    )

    if active_pre_approval is not None:
        system_database.consume_file_pre_approval(active_pre_approval["pre_approval_uuid"])
        resolved_row = system_database.resolve_file_access_request(
            request_uuid,
            status="APPROVED",
            resolved_by=active_pre_approval["approved_by"],
            response_mode="ORIGINAL",
            admin_note=active_pre_approval.get("note") or "One-time pre-approval by administrator",
            generated_path=str(file_path),
        )
        audit(
            actor=username,
            action="FILE_PRE_APPROVAL_USED",
            target=request.filename,
            detail=f"Consumed pre-approval {active_pre_approval['pre_approval_uuid']} for request {request_uuid}",
            status="OK",
        )
        return _serialize_file_request(resolved_row or row, include_internal=current_user.get("role") == "ADMIN")

    audit(
        actor=username,
        action="FILE_ACCESS_REQUESTED",
        target=request.filename,
        detail=f"Pending admin approval ({timeout_seconds}s); cross_dept={cross_department}",
        status="PENDING",
    )
    return _serialize_file_request(row, include_internal=current_user.get("role") == "ADMIN")


class FilePreApprovalCreateRequest(BaseModel):
    username: str
    filename: str
    note: str | None = None


@app.get("/file-pre-approvals")
def list_file_pre_approvals_admin(current_user: dict = Depends(require_admin)):
    items = system_database.list_file_pre_approvals()
    return {"count": len(items), "pre_approvals": items}


@app.post("/file-pre-approvals")
def create_file_pre_approval_admin(
    data: FilePreApprovalCreateRequest,
    current_user: dict = Depends(require_admin),
):
    from adcs.api.auth import get_user_by_username
    target_user = get_user_by_username(data.username.strip())
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found.")
    resource = system_database.get_file_by_filename(data.filename.strip())
    if not resource:
        raise HTTPException(status_code=404, detail="Protected file not found.")

    pre_uuid = f"PRE-{secrets.token_hex(6).upper()}"
    created = system_database.create_file_pre_approval(
        pre_approval_uuid=pre_uuid,
        username=target_user["username"],
        filename=resource["filename"],
        approved_by=current_user["username"],
        note=(data.note or "").strip() or None,
    )
    audit(
        actor=current_user["username"],
        action="FILE_PRE_APPROVAL_CREATED",
        target=resource["filename"],
        detail=f"Pre-approved 1-time access for {target_user['username']} ({pre_uuid})",
        status="OK",
    )
    return created


@app.post("/file-pre-approvals/{pre_approval_uuid}/revoke")
def revoke_file_pre_approval_admin(
    pre_approval_uuid: str,
    current_user: dict = Depends(require_admin),
):
    ok = system_database.revoke_file_pre_approval(pre_approval_uuid)
    if not ok:
        raise HTTPException(status_code=404, detail="Active pre-approval not found.")
    audit(
        actor=current_user["username"],
        action="FILE_PRE_APPROVAL_REVOKED",
        target=pre_approval_uuid,
        detail=f"Revoked pre-approval {pre_approval_uuid}",
        status="OK",
    )
    return {"message": "Pre-approval revoked", "pre_approval_uuid": pre_approval_uuid}


@app.get("/file-requests/mine")
def list_my_file_requests(current_user: dict = Depends(require_user)):
    rows = system_database.list_user_file_access_requests(current_user["username"])
    resolved = [_resolve_file_request_if_expired(r) for r in rows]
    is_admin = current_user.get("role") == "ADMIN"
    return {
        "count": len(resolved),
        "requests": [_serialize_file_request(r, include_internal=is_admin) for r in resolved],
    }


@app.get("/file-requests/pending")
def list_pending_file_requests(current_user: dict = Depends(require_admin)):
    rows = system_database.list_pending_file_access_requests()
    still_pending = []
    for r in rows:
        updated = _resolve_file_request_if_expired(r)
        if updated["status"] == "PENDING_ADMIN":
            still_pending.append(_serialize_file_request(updated, include_internal=True))
    return {"count": len(still_pending), "requests": still_pending}


@app.get("/file-requests/{request_uuid}")
def get_file_request_status(request_uuid: str, current_user: dict = Depends(require_user)):
    row = system_database.get_file_access_request(request_uuid)
    if not row:
        raise HTTPException(status_code=404, detail="Access request not found.")
    if current_user.get("role") != "ADMIN" and row["username"] != current_user["username"]:
        raise HTTPException(status_code=403, detail="Not authorized to view this request.")
    row = _resolve_file_request_if_expired(row)
    return _serialize_file_request(row, include_internal=current_user.get("role") == "ADMIN")


@app.post("/file-requests/{request_uuid}/approve")
def approve_file_request(
    request_uuid: str,
    body: FileRequestDecisionBody | None = None,
    current_user: dict = Depends(require_admin),
):
    row = system_database.get_file_access_request(request_uuid)
    if not row:
        raise HTTPException(status_code=404, detail="Access request not found.")
    row = _resolve_file_request_if_expired(row)
    if row["status"] != "PENDING_ADMIN":
        raise HTTPException(status_code=409, detail=f"Request is already {row['status']}.")

    file_path = Path(interceptor.validate_file(row["filename"]))
    updated = system_database.resolve_file_access_request(
        request_uuid,
        status="APPROVED",
        resolved_by=current_user["username"],
        response_mode="ORIGINAL",
        admin_note=(body.note.strip() if body and body.note else "Approved by administrator"),
        generated_path=str(file_path),
    )
    audit(
        actor=current_user["username"],
        action="FILE_REQUEST_APPROVED",
        target=row["filename"],
        detail=f"Approved request {request_uuid} for {row['username']}",
        status="OK",
    )
    return _serialize_file_request(updated, include_internal=True)


@app.post("/file-requests/{request_uuid}/deny")
def deny_file_request(
    request_uuid: str,
    body: FileRequestDecisionBody | None = None,
    current_user: dict = Depends(require_admin),
):
    row = system_database.get_file_access_request(request_uuid)
    if not row:
        raise HTTPException(status_code=404, detail="Access request not found.")
    row = _resolve_file_request_if_expired(row)
    if row["status"] != "PENDING_ADMIN":
        raise HTTPException(status_code=409, detail=f"Request is already {row['status']}.")

    note = (body.note.strip() if body and body.note else "Denied by administrator")
    updated = system_database.resolve_file_access_request(
        request_uuid,
        status="DENIED",
        resolved_by=current_user["username"],
        response_mode="DENIED",
        admin_note=note,
    )
    audit(
        actor=current_user["username"],
        action="FILE_REQUEST_DENIED",
        target=row["filename"],
        detail=f"Denied request {request_uuid} for {row['username']}: {note}",
        status="DENIED",
    )
    return _serialize_file_request(updated, include_internal=True)


@app.get("/file-requests/{request_uuid}/download")
def download_resolved_file_request(
    request_uuid: str,
    current_user: dict = Depends(require_user),
):
    row = system_database.get_file_access_request(request_uuid)
    if not row:
        raise HTTPException(status_code=404, detail="Access request not found.")
    if current_user.get("role") != "ADMIN" and row["username"] != current_user["username"]:
        raise HTTPException(status_code=403, detail="Not authorized to download this request.")

    row = _resolve_file_request_if_expired(row)
    if row["status"] == "PENDING_ADMIN":
        raise HTTPException(status_code=409, detail="Request is awaiting administrator approval.")
    if row["status"] == "DENIED":
        raise HTTPException(status_code=403, detail="Access request was denied by an administrator.")

    target_path = Path(row["generated_path"]) if row.get("generated_path") else Path(interceptor.validate_file(row["filename"]))
    if not target_path.is_file():
        raise HTTPException(status_code=404, detail="Resolved file artifact is no longer available.")

    system_database.mark_file_access_request_downloaded(request_uuid)
    return FileResponse(path=str(target_path), filename=row["filename"])


_MAP_TILE_CACHE: dict[tuple[int, int, int], tuple[bytes, str]] = {}


@app.get("/map-tiles/{z}/{x}/{y}.png", include_in_schema=False)
def proxy_osm_tile(z: int, x: int, y: int):
    """Same-origin OpenStreetMap tile proxy with in-memory cache (no API key needed)."""
    import urllib.request

    if not (0 <= z <= 19 and 0 <= x < (1 << z) and 0 <= y < (1 << z)):
        raise HTTPException(status_code=400, detail="Invalid tile coordinates.")

    cache_key = (z, x, y)
    cached = _MAP_TILE_CACHE.get(cache_key)
    if cached is not None:
        return Response(
            content=cached[0],
            media_type=cached[1],
            headers={"Cache-Control": "public, max-age=86400"},
        )

    urls = (
        f"https://tile.openstreetmap.org/{z}/{x}/{y}.png",
        f"https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
    )
    for idx, tile_url in enumerate(urls):
        try:
            req = urllib.request.Request(
                tile_url,
                headers={"User-Agent": "ADCS-Security-Monitor/1.0 (+https://adcs-app-production.up.railway.app)"},
            )
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                data = resp.read()
                media = resp.headers.get("Content-Type", "image/png" if idx == 0 else "image/jpeg")
                if len(_MAP_TILE_CACHE) >= 512:
                    _MAP_TILE_CACHE.clear()
                _MAP_TILE_CACHE[cache_key] = (data, media)
                return Response(
                    content=data,
                    media_type=media,
                    headers={"Cache-Control": "public, max-age=86400"},
                )
        except Exception:
            continue
    raise HTTPException(status_code=502, detail="Map tile temporarily unavailable.")


@app.post("/simulation/run")
def run_simulation_route(
    data: SimulationRunRequest | None = None,
    current_user: dict = Depends(require_analyst),
):
    scenario_id = (data.scenario_id if data else "ALL") or "ALL"
    try:
        return run_live_simulation(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# ============================================================
# /api PREFIX NORMALIZATION & OPTIONAL SPA HOSTING (FLY.IO)
# ============================================================

@app.middleware("http")
async def strip_api_prefix_middleware(request: Request, call_next):
    path = request.scope.get("path", "")
    if path == "/api":
        request.scope["path"] = "/"
    elif path.startswith("/api/"):
        request.scope["path"] = path[4:]
    return await call_next(request)


if os.environ.get("ADCS_SERVE_FRONTEND", "").strip().lower() == "true":
    _frontend_dist = Path(
        os.environ.get(
            "ADCS_FRONTEND_DIST",
            str(Path(__file__).resolve().parents[3] / "frontend" / "dist"),
        )
    ).resolve()
    if (_frontend_dist / "index.html").is_file():
        if (_frontend_dist / "assets").is_dir():
            app.mount(
                "/assets",
                StaticFiles(directory=str(_frontend_dist / "assets")),
                name="frontend-assets",
            )

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa_fallback(full_path: str):
            candidate = (_frontend_dist / full_path).resolve()
            if (
                full_path
                and _frontend_dist in candidate.parents
                and candidate.is_file()
            ):
                return FileResponse(candidate)
            return FileResponse(_frontend_dist / "index.html")
