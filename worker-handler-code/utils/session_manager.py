# utils/session_manager.py
import logging
import os
import shutil

logger = logging.getLogger(__name__)

def get_session_temp_dir(session_id: str) -> str:
    """
    Create and return a session-specific temporary directory.
    Uses /tmp for Lambda compatibility.
    
    Args:
        session_id: Unique session identifier
    
    Returns:
        Full path to session temp directory
    """
    # Use /tmp for Lambda compatibility
    base_temp = "/tmp"
    # Structure: /tmp/swarm_sessions/{session_id}/outputs/
    session_dir = os.path.join(base_temp, "swarm_sessions", session_id, "outputs")
    os.makedirs(session_dir, exist_ok=True)
    logger.info(f"Session temp directory: {session_dir}")
    return session_dir

def cleanup_session(session_id: str):
    """
    Clean up session temporary directory.
    
    Args:
        session_id: Session identifier to clean up
    """
    try:
        # Get temp directory path
        base_temp = "/tmp"
        session_dir = os.path.join(base_temp, "swarm_sessions", session_id)
        
        # Delete temp directory
        if os.path.exists(session_dir):
            shutil.rmtree(session_dir)
            logger.info(f"Deleted temp directory: {session_dir}")
        
    except Exception as e:
        logger.error(f"Error cleaning up session {session_id}: {e}")