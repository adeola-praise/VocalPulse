from sqlalchemy import Column, String, DateTime, Integer, JSON, Float
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
import uuid

Base = declarative_base()

class Call(Base):
    __tablename__ = "calls"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    call_sid = Column(String, unique=True, index=True)
    phone_number = Column(String)
    start_time = Column(DateTime, default=datetime.utcnow)
    end_time = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, nullable=True)
    status = Column(String)  # active, completed, failed
    
    # Metrics
    total_interactions = Column(Integer, default=0)
    ai_response_avg_latency = Column(Float, nullable=True)
    transcription_accuracy = Column(Float, nullable=True)
    
    # Business data
    customer_name = Column(String, nullable=True)
    customer_email = Column(String, nullable=True)
    appointment_booked = Column(String, nullable=True)
    lead_qualified = Column(String, nullable=True)
    
    # Conversation
    conversation_json = Column(JSON, default=list)
    function_calls = Column(JSON, default=list)
    
    # Costs
    deepgram_cost = Column(Float, default=0.0)
    openai_cost = Column(Float, default=0.0)
    elevenlabs_cost = Column(Float, default=0.0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, onupdate=datetime.utcnow)