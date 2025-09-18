import json
import logging
import uuid
import urllib3
import urllib.parse
from typing import Dict, Any

# Set up logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

def lambda_handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    AWS Lambda handler using urllib3 for AWS Documentation search API.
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
        
        # Search using urllib3 (no async needed)
        results = search_aws_docs_sync(query, limit)
        
        # Format response
        response_data = {
            'query': query,
            'limit': limit,
            'results_count': len(results),
            'results': results,
            'source': 'Real AWS Documentation Search API (urllib3)'
        }
        
        return create_response(200, response_data)
        
    except Exception as e:
        logger.error(f'Lambda function error: {str(e)}', exc_info=True)
        return create_response(500, {
            'error': 'Internal server error',
            'message': str(e)
        })

def search_aws_docs_sync(query: str, limit: int = 5) -> list:
    """
    Search AWS documentation using urllib3 (synchronous).
    """
    try:
        session_id = str(uuid.uuid4())
        search_url = f"https://proxy.search.docs.aws.amazon.com/search?session={session_id}"
        
        # This is the exact payload format from the working MCP server
        payload = {
            'textQuery': {
                'input': query,
            },
            'contextAttributes': [{'key': 'domain', 'value': 'docs.aws.amazon.com'}],
            'acceptSuggestionBody': 'RawText',
            'locales': ['en_us'],
        }
        
        headers = {
            'Content-Type': 'application/json',
            'User-Agent': 'AWS-Docs-MCP-Server/1.0',
            'X-MCP-Session-Id': session_id,
        }
        
        logger.info(f'Searching AWS docs for: {query}')
        
        # Use urllib3 PoolManager
        http = urllib3.PoolManager()
        
        response = http.request(
            'POST',
            search_url,
            body=json.dumps(payload),
            headers=headers,
            timeout=30.0
        )
        
        if response.status == 200:
            data = json.loads(response.data.decode('utf-8'))
            results = []
            
            # Process suggestions using the exact format from working MCP server
            if 'suggestions' in data and data['suggestions']:
                for i, suggestion in enumerate(data['suggestions'][:limit]):
                    if 'textExcerptSuggestion' in suggestion:
                        text_suggestion = suggestion['textExcerptSuggestion']
                        context = None
                        
                        # Extract context using MCP server logic
                        metadata = text_suggestion.get('metadata', {})
                        if 'seo_abstract' in metadata:
                            context = metadata['seo_abstract']
                        elif 'abstract' in metadata:
                            context = metadata['abstract']
                        elif 'summary' in text_suggestion:
                            context = text_suggestion['summary']
                        elif 'suggestionBody' in text_suggestion:
                            context = text_suggestion['suggestionBody']
                        
                        result = {
                            'rank': i + 1,
                            'title': text_suggestion.get('title', ''),
                            'url': text_suggestion.get('link', ''),
                            'context': context or ''
                        }
                        results.append(result)
                    
                logger.info(f'Found {len(results)} real results from AWS API')
            else:
                logger.warning('No results found in AWS API response')
            
            return results
        else:
            logger.error(f'AWS API returned status {response.status}')
            return [{
                'rank': 1,
                'title': f'AWS API Error for "{query}"',
                'url': '',
                'context': f'HTTP {response.status}: {response.data.decode("utf-8")[:100]}'
            }]
            
    except Exception as e:
        logger.error(f'AWS search error: {str(e)}')
        return [{
            'rank': 1,
            'title': f'Search Error for "{query}"',
            'url': '',
            'context': f'Error: {str(e)}'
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