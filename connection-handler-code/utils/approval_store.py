# utils/approval_store.py
import boto3
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('SwarmApprovals')

def store_approval_request(
    approval_id: str,
    session_id: str,
    agent_name: str,
    message: str,
    context: dict,
    iteration: int
):
    """Store approval request in DynamoDB"""
    try:
        table.put_item(
            Item={
                'approval_id': approval_id,
                'session_id': session_id,
                'agent': agent_name,
                'message': message,
                'context': context or {},
                'iteration': iteration,
                'status': 'pending',
                'created_at': datetime.now().isoformat(),
                'ttl': int(datetime.now().timestamp()) + 600  # 10 min TTL
            }
        )
        logger.info(f"Stored approval request: {approval_id} for {agent_name}")
    except Exception as e:
        logger.error(f"Error storing approval request: {e}")
        raise


def store_approval_response(
    approval_id: str,
    approved: bool,
    feedback: str,
    connection_id: str
):
    """Store user's approval response in DynamoDB"""
    try:
        table.update_item(
            Key={'approval_id': approval_id},
            UpdateExpression='SET approved = :approved, feedback = :feedback, connection_id = :conn, responded_at = :timestamp, #status = :status',
            ExpressionAttributeNames={
                '#status': 'status'
            },
            ExpressionAttributeValues={
                ':approved': approved,
                ':feedback': feedback or '',
                ':conn': connection_id,
                ':timestamp': datetime.now().isoformat(),
                ':status': 'responded'
            }
        )
        logger.info(f"Stored approval response: {approval_id} - {'approved' if approved else 'rejected'}")
    except Exception as e:
        logger.error(f"Error storing approval response: {e}")
        raise


def get_approval_response(approval_id: str) -> dict:
    """Get approval response from DynamoDB"""
    try:
        response = table.get_item(Key={'approval_id': approval_id})
        item = response.get('Item')
        
        if item and item.get('status') == 'responded':
            return {
                'approved': item.get('approved', False),
                'feedback': item.get('feedback', ''),
                'timestamp': item.get('responded_at', ''),
                'agent': item.get('agent', '')
            }
        
        return None
        
    except Exception as e:
        logger.error(f"Error getting approval response: {e}")
        return None


def get_session_approvals(session_id: str) -> list:
    """Get all approval requests for a session"""
    try:
        response = table.query(
            IndexName='session_id-index',
            KeyConditionExpression='session_id = :sid',
            ExpressionAttributeValues={':sid': session_id}
        )
        return response.get('Items', [])
    except Exception as e:
        logger.error(f"Error getting session approvals: {e}")
        return []