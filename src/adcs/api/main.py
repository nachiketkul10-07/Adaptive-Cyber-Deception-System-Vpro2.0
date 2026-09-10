from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from datetime import datetime


from adcs.interceptor.file_interceptor import FileInterceptor
from adcs.risk.risk_engine import RiskEngine
from adcs.models.access_event import AccessEvent
from adcs.storage.behavior_database import BehaviorDatabase
from adcs.risk.feature_engine import FeatureEngine
from adcs.decision.decision_engine import DecisionEngine
from adcs.deception.deception_engine import DeceptionEngine
from adcs.feedback.trace_database import TraceDatabase
from adcs.feedback.trace_monitor import TraceMonitor
from adcs.feedback.alert_database import AlertDatabase
from adcs.storage.system_database import SystemDatabase
from adcs.trust.trust_database import TrustDatabase
from adcs.trust.trust_engine import TrustEngine


class FileAccessRequest(BaseModel):

    filename: str
    username: str
    device: str


class TraceCheckRequest(BaseModel):

    content: str


class UserRequest(BaseModel):

    username: str
    role: str
    department: str
    device: str
    location: str


class FileRegistrationRequest(BaseModel):

    filename: str
    owner_department: str
    sensitivity: float
    file_type: str


app = FastAPI(
    title="Adaptive Cyber Deception System Using AI",
    version="0.1.0"
)


# ============================================================
# SYSTEM COMPONENTS
# ============================================================

interceptor = FileInterceptor()

risk_engine = RiskEngine()

behavior_database = BehaviorDatabase()

feature_engine = FeatureEngine(
    behavior_database
)

decision_engine = DecisionEngine()

deception_engine = DeceptionEngine()

trace_database = TraceDatabase()

trace_monitor = TraceMonitor(
    trace_database
)

alert_database = AlertDatabase()

system_database = SystemDatabase()

trust_database = TrustDatabase()

trust_engine = TrustEngine(
    trust_database
)


# ============================================================
# HEALTH CHECK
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
def access_file(request: FileAccessRequest):

    try:

        # ----------------------------------------------------
        # 1. INTERCEPT FILE REQUEST
        # ----------------------------------------------------

        access_request = interceptor.intercept(
            request.filename,
            request.username,
            request.device
        )


        # ----------------------------------------------------
        # 2. CALCULATE BEHAVIORAL FEATURES
        # ----------------------------------------------------

        features = feature_engine.calculate_features(
            request.username,
            request.device,
            request.filename
        )


        print()
        print("======================================")
        print("BEHAVIORAL FEATURES")
        print("======================================")

        print(
            "Time Deviation       :",
            features["time_deviation"]
        )

        print(
            "Device Consistency   :",
            features["device_consistency"]
        )

        print(
            "Access Frequency     :",
            features["access_frequency"]
        )

        print(
            "File Sensitivity     :",
            features["file_sensitivity"]
        )

        print(
            "Location Consistency :",
            features["location_consistency"]
        )

        print(
            "Anomaly Score        :",
            features["anomaly_score"]
        )

        print("======================================")


        # ----------------------------------------------------
        # 3. CALCULATE RAW RISK
        # ----------------------------------------------------

        risk_score = risk_engine.calculate_risk(
            features
        )


        # ----------------------------------------------------
        # 4. GET USER TRUST
        # ----------------------------------------------------

        trust_value = trust_engine.get_trust(
            request.username
        )


        # ----------------------------------------------------
        # 5. APPLY TRUST TO RISK
        # ----------------------------------------------------

        effective_risk = trust_engine.apply_trust(
            risk_score,
            trust_value
        )


        # ----------------------------------------------------
        # 6. DETERMINE RISK LEVEL
        # ----------------------------------------------------

        risk_level = risk_engine.get_risk_level(
            effective_risk
        )


        # ----------------------------------------------------
        # 7. DETERMINE RESPONSE
        # ----------------------------------------------------

        response_mode = decision_engine.decide(
            effective_risk
        )


        # ----------------------------------------------------
        # 8. SAVE ACCESS EVENT
        # ----------------------------------------------------

        event = AccessEvent(
            username=request.username,
            device=request.device,
            filename=request.filename,
            timestamp=datetime.now(),
            risk_score=risk_score,
            risk_level=risk_level
        )

        behavior_database.save_event(
            event
        )


        # ----------------------------------------------------
        # 9. UPDATE USER TRUST
        # ----------------------------------------------------

        new_trust = trust_engine.update_trust(
            request.username,
            risk_score
        )


        # ----------------------------------------------------
        # 10. PRINT RISK EVALUATION
        # ----------------------------------------------------

        print()
        print("======================================")
        print("RISK EVALUATION")
        print("======================================")

        print(
            "User          :",
            request.username
        )

        print(
            "File          :",
            request.filename
        )

        print(
            "Raw Risk      :",
            risk_score
        )

        print(
            "Trust Value   :",
            trust_value
        )

        print(
            "Effective Risk:",
            effective_risk
        )

        print(
            "Risk Level    :",
            risk_level
        )

        print(
            "Response Mode :",
            response_mode
        )

        print(
            "New Trust     :",
            new_trust
        )

        print("======================================")


        # ----------------------------------------------------
        # 11. VALIDATE FILE
        # ----------------------------------------------------

        file_path = interceptor.validate_file(
            request.filename
        )


        # ====================================================
        # ORIGINAL RESPONSE
        # ====================================================

        if response_mode == "ORIGINAL":

            return FileResponse(
                path=file_path,
                filename=file_path.name,
                headers={
                    "X-ADCS-Risk-Score": str(
                        risk_score
                    ),
                    "X-ADCS-Effective-Risk": str(
                        effective_risk
                    ),
                    "X-ADCS-Trust": str(
                        new_trust
                    ),
                    "X-ADCS-Risk-Level": risk_level,
                    "X-ADCS-Response-Mode": response_mode
                }
            )


        # ====================================================
        # MODIFIED RESPONSE
        # ====================================================

        if response_mode == "MODIFIED":

            modified_path, trace_id = (
                deception_engine.generate_modified_file(
                    file_path
                )
            )


            trace_database.save_trace(
                trace_id,
                request.username,
                file_path.name,
                modified_path.name,
                response_mode
            )


            return FileResponse(
                path=modified_path,
                filename=modified_path.name,
                headers={
                    "X-ADCS-Risk-Score": str(
                        risk_score
                    ),
                    "X-ADCS-Effective-Risk": str(
                        effective_risk
                    ),
                    "X-ADCS-Trust": str(
                        new_trust
                    ),
                    "X-ADCS-Risk-Level": risk_level,
                    "X-ADCS-Response-Mode": response_mode,
                    "X-ADCS-Trace-ID": trace_id
                }
            )


        # ====================================================
        # DECOY RESPONSE
        # ====================================================

        if response_mode == "DECOY":

            decoy_path, trace_id = (
                deception_engine.generate_decoy(
                    file_path
                )
            )


            trace_database.save_trace(
                trace_id,
                request.username,
                file_path.name,
                decoy_path.name,
                response_mode
            )


            return FileResponse(
                path=decoy_path,
                filename=decoy_path.name,
                headers={
                    "X-ADCS-Risk-Score": str(
                        risk_score
                    ),
                    "X-ADCS-Effective-Risk": str(
                        effective_risk
                    ),
                    "X-ADCS-Trust": str(
                        new_trust
                    ),
                    "X-ADCS-Risk-Level": risk_level,
                    "X-ADCS-Response-Mode": response_mode,
                    "X-ADCS-Trace-ID": trace_id
                }
            )


        # ----------------------------------------------------
        # UNKNOWN RESPONSE
        # ----------------------------------------------------

        raise HTTPException(
            status_code=500,
            detail="Unknown response mode."
        )


    except FileNotFoundError as error:

        raise HTTPException(
            status_code=404,
            detail=str(error)
        )


    except PermissionError as error:

        raise HTTPException(
            status_code=403,
            detail=str(error)
        )


# ============================================================
# USERS
# ============================================================

@app.get("/users")
def get_users():

    users = system_database.get_users()

    return {
        "count": len(users),
        "users": users
    }


@app.post("/users")
def create_user(
    request: UserRequest
):

    system_database.add_user(
        request.username,
        request.role,
        request.department,
        request.device,
        request.location
    )

    return {
        "message": "User created successfully",
        "username": request.username
    }


# ============================================================
# PROTECTED FILES
# ============================================================

@app.get("/files")
def get_files():

    files = system_database.get_files()

    return {
        "count": len(files),
        "files": files
    }


@app.post("/files")
def register_file(
    request: FileRegistrationRequest
):

    system_database.add_file(
        request.filename,
        request.owner_department,
        request.sensitivity,
        request.file_type
    )

    return {
        "message": "File registered successfully",
        "filename": request.filename
    }


# ============================================================
# TRACE DETECTION
# ============================================================

@app.post("/trace/check")
def check_trace(
    request: TraceCheckRequest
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


    print()
    print("======================================")
    print("!!! DECEPTION TRACE DETECTED !!!")
    print("======================================")


    for result in results:

        record = result["record"]


        # ----------------------------------------------------
        # CREATE SECURITY ALERT
        # ----------------------------------------------------

        alert_id = alert_database.create_alert(
            alert_type="DECEPTION_TRACE_DETECTED",
            trace_id=result["trace_id"],
            username=record["username"],
            original_filename=record["original_filename"],
            generated_filename=record["generated_filename"],
            severity="HIGH"
        )


        alert = {
            "alert_id": alert_id,
            "trace_id": result["trace_id"],
            "username": record["username"],
            "original_filename": record["original_filename"],
            "generated_filename": record["generated_filename"],
            "severity": "HIGH",
            "status": "OPEN"
        }


        alerts.append(
            alert
        )


        print(
            "Alert ID :",
            alert_id
        )

        print(
            "Trace ID :",
            result["trace_id"]
        )

        print(
            "User     :",
            record["username"]
        )

        print(
            "Original :",
            record["original_filename"]
        )

        print(
            "Generated:",
            record["generated_filename"]
        )

        print(
            "Severity : HIGH"
        )


    print("======================================")


    return {
        "detected": True,
        "alerts": alerts
    }


# ============================================================
# ALERTS
# ============================================================

@app.get("/alerts")
def get_alerts():

    alerts = alert_database.get_alerts()

    return {
        "count": len(alerts),
        "alerts": alerts
    }


# ============================================================
# ACCESS EVENTS
# ============================================================

@app.get("/access-events")
def get_access_events():

    events = behavior_database.get_all_events()

    return {
        "count": len(events),
        "events": events
    }


# ============================================================
# TRUST
# ============================================================

@app.get("/trust")
def get_trust():

    trust_records = trust_database.get_all_trust()

    return {
        "count": len(trust_records),
        "trust": trust_records
    }


# ============================================================
# SYSTEM STATISTICS
# ============================================================

@app.get("/stats")
def get_stats():

    users = system_database.get_users()

    files = system_database.get_files()

    events = behavior_database.get_all_events()

    alerts = alert_database.get_alerts()


    # --------------------------------------------------------
    # RISK COUNTERS
    # --------------------------------------------------------

    low_count = 0
    medium_count = 0
    high_count = 0


    # --------------------------------------------------------
    # RESPONSE COUNTERS
    # --------------------------------------------------------

    original_count = 0
    modified_count = 0
    decoy_count = 0


    # --------------------------------------------------------
    # PROCESS EVENTS
    # --------------------------------------------------------

    for event in events:

        if event["risk_level"] == "LOW":

            low_count = low_count + 1


        elif event["risk_level"] == "MEDIUM":

            medium_count = medium_count + 1


        elif event["risk_level"] == "HIGH":

            high_count = high_count + 1


        # ----------------------------------------------------
        # RESPONSE COUNT
        #
        # Current AccessEvent schema does not yet store
        # response_mode, so these counters will remain zero
        # until that field is added to AccessEvent/database.
        # ----------------------------------------------------

        if "response_mode" in event:

            if event["response_mode"] == "ORIGINAL":

                original_count = original_count + 1


            elif event["response_mode"] == "MODIFIED":

                modified_count = modified_count + 1


            elif event["response_mode"] == "DECOY":

                decoy_count = decoy_count + 1


    # --------------------------------------------------------
    # RETURN STATISTICS
    # --------------------------------------------------------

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
        }

    }