# utils/websocket_manager.py
import boto3
import json
import logging
import time
from datetime import datetime

logger = logging.getLogger(__name__)

class WebSocketManager:
    """Manages WebSocket communication with API Gateway"""
    
    def __init__(self, endpoint_url: str, connection_id: str):
        """
        Initialize WebSocket manager.
        
        Args:
            endpoint_url: API Gateway WebSocket endpoint (from environment)
            connection_id: WebSocket connection ID
        """
        self.connection_id = connection_id
        self.endpoint_url = endpoint_url
        self.client = boto3.client(
            'apigatewaymanagementapi',
            endpoint_url=endpoint_url
        )
        logger.info(f"WebSocketManager initialized for connection: {connection_id}")
    
    def send_message(self, message_type: str, data: dict):
        """
        Send message to WebSocket connection.
        
        Args:
            message_type: Type of message (agent_result, handoff, error)
            data: Message payload
        """
        try:
            payload = {
                'type': message_type,
                'timestamp': datetime.now().isoformat(),
                **data
            }
            
            # Log payload size for debugging
            payload_str = json.dumps(payload)
            payload_size = len(payload_str.encode('utf-8'))
            logger.info(f"📤 Sending {message_type} ({payload_size} bytes) to connection {self.connection_id}")
            
            self.client.post_to_connection(
                ConnectionId=self.connection_id,
                Data=payload_str.encode('utf-8')
            )
            
            logger.info(f"✅ Successfully sent {message_type}")
            return True
            
        except self.client.exceptions.GoneException:
            logger.error(f"❌ Connection {self.connection_id} is gone (410)")
            return False
        except Exception as e:
            logger.error(f"❌ Error sending WebSocket message: {e}", exc_info=True)
            return False
    
    def send_agent_result(self, agent_name: str, node_result):
        """Send agent execution result with retry logic"""
        # Extract result data
        result_data = {
            'agent': agent_name,
            'status': str(node_result.status),
            'execution_time_ms': node_result.execution_time
        }
        
        # Extract response text
        response_text = ""
        if hasattr(node_result, 'result'):
            agent_result = node_result.result
            if hasattr(agent_result, 'message'):
                message = agent_result.message
                if isinstance(message, dict) and "content" in message:
                    content = message["content"]
                    if isinstance(content, list):
                        if len(content) > 0:
                            text_content = content[0].get("text", "")
                            response_text = text_content
                        # Empty list - leave response_text as ""
                    else:
                        response_text = str(content)
                else:
                    response_text = str(message)
        
        # Return raw response (even if empty)
        result_data["response"] = response_text
        
        # Add token usage
        if hasattr(node_result, 'accumulated_usage') and node_result.accumulated_usage:
            result_data["token_usage"] = node_result.accumulated_usage
        
        logger.info(f"🔄 Preparing to send {agent_name} result (response: {len(response_text)} chars)")
        
        # Retry logic
        max_retries = 3
        for attempt in range(max_retries):
            success = self.send_message('agent_result', result_data)
            if success:
                logger.info(f"✅ Successfully sent {agent_name} result (attempt {attempt + 1})")
                return True
            else:
                logger.warning(f"⚠️ Failed to send {agent_name} result (attempt {attempt + 1})")
                if attempt < max_retries - 1:
                    time.sleep(0.5)
        
        logger.error(f"❌ Failed to send {agent_name} result after {max_retries} attempts")
        return False
    
    def send_handoff(self, from_agent: str, to_agent: str):
        """Send handoff notification"""
        logger.info(f"🔄 Sending handoff: {from_agent} → {to_agent}")
        
        max_retries = 3
        for attempt in range(max_retries):
            success = self.send_message('handoff', {
                'from_agent': from_agent,
                'to_agent': to_agent
            })
            if success:
                logger.info(f"✅ Successfully sent handoff")
                return True
            else:
                if attempt < max_retries - 1:
                    time.sleep(0.5)
        
        logger.error(f"❌ Failed to send handoff after {max_retries} attempts")
        return False
    
    def send_error(self, error_message: str):
        """Send error notification"""
        logger.info(f"🔄 Sending error message")
        success = self.send_message('error', {'error': error_message})
        if success:
            logger.info(f"✅ Successfully sent error message")
        return success