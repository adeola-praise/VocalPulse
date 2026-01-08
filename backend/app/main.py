from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List
import structlog

from app.websocket_handler import VoiceAgentHandler
from app.models.call import Call
from app.database import get_db

app = FastAPI(title="AI Voice Agent API")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

handler = VoiceAgentHandler()

@app.websocket("/voice")
async def voice_endpoint(websocket: WebSocket, CallSid: str):
    """Main Twilio WebSocket endpoint"""
    await handler.handle_call(websocket, CallSid)

@app.get("/analytics/overview")
async def get_analytics_overview(db: Session = Depends(get_db)):
    """Get overall analytics"""
    total_calls = db.query(Call).count()
    completed_calls = db.query(Call).filter(Call.status == "completed").count()
    
    avg_duration = db.query(func.avg(Call.duration_seconds)).scalar()
    total_appointments = db.query(Call).filter(
        Call.appointment_booked.isnot(None)
    ).count()
    
    return {
        "total_calls": total_calls,
        "completed_calls": completed_calls,
        "avg_duration_seconds": avg_duration,
        "appointments_booked": total_appointments,
        "conversion_rate": total_appointments / completed_calls if completed_calls > 0 else 0
    }

@app.get("/analytics/recent-calls")
async def get_recent_calls(limit: int = 10, db: Session = Depends(get_db)):
    """Get recent calls with details"""
    calls = db.query(Call).order_by(
        Call.start_time.desc()
    ).limit(limit).all()
    
    return calls

@app.get("/analytics/performance")
async def get_performance_metrics(db: Session = Depends(get_db)):
    """Get performance metrics"""
    avg_latency = db.query(func.avg(Call.ai_response_avg_latency)).scalar()
    
    return {
        "avg_response_latency_ms": avg_latency,
        "p95_latency_ms": "TODO",
        "error_rate": "TODO"
    }