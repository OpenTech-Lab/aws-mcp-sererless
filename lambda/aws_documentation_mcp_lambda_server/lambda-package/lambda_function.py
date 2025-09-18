import json
import asyncio
import logging
from typing import Dict, Any
from awslabs.aws_documentation_mcp_server.server_aws import search_documentation

# Set up logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

class MockContext:
    """Mock context for testing."""
    async def error(self, message):
        logger.error(f'AWS Docs MCP Error: {message}')

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    AWS Lambda handler for AWS Documentation search API.
    
    Expected API Gateway event format:
    GET /search?q=search_term&limit=5
    POST /search with JSON body: {"query": "search_term", "limit": 5}
    """
    try:
        # Parse input parameters
        http_method = event.get('httpMethod', 'GET')
        query_params = event.get('queryStringParameters') or {}
        
        if http_method == 'GET':
            query = query_params.get('q', '')
            limit = int(query_params.get('limit', 5))
        elif http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            query = body.get('query', '')
            limit = int(body.get('limit', 5))
        else:
            return {
                'statusCode': 405,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
                    'Access-Control-Allow-Headers': 'Content-Type'
                },
                'body': json.dumps({'error': 'Method not allowed'})
            }
        
        # Validate input
        if not query:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Query parameter is required'})
            }
        
        if limit < 1 or limit > 20:
            limit = 5  # Default limit
        
        # Run the async search function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            results = loop.run_until_complete(search_aws_documentation(query, limit))
        finally:
            loop.close()
        
        # Format response
        response_data = {
            'query': query,
            'limit': limit,
            'results_count': len(results),
            'results': results
        }
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
                'Access-Control-Allow-Headers': 'Content-Type'
            },
            'body': json.dumps(response_data, indent=2)
        }
        
    except Exception as e:
        logger.error(f'Lambda function error: {str(e)}', exc_info=True)
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }

async def search_aws_documentation(query: str, limit: int = 5) -> list:
    """
    Search AWS documentation and return formatted results.
    """
    ctx = MockContext()
    results = await search_documentation(ctx, search_phrase=query, limit=limit)
    
    # Convert results to JSON-serializable format
    formatted_results = []
    for result in results:
        formatted_results.append({
            'rank': result.rank_order,
            'title': result.title,
            'url': result.url,
            'context': result.context if hasattr(result, 'context') else None
        })
    
    return formatted_results

# Handle OPTIONS requests for CORS
def handle_options():
    """Handle preflight CORS requests."""
    return {
        'statusCode': 200,
        'headers': {
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        },
        'body': ''
    }