# utils/connection_store.py
import boto3
import logging
from datetime import datetime

logger = logging.getLogger(__name__)
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('SwarmWebSocketConnections')

def store_connection(connection_id: str, session_id: str):
    """Store WebSocket connection in DynamoDB"""
    try:
        table.put_item(
            Item={
                'connection_id': connection_id,
                'session_id': session_id,
                'connected_at': datetime.now().isoformat(),
                'ttl': int(datetime.now().timestamp()) + 3600  # 1 hour TTL
            }
        )
        logger.info(f"Stored connection: {connection_id} for session: {session_id}")
    except Exception as e:
        logger.error(f"Error storing connection: {e}")
        raise

def get_connection_by_session(session_id: str):
    """Get connection_id by session_id"""
    try:
        response = table.query(
            IndexName='session_id-index',
            KeyConditionExpression='session_id = :sid',
            ExpressionAttributeValues={':sid': session_id}
        )
        items = response.get('Items', [])
        if items:
            return items[0]['connection_id']
        return None
    except Exception as e:
        logger.error(f"Error getting connection: {e}")
        return None

def delete_connection(connection_id: str):
    """Remove connection from DynamoDB"""
    try:
        table.delete_item(Key={'connection_id': connection_id})
        logger.info(f"Deleted connection: {connection_id}")
    except Exception as e:
        logger.error(f"Error deleting connection: {e}")