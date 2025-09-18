import json
import asyncio
import logging
import os
import sys
from typing import Dict, Any

# Set up logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Import the real MCP server search function
from awslabs.aws_documentation_mcp_server.server_aws import search_documentation

class MockContext:
    """Mock context for MCP server."""
    async def error(self, message):
        logger.error(f'MCP Error: {message}')

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    AWS Lambda handler for AWS Documentation search API using real MCP server.
    """
    try:
        # Parse input parameters - handle both API Gateway and Function URL formats
        http_method = event.get('httpMethod', 'GET')
        query_params = event.get('queryStringParameters') or {}
        
        # Handle Function URL format
        if 'requestContext' in event and 'http' in event['requestContext']:
            http_method = event['requestContext']['http']['method']
        
        if http_method == 'GET':
            query = query_params.get('q', '')
            limit = int(query_params.get('limit', 5))
        elif http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            query = body.get('query', '')
            limit = int(body.get('limit', 5))
        else:
            return create_response(405, {'error': 'Method not allowed'})
        
        # Validate input
        if not query:
            return create_response(400, {'error': 'Query parameter q is required'})
        
        if limit < 1 or limit > 20:
            limit = 5  # Default limit
        
        # Run the real MCP server search function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            ctx = MockContext()
            mcp_results = loop.run_until_complete(search_documentation(ctx, search_phrase=query, limit=limit))
            
            # Convert MCP results to JSON-serializable format
            results = []
            for i, result in enumerate(mcp_results, 1):
                results.append({
                    'rank': result.rank_order,
                    'title': result.title,
                    'url': result.url,
                    'context': result.context if hasattr(result, 'context') and result.context else ''
                })
            
        finally:
            loop.close()
        
        # Format response
        response_data = {
            'query': query,
            'limit': limit,
            'results_count': len(results),
            'results': results,
            'source': 'AWS Documentation Search API'
        }
        
        return create_response(200, response_data)
        
    except Exception as e:
        logger.error(f'Lambda function error: {str(e)}', exc_info=True)
        return create_response(500, {
            'error': 'Internal server error',
            'message': str(e)
        })

def create_response(status_code: int, body: dict) -> dict:
    """Create a properly formatted Lambda response."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': json.dumps(body, indent=2)
    }