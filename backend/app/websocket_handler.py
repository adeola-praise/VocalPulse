from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, Optional
import json
import base64
import asyncio
from datetime import datetime
import structlog

from app.services.deepgram_service import DeepgramService
from app.services.openai_service import OpenAIService
from app.services.elevenlabs_service import ElevenLabsService
from app.models.call import Call
from app.utils.metrics import track_latency

logger = structlog.get_logger()


class VoiceAgentHandler:
    def __init__(self):
        self.deepgram = DeepgramService()
        self.openai = OpenAIService()
        self.elevenlabs = ElevenLabsService()
        self.active_calls: Dict[str, Call] = {}
        
    async def handle_call(self, websocket: WebSocket, call_sid: str):
        """Main call handling logic"""
        await websocket.accept()
        
        call = Call(
            call_sid=call_sid,
            start_time=datetime.utcnow(),
            status="active"
        )
        self.active_calls[call_sid] = call
        
        logger.info("call_started", call_sid=call_sid)
        
        try:
            # Start all services
            deepgram_ws = await self.deepgram.connect()
            conversation_history = []
            
            # Initial greeting
            await self._send_greeting(websocket, call_sid)
            
            # Main call loop
            async for message in websocket.iter_text():
                data = json.loads(message)
                
                if data["event"] == "media":
                    # Audio from caller
                    audio_payload = data["media"]["payload"]
                    audio_bytes = base64.b64decode(audio_payload)
                    
                    # Send to Deepgram for transcription
                    await deepgram_ws.send(audio_bytes)
                    
                elif data["event"] == "stop":
                    logger.info("call_ended", call_sid=call_sid)
                    break
                    
            # Process transcription results
            async for result in self.deepgram.get_transcriptions(deepgram_ws):
                if result.is_final:
                    user_text = result.channel.alternatives[0].transcript
                    
                    if user_text.strip():
                        logger.info("user_spoke", 
                                  call_sid=call_sid, 
                                  text=user_text)
                        
                        # Track latency
                        with track_latency("stt_to_response"):
                            # Get AI response
                            ai_response = await self.openai.get_response(
                                user_text,
                                conversation_history,
                                call
                            )
                            
                            # Convert to speech
                            audio_data = await self.elevenlabs.synthesize(
                                ai_response["text"]
                            )
                            
                            # Send back to caller
                            await self._send_audio(websocket, audio_data)
                            
                            # Update conversation
                            conversation_history.append({
                                "role": "user",
                                "content": user_text
                            })
                            conversation_history.append({
                                "role": "assistant",
                                "content": ai_response["text"]
                            })
                            
                            # Handle any function calls
                            if "function_call" in ai_response:
                                await self._handle_function_call(
                                    ai_response["function_call"],
                                    call
                                )
                        
        except WebSocketDisconnect:
            logger.info("websocket_disconnected", call_sid=call_sid)
        except Exception as e:
            logger.error("call_error", call_sid=call_sid, error=str(e))
        finally:
            await self._cleanup_call(call_sid)
            
    async def _send_greeting(self, websocket: WebSocket, call_sid: str):
        """Send initial greeting"""
        greeting = "Hello! I'm your AI assistant. How can I help you today?"
        audio_data = await self.elevenlabs.synthesize(greeting)
        await self._send_audio(websocket, audio_data)
        
    async def _send_audio(self, websocket: WebSocket, audio_data: bytes):
        """Send audio back to Twilio"""
        # Convert to base64 and send in Twilio format
        audio_base64 = base64.b64encode(audio_data).decode()
        
        message = {
            "event": "media",
            "streamSid": "stream_sid_here",
            "media": {
                "payload": audio_base64
            }
        }
        await websocket.send_json(message)
        
    async def _handle_function_call(self, function_call: dict, call: Call):
        """Handle LLM function calls (appointments, CRM, etc.)"""
        function_name = function_call["name"]
        arguments = json.loads(function_call["arguments"])
        
        logger.info("function_called", 
                   function=function_name, 
                   args=arguments)
        
        if function_name == "book_appointment":
            from app.services.calendar_service import book_appointment
            result = await book_appointment(
                date=arguments["date"],
                time=arguments["time"],
                customer_name=call.customer_name
            )
            return result
            
        elif function_name == "update_crm":
            from app.services.crm_service import update_lead
            result = await update_lead(
                phone=call.phone_number,
                notes=arguments["notes"]
            )
            return result
            
    async def _cleanup_call(self, call_sid: str):
        """Clean up after call ends"""
        if call_sid in self.active_calls:
            call = self.active_calls[call_sid]
            call.end_time = datetime.utcnow()
            call.status = "completed"
            
            # Save to database
            await call.save_to_db()
            
            # Calculate metrics
            duration = (call.end_time - call.start_time).total_seconds()
            logger.info("call_completed", 
                       call_sid=call_sid, 
                       duration=duration)
            
            del self.active_calls[call_sid]