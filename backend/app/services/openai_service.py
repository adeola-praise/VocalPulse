from openai import AsyncOpenAI
import json
from typing import List, Dict
import structlog

logger = structlog.get_logger()

class OpenAIService:
    def __init__(self):
        self.client = AsyncOpenAI()
        self.model = "gpt-4-turbo-preview"
        
        # Define available functions
        self.functions = [
            {
                "name": "book_appointment",
                "description": "Book an appointment for the customer",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "Date in YYYY-MM-DD format"
                        },
                        "time": {
                            "type": "string",
                            "description": "Time in HH:MM format"
                        },
                        "service": {
                            "type": "string",
                            "description": "Type of service requested"
                        }
                    },
                    "required": ["date", "time", "service"]
                }
            },
            {
                "name": "check_availability",
                "description": "Check available time slots",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "date": {
                            "type": "string",
                            "description": "Date to check"
                        }
                    },
                    "required": ["date"]
                }
            },
            {
                "name": "update_crm",
                "description": "Update customer information in CRM",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "notes": {
                            "type": "string",
                            "description": "Notes about the conversation"
                        },
                        "lead_status": {
                            "type": "string",
                            "enum": ["new", "qualified", "booked", "not_interested"]
                        }
                    },
                    "required": ["notes"]
                }
            }
        ]
        
    async def get_response(
        self, 
        user_message: str, 
        conversation_history: List[Dict],
        call_context: Dict
    ) -> Dict:
        """Get AI response with function calling support"""
        
        # Build messages with system prompt
        messages = [
            {
                "role": "system",
                "content": self._build_system_prompt(call_context)
            }
        ]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": user_message})
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                functions=self.functions,
                function_call="auto",
                temperature=0.7,
                max_tokens=150  # Keep responses concise for voice
            )
            
            message = response.choices[0].message
            
            result = {
                "text": message.content or "",
                "finish_reason": response.choices[0].finish_reason
            }
            
            # Check for function call
            if message.function_call:
                result["function_call"] = {
                    "name": message.function_call.name,
                    "arguments": message.function_call.arguments
                }
                
            logger.info("llm_response_generated", 
                       has_function_call=bool(message.function_call))
            
            return result
            
        except Exception as e:
            logger.error("llm_error", error=str(e))
            return {
                "text": "I apologize, I'm having trouble processing that. Could you please repeat?",
                "finish_reason": "error"
            }
            
    def _build_system_prompt(self, call_context: Dict) -> str:
        """Build context-aware system prompt"""
        return f"""You are a professional AI assistant for a business.

Your role:
- Answer questions about our services
- Help customers book appointments
- Qualify leads and gather information
- Be helpful, friendly, and concise

Guidelines:
- Keep responses brief (1-2 sentences for voice)
- Confirm important details before booking
- Handle interruptions gracefully
- If you don't know something, say so honestly

Current context:
- Call started: {call_context.get('start_time')}
- Customer phone: {call_context.get('phone_number', 'unknown')}

Available services: Consultation, Assessment, Follow-up

When the customer wants to book, use the book_appointment function.
When you learn valuable information, use update_crm to save it.
"""