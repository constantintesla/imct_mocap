"""
IMCT MoCap - Motion Capture System
Main FastAPI application entry point
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path

from .config import settings
from .api.routes import cameras, capture, export, calibration
from .api.websocket import ws_manager

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    # Startup
    logger.info(f"Starting {settings.app_name}")
    
    # Create necessary directories
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.calibration_dir.mkdir(parents=True, exist_ok=True)
    settings.export.output_dir.mkdir(parents=True, exist_ok=True)
    
    yield
    
    # Shutdown
    logger.info("Shutting down...")
    
    # Stop all cameras
    from .api.routes.cameras import camera_manager
    await camera_manager.stop_all()
    
    # Stop capture session
    from .api.routes.capture import capture_session
    await capture_session.stop()


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="Multi-camera motion capture system with 3D reconstruction",
    version="0.1.0",
    lifespan=lifespan
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure properly in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routers
app.include_router(cameras.router, prefix="/api")
app.include_router(capture.router, prefix="/api")
app.include_router(export.router, prefix="/api")
app.include_router(calibration.router, prefix="/api")


# WebSocket endpoints
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Main WebSocket endpoint for all streams"""
    await ws_manager.connect(websocket, "all")
    
    try:
        while True:
            # Receive messages from client
            data = await websocket.receive_json()
            
            # Handle client commands
            if data.get("type") == "subscribe":
                stream_type = data.get("stream", "all")
                await ws_manager.connect(websocket, stream_type)
            
            elif data.get("type") == "ping":
                await ws_manager.send_personal(websocket, {
                    "type": "pong",
                    "timestamp": asyncio.get_event_loop().time()
                })
                
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)


@app.websocket("/ws/{stream_type}")
async def websocket_stream(websocket: WebSocket, stream_type: str):
    """WebSocket endpoint for specific stream types"""
    valid_types = ["video", "pose_2d", "pose_3d", "skeleton"]
    
    if stream_type not in valid_types:
        await websocket.close(code=4000, reason=f"Invalid stream type: {stream_type}")
        return
    
    await ws_manager.connect(websocket, stream_type)
    
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": "0.1.0"
    }


# System status endpoint
@app.get("/api/status")
async def system_status():
    """Get overall system status"""
    from .api.routes.cameras import camera_manager
    from .api.routes.capture import capture_session
    
    return {
        "cameras": {
            "configured": len(camera_manager.list_cameras()),
            "active": sum(1 for s in camera_manager.get_all_status() if s.is_running)
        },
        "capture": {
            "running": capture_session.is_running,
            "recording": capture_session.is_recording,
            "frames": capture_session.frame_count
        },
        "websocket": ws_manager.get_all_connection_counts()
    }


# Mount static files for frontend (if exists)
frontend_dist = Path(__file__).parent.parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )

