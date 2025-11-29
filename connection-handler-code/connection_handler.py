# lambda_handlers/connection_handler.py
import json
import logging
import boto3
import os
from utils.connection_store import store_connection, delete_connection
from utils.approval_store import store_approval_response  # NEW

logger = logging.getLogger()
logger.setLevel(logging.INFO)

lambda_client = boto3.client('lambda')
WORKER_LAMBDA_NAME = os.environ.get('WORKER_LAMBDA_NAME', 'swarm-worker')

def lambda_handler(event, context):
    """
    Connection Lambda: Handles WebSocket connections and invokes worker.
    Returns immediately (< 29 seconds).
    """
    
    route_key = event.get('requestContext', {}).get('routeKey')
    connection_id = event.get('requestContext', {}).get('connectionId')
    
    logger.info(f"Route: {route_key}, Connection: {connection_id}")
    
    # Handle connection establishment
    if route_key == '$connect':
        logger.info(f"Client connected: {connection_id}")
        return {'statusCode': 200, 'body': 'Connected'}
    
    # Handle disconnection
    elif route_key == '$disconnect':
        logger.info(f"Client disconnected: {connection_id}")
        delete_connection(connection_id)
        return {'statusCode': 200, 'body': 'Disconnected'}
    
    # Handle execute request
    elif route_key == 'execute':
        try:
            # Parse request body
            body = json.loads(event.get('body', '{}'))
            task = body.get('task')
            session_id = body.get('session_id')
            
            if not task or not session_id:
                return {
                    'statusCode': 400,
                    'body': json.dumps({'error': 'Missing task or session_id'})
                }
            
            # Store connection in DynamoDB
            store_connection(connection_id, session_id)
            
            # Get WebSocket endpoint URL
            domain_name = event['requestContext']['domainName']
            stage = event['requestContext']['stage']
            endpoint_url = f"https://{domain_name}/{stage}"
            
            # Invoke worker Lambda asynchronously
            payload = {
                'task': task,
                'session_id': session_id,
                'connection_id': connection_id,
                'endpoint_url': endpoint_url
            }
            
            logger.info(f"Invoking worker Lambda with session: {session_id}")
            
            lambda_client.invoke(
                FunctionName=WORKER_LAMBDA_NAME,
                InvocationType='Event',  # Async invocation
                Payload=json.dumps(payload)
            )
            
            # Return immediately
            return {
                'statusCode': 202,
                'body': json.dumps({
                    'message': 'Execution started',
                    'session_id': session_id
                })
            }
            
        except Exception as e:
            logger.error(f"Error handling execute: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'body': json.dumps({'error': str(e)})
            }
    
    # NEW: Handle approval response
    elif route_key == 'approve':
        try:
            body = json.loads(event.get('body', '{}'))
            approval_id = body.get('approval_id')
            approved = body.get('approved')
            feedback = body.get('feedback', '')
            
            if not approval_id or approved is None:
                return {
                    'statusCode': 400,
                    'body': json.dumps({'error': 'Missing approval_id or approved'})
                }
            
            logger.info(f"Received approval response: {approval_id} - {'approved' if approved else 'rejected'}")
            
            # Store approval response in DynamoDB
            store_approval_response(approval_id, approved, feedback, connection_id)
            
            return {
                'statusCode': 200,
                'body': json.dumps({'message': 'Approval received'})
            }
            
        except Exception as e:
            logger.error(f"Error handling approval: {e}", exc_info=True)
            return {
                'statusCode': 500,
                'body': json.dumps({'error': str(e)})
            }
    
    # Unknown route
    return {'statusCode': 400, 'body': 'Invalid route'}