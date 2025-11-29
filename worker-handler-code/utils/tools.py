# tools.py
"""Custom tools for the swarm workflow."""

from strands import tool
import subprocess
import sys
import os
import asyncio
import uuid
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

@tool
def win_python_repl(filepath: str) -> str:
    """
    Execute a Python script file safely on Windows (or any OS) via subprocess.
    
    Args:
        filepath: Full path to the .py file to execute (e.g., '/tmp/swarm_sessions/session-id/outputs/script.py')
    
    Returns:
        Combined stdout+stderr with UTF-8 decoding to avoid encoding issues.
    """
    try:
        # Verify file exists
        if not os.path.exists(filepath):
            return f"Error: File not found at {filepath}"
        
        # Execute the Python file directly
        proc = subprocess.run(
            [sys.executable, filepath],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",  # Replaces undecodable bytes
            timeout=120  # 2 minute timeout for script execution
        )
        
        return proc.stdout + proc.stderr
        
    except subprocess.TimeoutExpired:
        return "Error: Script execution timed out (120 seconds limit)"
    except Exception as e:
        return f"Error executing script: {str(e)}"

@tool
async def handoff_for_user_approval(message: str, context: dict = None) -> dict:
    """
    Request user approval before proceeding.
    Agent can call this to get user feedback and iterate if rejected.
    
    Args:
        message: Summary of what was created/changed (agent-crafted message)
        context: Additional context (files created, key decisions, etc.)
    
    Returns:
        {
            "approved": bool,
            "feedback": str,
            "iteration": int,
            "error": str (if any)
        }
    
    Example usage in agent:
        result = handoff_for_user_approval(
            message="I've created a strategic plan with 5 phases...",
            context={
                "plan_sections": ["Requirements", "Design", "Implementation"],
                "deliverable_type": "web_development",
                "key_decisions": ["Using React", "REST API architecture"]
            }
        )
        
        if result["approved"]:
            # Proceed with completion
        else:
            # Revise based on result["feedback"]
            # Call handoff_for_user_approval() again
    """
    import threading
    from utils.approval_store import store_approval_request, get_approval_response
    
    # Get websocket_manager from thread-local
    ws_manager = getattr(threading.current_thread(), 'websocket_manager', None)
    
    if not ws_manager:
        logger.error("WebSocket manager not available in thread-local")
        return {
            "approved": False,
            "error": "WebSocket manager not available in execution context"
        }
    
    # Get session_id from thread-local
    session_id = getattr(threading.current_thread(), 'session_id', 'unknown')
    
    # Get current agent name from thread-local
    agent_name = getattr(threading.current_thread(), 'current_agent', 'unknown')
    
    # Get current iteration from context or default to 1
    iteration = context.get('iteration', 1) if context else 1
    
    # Generate unique approval ID
    approval_id = str(uuid.uuid4())
    
    logger.info(f"📨 {agent_name} requesting approval (iteration {iteration}): {message[:100]}...")
    
    try:
        # Store approval request in DynamoDB
        store_approval_request(
            approval_id=approval_id,
            session_id=session_id,
            agent_name=agent_name,
            message=message,
            context=context or {},
            iteration=iteration
        )
        
        # Send approval request to client via WebSocket
        ws_manager.send_message('approval_request', {
            'approval_id': approval_id,
            'agent': agent_name,
            'message': message,
            'context': context or {},
            'iteration': iteration,
            'timestamp': datetime.now().isoformat()
        })
        
        logger.info(f"✅ Sent approval request {approval_id} to client")
        
        # Poll DynamoDB for user response
        start_time = asyncio.get_event_loop().time()
        timeout = 600  # 10 minutes
        poll_interval = 2  # Poll every 2 seconds
        
        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            
            if elapsed > timeout:
                logger.warning(f"⏰ Approval request {approval_id} timed out after {timeout}s")
                return {
                    "approved": False,
                    "error": f"Approval request timed out ({timeout // 60} minutes)",
                    "iteration": iteration
                }
            
            # Check DynamoDB for response
            response = get_approval_response(approval_id)
            
            if response:
                approved = response.get('approved', False)
                feedback = response.get('feedback', '')
                
                logger.info(f"✅ Received approval response for {approval_id}: {'approved' if approved else 'rejected'}")
                
                # If rejected, increment iteration for next call
                if not approved and context:
                    context['iteration'] = iteration + 1
                
                return {
                    "approved": approved,
                    "feedback": feedback,
                    "iteration": iteration,
                    "timestamp": response.get('timestamp', '')
                }
            
            # Wait before polling again
            await asyncio.sleep(poll_interval)
    
    except Exception as e:
        logger.error(f"❌ Error in handoff_for_user_approval: {e}", exc_info=True)
        return {
            "approved": False,
            "error": str(e),
            "iteration": iteration
        }
    
