# utils/logging_handler.py
import logging
import json
from datetime import datetime
import boto3
import asyncio
import threading  # NEW


logger = logging.getLogger(__name__)

# Hardcoded S3 Configuration
S3_LOGGING_BUCKET = "swarm-async-logs"
S3_LOGGING_PREFIX = "swarm_executions"

class AgentHandoffLogger:
    """Logs agent results to S3 and optionally streams to WebSocket"""
    
    def __init__(self, session_id: str, websocket_manager=None):
        """
        Initialize logger.
        
        Args:
            session_id: Unique session identifier
            websocket_manager: Optional WebSocketManager for real-time streaming
        """
        self.session_id = session_id
        self.s3_bucket = S3_LOGGING_BUCKET
        self.s3_prefix = S3_LOGGING_PREFIX
        self.s3_client = boto3.client('s3')
        self.websocket_manager = websocket_manager
        
        # Track log entries in memory per agent
        self.agent_logs = {}
        
        logger.info(f"AgentHandoffLogger initialized for session {session_id}")
        if websocket_manager:
            logger.info("WebSocket streaming enabled")
    
    def log_agent_result(self, agent_name: str, node_result):
        """
        Log agent result to S3 and stream to WebSocket if available.
        """
        # Extract result data
        result_data = {
            "timestamp": datetime.now().isoformat(),
            "session_id": self.session_id,
            "agent": agent_name,
            "status": str(node_result.status),
            "execution_time_ms": node_result.execution_time
        }
        
        # Extract response text
        if hasattr(node_result, 'result'):
            agent_result = node_result.result
            if hasattr(agent_result, 'message'):
                message = agent_result.message
                if isinstance(message, dict) and "content" in message:
                    content = message["content"]
                    if isinstance(content, list) and len(content) > 0:
                        text_content = content[0].get("text", "")
                        result_data["response"] = text_content
                        result_data["response_length"] = len(text_content)
                    else:
                        result_data["response"] = str(content)
                else:
                    result_data["response"] = str(message)
        
        # Add token usage
        if hasattr(node_result, 'accumulated_usage') and node_result.accumulated_usage:
            result_data["token_usage"] = node_result.accumulated_usage
        
        # Store in memory for S3
        if agent_name not in self.agent_logs:
            self.agent_logs[agent_name] = []
        self.agent_logs[agent_name].append(result_data)
        
        # Stream to WebSocket if available
        if self.websocket_manager:
            try:
                logger.info(f"🔄 Attempting to send {agent_name} result via WebSocket")
                self.websocket_manager.send_agent_result(agent_name, node_result)
                logger.info(f"✅ Sent {agent_name} result via WebSocket")
            except Exception as e:
                logger.error(f"❌ Failed to send WebSocket message for {agent_name}: {e}", exc_info=True)
                # Continue execution even if WebSocket fails
        
        logger.info(f"✅ Logged result from {agent_name}")
    
    def upload_to_s3(self, agent_name: str):
        """Upload agent's log entries to S3"""
        try:
            if agent_name not in self.agent_logs or not self.agent_logs[agent_name]:
                logger.warning(f"No logs found for {agent_name}, skipping upload")
                return
            
            s3_key = f"{self.s3_prefix}/{self.session_id}/{agent_name}.log"
            
            log_content = "\n".join([
                json.dumps(entry, indent=2) 
                for entry in self.agent_logs[agent_name]
            ])
            
            self.s3_client.put_object(
                Bucket=self.s3_bucket,
                Key=s3_key,
                Body=log_content.encode('utf-8'),
                ContentType='application/json'
            )
            
            logger.info(f"📤 Uploaded {agent_name}.log to S3")
            
        except Exception as e:
            logger.error(f"❌ Error uploading to S3: {e}")
    
    def close_all(self):
        """Final upload for all agents"""
        for agent_name in self.agent_logs.keys():
            self.upload_to_s3(agent_name)
        logger.info(f"✅ All logs uploaded for session {self.session_id}")

async def send_keepalives(websocket_manager):
    """
    Send periodic keepalive messages every 30 seconds to prevent WebSocket timeout.
    Runs as a background task during swarm execution.
    """
    try:
        while True:
            await asyncio.sleep(30)  # Wait 30 seconds
            try:
                websocket_manager.send_message('keepalive', {
                    'message': 'connection alive',
                    'timestamp': datetime.now().isoformat()
                })
                logger.info("💓 Keepalive sent")
            except Exception as e:
                logger.warning(f"⚠️ Keepalive failed: {e}")
                # Don't break - keep trying
    except asyncio.CancelledError:
        logger.info("✅ Keepalive task cancelled (swarm completed)")

async def execute_swarm_with_logging(
    swarm, 
    task: str, 
    session_id: str,
    websocket_manager=None
):
    """Execute swarm with logging and WebSocket streaming"""
    
    handoff_logger = AgentHandoffLogger(session_id, websocket_manager)
    current_agent = None
    final_result = None
    keepalive_task = None
    
    # NEW: Store session_id and websocket_manager in thread-local for tools
    if websocket_manager:
        threading.current_thread().websocket_manager = websocket_manager
        threading.current_thread().session_id = session_id
        keepalive_task = asyncio.create_task(send_keepalives(websocket_manager))
        logger.info("💓 Keepalive task started")
    
    try:
        logger.info("🚀 Starting swarm execution...")
        
        async for event in swarm.stream_async(task):
            event_type = event.get("type")
            
            if event_type == "multiagent_node_start":
                current_agent = event.get('node_id')
                logger.info(f"🔄 Agent '{current_agent}' starting")
                
                # NEW: Store current agent in thread-local for handoff_for_user_approval
                threading.current_thread().current_agent = current_agent
            
            elif event_type == "multiagent_handoff":
                from_node_ids = event.get('from_node_ids', [])
                to_node_ids = event.get('to_node_ids', [])
                source_agent = from_node_ids[0] if from_node_ids else current_agent
                target_agent = to_node_ids[0] if to_node_ids else "unknown"
                
                logger.info(f"📨 Handoff: {source_agent} → {target_agent}")
                
                if websocket_manager:
                    try:
                        websocket_manager.send_handoff(source_agent, target_agent)
                        logger.info(f"✅ Sent handoff via WebSocket")
                    except Exception as e:
                        logger.error(f"❌ Failed to send handoff: {e}")
            
            elif event_type == "multiagent_node_stop":
                agent_name = event.get('node_id')
                node_result = event.get('node_result')
                
                if agent_name and node_result:
                    logger.info(f"📋 Agent {agent_name} completed")
                    
                    # Log result
                    handoff_logger.log_agent_result(agent_name, node_result)
                    handoff_logger.upload_to_s3(agent_name)
                    
                    logger.info(f"✅ Finished processing {agent_name} result")
            
            elif event_type == "result":
                final_result = event.get("result")
                logger.info("🎉 Swarm execution completed!")
        
        return final_result
        
    except Exception as e:
        logger.error(f"❌ Error during swarm execution: {e}", exc_info=True)
        
        if websocket_manager:
            try:
                websocket_manager.send_error(str(e))
            except:
                pass
        
        raise
        
    finally:
        # Cancel keepalive
        if keepalive_task:
            keepalive_task.cancel()
            try:
                await keepalive_task
            except asyncio.CancelledError:
                pass
            logger.info("✅ Keepalive task stopped")
        
        # Cleanup thread-local
        if hasattr(threading.current_thread(), 'websocket_manager'):
            delattr(threading.current_thread(), 'websocket_manager')
        if hasattr(threading.current_thread(), 'session_id'):
            delattr(threading.current_thread(), 'session_id')
        if hasattr(threading.current_thread(), 'current_agent'):
            delattr(threading.current_thread(), 'current_agent')
        
        handoff_logger.close_all()