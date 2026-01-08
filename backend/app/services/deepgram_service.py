from deepgram import DeepgramClient, LiveTranscriptionEvents
from deepgram.clients.live.v1 import LiveOptions
import structlog

logger = structlog.get_logger()

class DeepgramService:
    def __init__(self):
        self.client = DeepgramClient()
        
    async def connect(self):
        """Establish WebSocket connection to Deepgram"""
        
        options = LiveOptions(
            model="nova-2",
            language="en-US",
            smart_format=True,
            interim_results=False,  # Only final results
            utterance_end_ms="1000",
            vad_events=True,
            endpointing=300
        )
        
        connection = self.client.listen.live.v("1")
        
        # Set up event handlers
        connection.on(LiveTranscriptionEvents.Transcript, self._on_message)
        connection.on(LiveTranscriptionEvents.Error, self._on_error)
        
        await connection.start(options)
        
        logger.info("deepgram_connected")
        return connection
        
    def _on_message(self, result):
        """Handle transcription results"""
        sentence = result.channel.alternatives[0].transcript
        if sentence:
            logger.info("transcription", text=sentence)
            
    def _on_error(self, error):
        """Handle errors"""
        logger.error("deepgram_error", error=str(error))