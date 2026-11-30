"""
FastAPI server for handling automation requests from the frontend.
Run with: uvicorn automation.server:app --host 0.0.0.0 --port 8000
"""

import os
import sys
import asyncio
import logging
import time
from typing import Dict, Any, Optional
from pathlib import Path
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("automation.server")

# Load environment variables from .env file
from dotenv import load_dotenv

# Find and load .env file - check multiple locations
backend_dir = Path(__file__).parent.parent.parent
project_root = backend_dir.parent

env_locations = [
    backend_dir / ".env",                    # backend/.env
    project_root / ".env",                   # project root .env  
    project_root / "frontend" / ".env",      # frontend/.env
    project_root / "frontend" / ".env.local", # frontend/.env.local
]

for env_path in env_locations:
    if env_path.exists():
        load_dotenv(env_path)
        logger.info(f"Loaded environment from: {env_path}")
        break
else:
    logger.warning("No .env file found")

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Import the automation runner
from automation.automation_api import ACTIVE_RUNNERS, get_session_state, init_session_state, run_tax_filing_with_progress
from db import close_client, ensure_indexes

app = FastAPI(title="Tax Filing Automation API")

# Get allowed origins from environment or use defaults
ALLOWED_ORIGINS = os.environ.get(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000"
).split(",")

# Add Vercel preview URLs pattern
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"https://.*\.vercel\.app",  # Allow all Vercel preview URLs
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log method, path, status and duration only (bodies hold personal tax data)."""
    start_time = time.time()
    response = await call_next(request)
    if not request.url.path.startswith("/api/automation/state"):
        logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({time.time() - start_time:.2f}s)")
    return response


# Shared secret between the Vercel frontend and this server. Session state includes screenshots of the
# user's IRIS account, so every automation endpoint requires it (skipped when unset, for local dev).
AUTOMATION_API_KEY = os.environ.get("AUTOMATION_API_KEY", "")


def require_api_key(x_rahbar_key: str = Header(default="")):
    if AUTOMATION_API_KEY and x_rahbar_key != AUTOMATION_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-Rahbar-Key")


class AutomationRequest(BaseModel):
    sessionId: str
    taxData: Dict[str, Any]
    userEmail: str
    timeToAutomation: Optional[int] = None


class AutomationResponse(BaseModel):
    success: bool
    message: str
    sessionId: Optional[str] = None


# Track running automations
running_automations: Dict[str, asyncio.Task] = {}


@app.post("/api/automation/start", response_model=AutomationResponse, dependencies=[Depends(require_api_key)])
async def start_automation(request: AutomationRequest, background_tasks: BackgroundTasks):
    """
    Start the tax filing automation process.
    This runs in the background and sends updates to the frontend.
    """
    logger.info(f"=== START AUTOMATION REQUEST ===")
    logger.info(f"Session ID: {request.sessionId}")
    logger.info(f"User Email: {request.userEmail}")
    logger.info(f"Tax Data Keys: {list(request.taxData.keys()) if request.taxData else 'None'}")
    logger.info(f"Tax Data: {request.taxData}")
    
    try:
        # Check if automation is already running for this session
        if request.sessionId in running_automations:
            task = running_automations[request.sessionId]
            if not task.done():
                logger.warning(f"Automation already running for session: {request.sessionId}")
                return AutomationResponse(
                    success=False,
                    message="Automation already running for this session",
                    sessionId=request.sessionId
                )
        
        init_session_state(request.sessionId)
        # Get frontend URL from environment or use default
        frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:3000")
        logger.info(f"Frontend URL for callbacks: {frontend_url}")
        
        # Create background task for automation
        async def run_automation():
            logger.info(f"[{request.sessionId}] Background task started")
            try:
                logger.info(f"[{request.sessionId}] Calling run_tax_filing_with_progress...")
                await run_tax_filing_with_progress(
                    session_id=request.sessionId,
                    tax_data=request.taxData,
                    user_email=request.userEmail,
                    frontend_url=frontend_url,
                    time_to_automation=request.timeToAutomation
                )
                logger.info(f"[{request.sessionId}] run_tax_filing_with_progress completed")
            except Exception as e:
                logger.error(f"[{request.sessionId}] Automation error: {e}", exc_info=True)
            finally:
                # Cleanup
                logger.info(f"[{request.sessionId}] Cleaning up task")
                if request.sessionId in running_automations:
                    del running_automations[request.sessionId]
        
        # Start the automation task
        logger.info(f"[{request.sessionId}] Creating asyncio task...")
        task = asyncio.create_task(run_automation())
        running_automations[request.sessionId] = task
        logger.info(f"[{request.sessionId}] Task created and stored. Total running: {len(running_automations)}")
        
        return AutomationResponse(
            success=True,
            message="Automation started successfully",
            sessionId=request.sessionId
        )
        
    except Exception as e:
        logger.error(f"Failed to start automation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/automation/status/{session_id}", dependencies=[Depends(require_api_key)])
async def get_automation_status(session_id: str):
    """
    Get the status of a running automation.
    """
    if session_id not in running_automations:
        return {"status": "not_found", "running": False}
    
    task = running_automations[session_id]
    return {
        "status": "completed" if task.done() else "running",
        "running": not task.done()
    }


@app.post("/api/automation/cancel/{session_id}", dependencies=[Depends(require_api_key)])
async def cancel_automation(session_id: str):
    """
    Cancel a running automation.
    """
    if session_id not in running_automations:
        return {"success": False, "message": "No automation found for this session"}
    
    task = running_automations[session_id]
    if not task.done():
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
    
    if session_id in running_automations:
        del running_automations[session_id]
    
    # Note: automation_success_status will remain False (set at start)
    # which is correct for cancelled automations
    
    return {"success": True, "message": "Automation cancelled"}


class CaptchaAnswer(BaseModel):
    answer: str


class Decision(BaseModel):
    decision: str  # "submit" or "draft"


@app.post("/api/automation/captcha/{session_id}", dependencies=[Depends(require_api_key)])
async def answer_captcha(session_id: str, body: CaptchaAnswer):
    """The user's answer to the IRIS login CAPTCHA, typed in Rahbar."""
    runner = ACTIVE_RUNNERS.get(session_id)
    if not runner or not runner.provide_captcha(body.answer):
        raise HTTPException(status_code=409, detail="No CAPTCHA is pending for this session")
    return {"success": True}


@app.post("/api/automation/decision/{session_id}", dependencies=[Depends(require_api_key)])
async def decide(session_id: str, body: Decision):
    """User's choice after reviewing the calculation: submit the return or keep it as a draft."""
    if body.decision not in ("submit", "draft"):
        raise HTTPException(status_code=400, detail="decision must be 'submit' or 'draft'")
    runner = ACTIVE_RUNNERS.get(session_id)
    if not runner or not runner.provide_decision(body.decision):
        raise HTTPException(status_code=409, detail="No decision is pending for this session")
    return {"success": True}


@app.get("/api/automation/state/{session_id}", dependencies=[Depends(require_api_key)])
async def automation_state(session_id: str, have: int = -1):
    """Progress, CAPTCHA, review and (only when changed) screenshots for one session."""
    state = get_session_state(session_id, have)
    if state is None:
        raise HTTPException(status_code=404, detail="Unknown session")
    return state


_iris_check_lock = asyncio.Lock()


@app.get("/api/automation/iris-check", dependencies=[Depends(require_api_key)])
async def iris_check():
    """Can this server's browser reach the IRIS login page (FBR's firewall blocks some setups)?"""
    if _iris_check_lock.locked():
        raise HTTPException(status_code=429, detail="A check is already running")
    async with _iris_check_lock:
        from automation.iris_portal import IRIS_LOGIN_URL, IrisPortal

        async def noop(*args):
            return ""

        portal = IrisPortal(log=noop, request_captcha=noop)
        try:
            await portal.start()
            await portal.page.goto(IRIS_LOGIN_URL, wait_until="domcontentloaded", timeout=60000)
            await portal.page.wait_for_timeout(3000)
            title = await portal.page.title()
            has_login = await portal.page.locator('input[placeholder="CNIC/NTN"]').count() > 0
            return {"reachable": has_login, "title": title, "headless": portal.headless}
        finally:
            await portal.close()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    logger.info(f"Health check - Running automations: {len(running_automations)}")
    return {"status": "healthy", "running_automations": len(running_automations)}


@app.on_event("startup")
async def startup_event():
    """Log when server starts."""
    frontend_url = os.environ.get("FRONTEND_URL", "http://localhost:3000")
    logger.info("=" * 60)
    logger.info("Tax Filing Automation Server Started")
    logger.info(f"Frontend URL for callbacks: {frontend_url}")
    logger.info(f"Allowed origins: {ALLOWED_ORIGINS}")
    logger.info("=" * 60)
    # Don't block startup (or the health check) if the database is unreachable
    try:
        await ensure_indexes()
        logger.info("[MongoDB] Connected; indexes ensured")
    except Exception as e:
        logger.error(f"[MongoDB] Startup check failed: {e}")


@app.on_event("shutdown")
async def shutdown_event():
    await close_client()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)

