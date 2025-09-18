import json
import asyncio
import logging
import uuid
import httpx
from typing import Dict, Any

# Set up logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    AWS Lambda handler for AWS Documentation search API - Minimal version with real AWS API.
    """
    try:
        # Parse input parameters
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
            limit = 5
        
        # Run the real AWS search
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            results = loop.run_until_complete(search_aws_docs_real(query, limit))
        finally:
            loop.close()
        
        # Format response
        response_data = {
            'query': query,
            'limit': limit,
            'results_count': len(results),
            'results': results,
            'source': 'Real AWS Documentation Search API'
        }
        
        return create_response(200, response_data)
        
    except Exception as e:
        logger.error(f'Lambda function error: {str(e)}', exc_info=True)
        return create_response(500, {
            'error': 'Internal server error',
            'message': str(e)
        })

async def search_aws_docs_real(query: str, limit: int = 5) -> list:
    """
    Search AWS documentation using the real AWS search API.
    This is a simplified version of the MCP server search function.
    """
    try:
        session_id = str(uuid.uuid4())
        search_url = f"https://proxy.search.docs.aws.amazon.com/search?session={session_id}"
        
        # This is the exact payload format used by the working MCP server
        payload = {
            "searchKeywords": query,
            "limit": limit,
            "searchScope": "aws_documentation"
        }
        
        headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'AWS-Docs-MCP-Server/1.0'
        }
        
        logger.info(f'Searching AWS docs for: {query}')
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(search_url, json=payload, headers=headers)
            response.raise_for_status()
            
            data = response.json()
            results = []
            
            if 'results' in data and data['results']:
                for i, item in enumerate(data['results'][:limit], 1):
                    result = {
                        'rank': i,
                        'title': item.get('title', ''),
                        'url': item.get('url', ''),
                        'context': item.get('context', '')
                    }
                    results.append(result)
                    
                logger.info(f'Found {len(results)} results')
            else:
                logger.warning('No results found in API response')
            
            return results
            
    except Exception as e:
        logger.error(f'Real AWS search error: {str(e)}')
        # Return an error result instead of mock data
        return [{
            'rank': 1,
            'title': f'Error searching for "{query}"',
            'url': '',
            'context': f'Search failed: {str(e)}'
        }]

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