#!/usr/bin/env python3
"""
Script to run the automation server.
Run from the backend directory:
    python src/run_automation_server.py

Or with uvicorn directly:
    cd src && uvicorn automation.server:app --host 0.0.0.0 --port 8000 --reload
"""

import os
import sys
from pathlib import Path

# Add src directory to path
src_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, src_dir)

# Load environment variables from .env files
from dotenv import load_dotenv

backend_dir = Path(src_dir).parent
project_root = backend_dir.parent

# Try multiple possible .env locations
env_locations = [
    backend_dir / ".env",                    # backend/.env
    project_root / ".env",                   # project root .env
    project_root / "frontend" / ".env",      # frontend/.env
    project_root / "frontend" / ".env.local", # frontend/.env.local
]

env_loaded = False
for env_path in env_locations:
    if env_path.exists():
        load_dotenv(env_path)
        print(f"✓ Loaded environment from: {env_path}")
        env_loaded = True
        break

if not env_loaded:
    print(f"⚠ Warning: No .env file found. Tried:")
    for loc in env_locations:
        print(f"   - {loc}")

if __name__ == "__main__":
    import uvicorn
    
    # Change to src directory so imports work correctly
    os.chdir(src_dir)
    
    # Verify MongoDB connection string is set
    mongo_uri = os.getenv("MONGODB_CONNECTION_STRING")
    if mongo_uri:
        print(f"✓ MongoDB connection string found")
    else:
        print("⚠ Warning: MONGODB_CONNECTION_STRING not set!")
    
    # Get port from environment (Railway/Render set PORT automatically)
    port = int(os.environ.get("PORT", 8000))
    
    # Check if we're in production (Railway sets RAILWAY_ENVIRONMENT)
    is_production = os.environ.get("RAILWAY_ENVIRONMENT") or os.environ.get("RENDER")
    
    print("=" * 60)
    print("Starting Tax Filing Automation Server")
    print("=" * 60)
    print(f"Environment: {'Production' if is_production else 'Development'}")
    print(f"Server URL: http://0.0.0.0:{port}")
    print(f"API Docs: http://0.0.0.0:{port}/docs")
    print(f"Health Check: http://0.0.0.0:{port}/health")
    print("=" * 60)
    
    uvicorn.run(
        "automation.server:app",
        host="0.0.0.0",
        port=port,
        reload=not is_production,  # Disable reload in production
        log_level="info"
    )

