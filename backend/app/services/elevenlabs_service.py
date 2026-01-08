from elevenlabs import generate, stream, Voice
import structlog
import os

logger = structlog.get_logger()

class ElevenLabsService:
    def __init__(self):
        self.voice_id = os.getenv("ELEVENLABS_VOICE_ID")
        
    async def synthesize(self, text: str) -> bytes:
        """Convert text to speech"""
        try:
            audio = generate(
                text=text,
                voice=Voice(voice_id=self.voice_id),
                model="eleven_turbo_v2",  # Fastest model for low latency
                output_format="ulaw_8000"  # Twilio's format
            )
            
            logger.info("tts_generated", text_length=len(text))
            return audio
            
        except Exception as e:
            logger.error("tts_error", error=str(e))
            raise