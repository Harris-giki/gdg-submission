"""
Automation API for receiving commands from frontend and sending updates.
This module handles the communication between frontend and the browser automation.
"""

import os
import sys
import json
import asyncio
import base64
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("automation.api")

from automation.iris_portal import IrisError, IrisPortal, MANUAL_ITEM_LABELS, get_user_iris_credentials
from db import users_collection


async def update_time_to_automation(user_email: str, time_seconds: int) -> bool:
    """
    Update time_to_automation in MongoDB for the user.
    
    Args:
        user_email: The iris_email of the user
        time_seconds: Time in seconds from voice session start to automation trigger
    
    Returns:
        True if update was successful, False otherwise
    """
    try:
        # Update the user document by iris_email
        # $set will create the field if it doesn't exist, or update it if it does
        result = await users_collection().update_one(
            {"iris_email": user_email.lower().strip()},
            {
                "$set": {
                    "time_to_automation": time_seconds,
                    "updatedAt": datetime.now()
                }
            }
        )
        
        # Check matched_count (document found) instead of modified_count
        # modified_count can be 0 if the value is the same, but the update still succeeded
        if result.matched_count > 0:
            print(f"[MongoDB] Updated time_to_automation to {time_seconds} seconds for user: {user_email} (matched: {result.matched_count}, modified: {result.modified_count})")
            return True
        else:
            print(f"[MongoDB] No document found for user: {user_email}")
            return False
            
    except Exception as e:
        print(f"[MongoDB] Error updating time_to_automation: {str(e)}")
        return False


async def update_automation_success_status(user_email: str, status: bool) -> bool:
    """
    Update automation_success_status in MongoDB for the user.
    
    Args:
        user_email: The iris_email of the user
        status: True if automation succeeded, False if it started/failed
    
    Returns:
        True if update was successful, False otherwise
    """
    try:
        # Update the user document by iris_email
        # $set will create the field if it doesn't exist, or update it if it does
        result = await users_collection().update_one(
            {"iris_email": user_email.lower().strip()},
            {
                "$set": {
                    "automation_success_status": status,
                    "updatedAt": datetime.now()
                }
            }
        )
        
        # Check matched_count (document found) instead of modified_count
        # modified_count can be 0 if the value is the same, but the update still succeeded
        if result.matched_count > 0:
            print(f"[MongoDB] Updated automation_success_status to {status} for user: {user_email} (matched: {result.matched_count}, modified: {result.modified_count})")
            return True
        else:
            print(f"[MongoDB] No document found for user: {user_email}")
            return False
            
    except Exception as e:
        print(f"[MongoDB] Error updating automation_success_status: {str(e)}")
        return False


@dataclass
class AutomationProgress:
    """Tracks automation progress and logs."""
    session_id: str
    status: str = "idle"
    current_step: str = ""
    progress: int = 0
    logs: List[Dict[str, str]] = field(default_factory=list)
    screenshots: List[str] = field(default_factory=list)
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    error: Optional[str] = None
    
    def add_log(self, message: str, log_type: str = "info"):
        """Add a log entry."""
        self.logs.append({
            "timestamp": datetime.now().isoformat(),
            "message": message,
            "type": log_type
        })
        print(f"[{log_type.upper()}] {message}")
    
    def add_screenshot(self, screenshot_base64: str):
        """Add a screenshot (base64 encoded)."""
        self.screenshots.append(screenshot_base64)


# ---------- session state (source of truth for the frontend) ----------

MAX_SCREENSHOTS = 8
STATE_TTL_S = 2 * 60 * 60
SESSION_STATES: Dict[str, Dict[str, Any]] = {}


def init_session_state(session_id: str):
    _prune_states()
    now = datetime.now().isoformat()
    SESSION_STATES[session_id] = {
        "status": "running",
        "currentStep": "Starting automation...",
        "progress": 0,
        "logs": [{"timestamp": now, "message": "🚀 ٹیکس فائلنگ آٹومیشن شروع (Tax filing automation started)", "type": "info"}],
        "screenshots": [],
        "screenshotVersion": 0,
        "captcha": None,
        "review": None,
        "fbrData": None,
        "result": None,
        "error": None,
        "startTime": now,
        "updatedAt": datetime.now().timestamp(),
    }


def apply_update(session_id: str, step=None, log=None, screenshot=None, progress=None, status=None,
                 error=None, review=None, fbrData=None, result=None, **extra):
    state = SESSION_STATES.get(session_id)
    if state is None:
        init_session_state(session_id)
        state = SESSION_STATES[session_id]
    if step:
        state["currentStep"] = step
    if progress is not None:
        state["progress"] = progress
    if status:
        state["status"] = status
    if error:
        state["error"] = error
    if log:
        state["logs"].append({"timestamp": datetime.now().isoformat(), "message": log["message"], "type": log.get("type", "info")})
    if screenshot:
        state["screenshots"] = (state["screenshots"] + [screenshot])[-MAX_SCREENSHOTS:]
        state["screenshotVersion"] += 1
    if "captcha" in extra:
        captcha = extra["captcha"]
        state["captcha"] = {**captcha, "receivedAt": datetime.now().isoformat()} if captcha else None
    for key, value in (("review", review), ("fbrData", fbrData), ("result", result)):
        if value is not None:
            state[key] = value
    state["updatedAt"] = datetime.now().timestamp()


def get_session_state(session_id: str, have_screenshot_version: int = -1) -> Optional[Dict[str, Any]]:
    """State for polling; screenshots are only included when newer than what the client already has."""
    state = SESSION_STATES.get(session_id)
    if state is None:
        return None
    out = {k: v for k, v in state.items() if k != "screenshots"}
    if have_screenshot_version != state["screenshotVersion"]:
        out["screenshots"] = state["screenshots"]
    return out


def _prune_states():
    cutoff = datetime.now().timestamp() - STATE_TTL_S
    for sid in [s for s, st in SESSION_STATES.items() if st["updatedAt"] < cutoff and sid not in ACTIVE_RUNNERS]:
        SESSION_STATES.pop(sid, None)


# Runners currently in progress, so the API can hand them the user's CAPTCHA / decision
ACTIVE_RUNNERS: Dict[str, "AutomationRunner"] = {}

CAPTCHA_TIMEOUT_S = 180
DECISION_TIMEOUT_S = 15 * 60


class AutomationRunner:
    """Runs the IRIS filing, streams progress to the frontend, and waits on the user when needed."""

    def __init__(self, session_id: str, frontend_url: str = "http://localhost:3000"):
        self.session_id = session_id
        self.frontend_url = frontend_url
        self.progress = AutomationProgress(session_id=session_id)
        self.portal: Optional[IrisPortal] = None
        self._screenshot_task: Optional[asyncio.Task] = None
        self._running = False
        self._captcha_answer: Optional[asyncio.Future] = None
        self._decision: Optional[asyncio.Future] = None

    # ---------- frontend communication ----------

    async def send_update(self, **kwargs):
        """Record progress in this server's session state (the frontend polls it via /api/automation/state)."""
        if "step" in kwargs or "status" in kwargs:
            logger.info(f"[{self.session_id}] update: status={kwargs.get('status')} step={kwargs.get('step')}")
        apply_update(self.session_id, **kwargs)

    async def capture_screenshots_loop(self, interval: int = 5):
        while self._running:
            try:
                if self.portal and self.portal.page:
                    shot = await self.portal.page.screenshot(type="jpeg", quality=50)
                    await self.send_update(screenshot=f"data:image/jpeg;base64,{base64.b64encode(shot).decode()}")
            except Exception as e:
                logger.debug(f"screenshot error: {e}")
            await asyncio.sleep(interval)

    async def log_step(self, message: str, log_type: str = "info", progress: Optional[int] = None):
        self.progress.add_log(message, log_type)
        self.progress.current_step = message
        if progress is not None:
            self.progress.progress = progress
        await self.send_update(step=message, log={"message": message, "type": log_type}, progress=self.progress.progress)

    # ---------- waiting on the user ----------

    async def request_captcha(self, image: str, expires_in: Optional[int]) -> str:
        self._captcha_answer = asyncio.get_running_loop().create_future()
        await self.send_update(status="captcha_required", captcha={"image": image, "expiresIn": expires_in},
                               step="🔐 Please type the CAPTCHA shown below")
        try:
            return await asyncio.wait_for(self._captcha_answer, CAPTCHA_TIMEOUT_S)
        except asyncio.TimeoutError:
            raise IrisError("No CAPTCHA answer was received in time")
        finally:
            await self.send_update(status="running", captcha=None)

    def provide_captcha(self, answer: str) -> bool:
        if self._captcha_answer and not self._captcha_answer.done():
            self._captcha_answer.set_result(answer)
            return True
        return False

    def provide_decision(self, decision: str) -> bool:
        if self._decision and not self._decision.done():
            self._decision.set_result(decision)
            return True
        return False

    # ---------- main flow ----------

    async def run_automation(self, tax_data: Dict[str, Any], user_email: str):
        demo = bool(tax_data.get("demo"))
        ACTIVE_RUNNERS[self.session_id] = self
        await update_automation_success_status(user_email, False)
        self._running = True
        self.progress.start_time = datetime.now().isoformat()
        self.progress.status = "running"
        await self.send_update(status="running", progress=0)
        submitted = False
        try:
            await self.log_step("🚀 آٹومیشن شروع ہو رہی ہے... (Starting automation)", "info", 0)
            credentials = await get_user_iris_credentials(user_email)
            if not credentials or not credentials.get("cnic") or not credentials.get("iris_pass"):
                raise IrisError("Your IRIS CNIC/password are not saved in Rahbar")

            self.portal = IrisPortal(log=self.log_step, request_captcha=self.request_captcha)
            await self.portal.start()
            self._screenshot_task = asyncio.create_task(self.capture_screenshots_loop(5))
            await self.log_step("🌐 براؤزر کھولا گیا (Browser opened)", "success", 5)

            await self.log_step("🔐 FBR IRIS میں لاگ ان (Logging in to IRIS)", "info", 10)
            await self.portal.login(credentials["cnic"], credentials["iris_pass"])
            await self.log_step("✅ لاگ ان کامیاب (Logged in)", "success", 20)

            period = await self.portal.open_return()
            await self.log_step(f"📅 ٹیکس پیریڈ منتخب (Tax period {period})", "success", 25)

            if "summary-economic-transactions" in self.portal.page.url:
                fbr_data = await self.portal.read_economic_summary()
                if fbr_data:
                    await self.send_update(fbrData=fbr_data)
                    await self.log_step("📊 FBR کے ریکارڈ کا خلاصہ پڑھ لیا (Read FBR's summary of your transactions)", "info")
                await self.portal.fill_summary_page(tax_data.get("income_sources", ["salary"]), bool(tax_data.get("tax_resident", True)))
            await self.log_step("📝 ریٹرن فارم کھل گیا (Return form opened)", "success", 30)

            steps = [
                ("💼 تنخواہ کی تفصیل (Salary)", lambda: self.portal.fill_salary(tax_data.get("salary", {})), 45),
                ("🧾 الاؤنسز / زکوٰۃ (Allowances & Zakat)", lambda: self.portal.fill_deductions(tax_data.get("deductions", {})), 55),
                ("🏦 اثاثے اور گوشوارہ دولت (Wealth statement)", lambda: self.portal.fill_wealth(tax_data), 70),
            ]
            for label, action, pct in steps:
                await self.log_step(f"{label}...", "info")
                await action()
                await self.portal.save()  # IRIS logs out idle users; keep the draft safe after every section
                await self.log_step(f"✅ {label} — saved", "success", pct)

            await self.log_step("🧮 ٹیکس کا حساب (Calculating tax)", "info", 75)
            result = await self.portal.calculate()
            for error in result["errors"]:
                await self.log_step(f"⚠️ IRIS: {error}", "error")
            await self.log_step("💾 ڈرافٹ محفوظ (Draft saved on IRIS)", "success", 85)

            manual = [
                f"{MANUAL_ITEM_LABELS[k]}: PKR {int(v):,}"
                for k, v in (tax_data.get("manual_items") or {}).items()
                if k in MANUAL_ITEM_LABELS and v and str(v) not in ("0", "")
            ]
            review = {
                "period": period,
                "computations": result["computations"],
                "unreconciled": result["unreconciled"],
                "errors": result["errors"],
                "warnings": self.portal.warnings,
                "manualItems": manual,
                "demo": demo,
                # IRIS only accepts a return it could calculate and whose wealth statement reconciles
                "canSubmit": not result["errors"] and result["unreconciled"] == 0 and not manual,
            }
            if demo:
                await self.send_update(review=review)
                await self.log_step("🎬 Demo mode: draft saved on IRIS, nothing submitted", "success", 100)
            else:
                self._decision = asyncio.get_running_loop().create_future()
                await self.send_update(status="awaiting_confirmation", review=review,
                                       step="Please review the calculation and confirm before submitting")
                try:
                    decision = await asyncio.wait_for(self._decision, DECISION_TIMEOUT_S)
                except asyncio.TimeoutError:
                    decision = "draft"
                await self.send_update(status="running")
                if decision == "submit":
                    if not review["canSubmit"]:
                        raise IrisError("The return is not ready to submit (see the review); it was kept as a draft")
                    await self.log_step("📤 ریٹرن جمع ہو رہی ہے (Submitting return)", "info", 90)
                    outcome = await self.portal.submit()
                    submitted = True
                    await self.log_step(f"✅ Submitted. IRIS says: {outcome['message'] or 'no message'}", "success", 100)
                else:
                    await self.log_step("💾 Kept as a draft on IRIS (not submitted)", "success", 100)

            self.progress.status = "completed"
            self.progress.end_time = datetime.now().isoformat()
            await update_automation_success_status(user_email, True)
            await self.send_update(status="completed", progress=100, result={"submitted": submitted, "demo": demo})
        except Exception as e:
            logger.error(f"[{self.session_id}] automation failed: {e}", exc_info=True)
            self.progress.status = "error"
            self.progress.error = str(e)
            await self.log_step(f"❌ {e}", "error")
            await self.send_update(status="error", error=str(e), captcha=None)
        finally:
            self._running = False
            if self._screenshot_task:
                self._screenshot_task.cancel()
            if self.portal:
                await self.portal.close()
            ACTIVE_RUNNERS.pop(self.session_id, None)
        return self.progress


async def run_tax_filing_with_progress(
    session_id: str,
    tax_data: Dict[str, Any],
    user_email: str,
    frontend_url: str = "http://localhost:3000",
    time_to_automation: Optional[int] = None,
) -> AutomationProgress:
    """Entry point used by the API server."""
    await update_time_to_automation(user_email, time_to_automation if time_to_automation is not None else 0)
    runner = AutomationRunner(session_id, frontend_url)
    return await runner.run_automation(tax_data, user_email)
