# lambda_handlers/worker_handler.py
import os
import sys

# ✅ CRITICAL: Disable OpenTelemetry BEFORE any other imports
os.environ['OTEL_SDK_DISABLED'] = 'true'
os.environ['OTEL_PYTHON_DISABLED_INSTRUMENTATIONS'] = 'all'

import json
import logging
import asyncio

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from swarm_logic import create_swarm_with_session
from utils.logging_handler import execute_swarm_with_logging
from utils.websocket_manager import WebSocketManager
from utils.session_manager import cleanup_session

logging.getLogger('opentelemetry').setLevel(logging.CRITICAL)
logging.getLogger('opentelemetry.context').setLevel(logging.CRITICAL)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event, context):
    """
    Worker Lambda: Executes swarm and streams results via WebSocket.
    Tester agent handles blob upload and sends final message with URL.
    """
    
    try:
        # Extract payload
        task = event.get('task')
        session_id = event.get('session_id')
        connection_id = event.get('connection_id')
        endpoint_url = event.get('endpoint_url')
        
        logger.info(f"Worker starting for session: {session_id}")
        
        # Initialize WebSocket manager
        ws_manager = WebSocketManager(endpoint_url, connection_id)
        
        # Create swarm
        swarm = create_swarm_with_session(session_id)
        
        # Execute swarm with WebSocket streaming
        # Tester agent will send final result with blob URL automatically
        result = asyncio.run(
            execute_swarm_with_logging(
                swarm,
                task,
                session_id,
                websocket_manager=ws_manager
            )
        )
        
        logger.info(f"Swarm execution completed for session: {session_id}")
        
        # Cleanup temp directory
        cleanup_session(session_id)
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'session_id': session_id,
                'status': 'completed'
            })
        }
        
    except Exception as e:
        logger.error(f"Worker Lambda error: {e}", exc_info=True)
        
        # Try to send error via WebSocket
        try:
            if 'ws_manager' in locals():
                ws_manager.send_error(str(e))
        except:
            pass
        
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }