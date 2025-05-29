#!/usr/bin/env python3
"""
Backend API Testing Script for News60 Nepal
Tests all backend endpoints via frontend ingress rules (/api routes)
"""

import asyncio
import aiohttp
import json
import time
from typing import Dict, Any, Optional
import os
from pathlib import Path

# Load frontend URL from .env
def load_frontend_url():
    frontend_env_path = Path("/app/frontend/.env")
    if not frontend_env_path.exists():
        raise RuntimeError("Frontend .env file not found")
    
    with open(frontend_env_path, 'r') as f:
        for line in f:
            if line.startswith('REACT_APP_BACKEND_URL='):
                return line.split('=', 1)[1].strip()
    
    raise RuntimeError("REACT_APP_BACKEND_URL not found in frontend/.env")

BASE_URL = load_frontend_url()
print(f"Testing backend via: {BASE_URL}")

class APITester:
    def __init__(self):
        self.session = None
        self.results = []
        
    async def __aenter__(self):
        timeout = aiohttp.ClientTimeout(total=30)
        self.session = aiohttp.ClientSession(timeout=timeout)
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    def log_result(self, test_name: str, success: bool, details: Dict[str, Any]):
        """Log test result"""
        result = {
            'test': test_name,
            'success': success,
            'details': details
        }
        self.results.append(result)
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if not success:
            print(f"   Error: {details.get('error', 'Unknown error')}")
        
    async def make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """Make HTTP request and return response details"""
        url = f"{BASE_URL}{endpoint}"
        start_time = time.time()
        
        try:
            async with self.session.request(method, url, **kwargs) as response:
                end_time = time.time()
                response_time = (end_time - start_time) * 1000  # ms
                
                try:
                    body = await response.json()
                except:
                    body = await response.text()
                
                return {
                    'status_code': response.status,
                    'body': body,
                    'response_time_ms': response_time,
                    'headers': dict(response.headers),
                    'url': url
                }
        except Exception as e:
            end_time = time.time()
            response_time = (end_time - start_time) * 1000
            return {
                'status_code': 0,
                'body': None,
                'response_time_ms': response_time,
                'error': str(e),
                'url': url
            }
    
    async def test_health_endpoint(self):
        """Test /api/health endpoint"""
        print("\n=== Testing Health Endpoint ===")
        
        response = await self.make_request('GET', '/api/health')
        
        success = (
            response['status_code'] == 200 and
            isinstance(response['body'], dict) and
            'status' in response['body']
        )
        
        details = {
            'status_code': response['status_code'],
            'response_time_ms': response['response_time_ms'],
            'body': response['body']
        }
        
        if not success:
            details['error'] = f"Expected 200 with status field, got {response['status_code']}"
            
        self.log_result("Health Endpoint", success, details)
        return success
    
    async def test_categories_endpoint(self):
        """Test /api/v1/categories endpoint with both languages"""
        print("\n=== Testing Categories Endpoint ===")
        
        # Test Nepali categories
        response_np = await self.make_request('GET', '/api/v1/categories?lang=np')
        
        success_np = (
            response_np['status_code'] == 200 and
            isinstance(response_np['body'], dict) and
            'items' in response_np['body'] and
            isinstance(response_np['body']['items'], list) and
            len(response_np['body']['items']) > 0
        )
        
        details_np = {
            'status_code': response_np['status_code'],
            'response_time_ms': response_np['response_time_ms'],
            'items_count': len(response_np['body']['items']) if success_np else 0,
            'sample_item': response_np['body']['items'][0] if success_np else None
        }
        
        if not success_np:
            details_np['error'] = f"Expected 200 with items array, got {response_np['status_code']}"
            details_np['body'] = response_np['body']
            
        self.log_result("Categories (Nepali)", success_np, details_np)
        
        # Test English categories
        response_en = await self.make_request('GET', '/api/v1/categories?lang=en')
        
        success_en = (
            response_en['status_code'] == 200 and
            isinstance(response_en['body'], dict) and
            'items' in response_en['body'] and
            isinstance(response_en['body']['items'], list) and
            len(response_en['body']['items']) > 0
        )
        
        details_en = {
            'status_code': response_en['status_code'],
            'response_time_ms': response_en['response_time_ms'],
            'items_count': len(response_en['body']['items']) if success_en else 0,
            'sample_item': response_en['body']['items'][0] if success_en else None
        }
        
        if not success_en:
            details_en['error'] = f"Expected 200 with items array, got {response_en['status_code']}"
            details_en['body'] = response_en['body']
            
        self.log_result("Categories (English)", success_en, details_en)
        
        return success_np and success_en
    
    async def test_news_feed_endpoint(self):
        """Test /api/v1/news endpoint with pagination"""
        print("\n=== Testing News Feed Endpoint ===")
        
        # Test initial request
        response1 = await self.make_request('GET', '/api/v1/news?category=top&lang=np&limit=2')
        
        success1 = (
            response1['status_code'] == 200 and
            isinstance(response1['body'], dict) and
            'items' in response1['body'] and
            isinstance(response1['body']['items'], list)
        )
        
        details1 = {
            'status_code': response1['status_code'],
            'response_time_ms': response1['response_time_ms'],
            'items_count': len(response1['body']['items']) if success1 else 0,
            'has_next_cursor': 'nextCursor' in response1['body'] if success1 else False,
            'next_cursor': response1['body'].get('nextCursor') if success1 else None
        }
        
        if success1 and len(response1['body']['items']) > 0:
            details1['sample_item'] = {
                'id': response1['body']['items'][0].get('id'),
                'title': response1['body']['items'][0].get('title', '')[:50] + '...',
                'has_required_fields': all(field in response1['body']['items'][0] for field in ['id', 'title', 'summary_60_words'])
            }
        
        if not success1:
            details1['error'] = f"Expected 200 with items array, got {response1['status_code']}"
            details1['body'] = response1['body']
            
        self.log_result("News Feed (Initial)", success1, details1)
        
        # Test pagination if cursor exists
        pagination_success = True
        if success1 and response1['body'].get('nextCursor'):
            cursor = response1['body']['nextCursor']
            response2 = await self.make_request('GET', f'/api/v1/news?category=top&lang=np&limit=2&cursor={cursor}')
            
            pagination_success = (
                response2['status_code'] == 200 and
                isinstance(response2['body'], dict) and
                'items' in response2['body'] and
                isinstance(response2['body']['items'], list)
            )
            
            details2 = {
                'status_code': response2['status_code'],
                'response_time_ms': response2['response_time_ms'],
                'items_count': len(response2['body']['items']) if pagination_success else 0,
                'cursor_used': cursor
            }
            
            if not pagination_success:
                details2['error'] = f"Pagination failed, got {response2['status_code']}"
                details2['body'] = response2['body']
                
            self.log_result("News Feed (Pagination)", pagination_success, details2)
        else:
            self.log_result("News Feed (Pagination)", True, {'note': 'No cursor available for pagination test'})
        
        return success1 and pagination_success
    
    async def test_article_detail_endpoint(self):
        """Test /api/v1/article/{id} endpoint with caching"""
        print("\n=== Testing Article Detail Endpoint ===")
        
        # First get an article ID from news feed
        news_response = await self.make_request('GET', '/api/v1/news?category=top&lang=np&limit=1')
        
        if (news_response['status_code'] != 200 or 
            not isinstance(news_response['body'], dict) or
            'items' not in news_response['body'] or
            len(news_response['body']['items']) == 0):
            
            self.log_result("Article Detail", False, {
                'error': 'Could not get article ID from news feed',
                'news_response': news_response
            })
            return False
        
        article_id = news_response['body']['items'][0]['id']
        
        # First request (should hit database)
        response1 = await self.make_request('GET', f'/api/v1/article/{article_id}')
        
        success1 = (
            response1['status_code'] == 200 and
            isinstance(response1['body'], dict) and
            'id' in response1['body'] and
            'title' in response1['body'] and
            'summary_60_words' in response1['body']
        )
        
        details1 = {
            'status_code': response1['status_code'],
            'response_time_ms': response1['response_time_ms'],
            'article_id': article_id,
            'has_required_fields': success1
        }
        
        if success1:
            details1['title'] = response1['body']['title'][:50] + '...'
        else:
            details1['error'] = f"Expected 200 with article data, got {response1['status_code']}"
            details1['body'] = response1['body']
            
        self.log_result("Article Detail (First Call)", success1, details1)
        
        if not success1:
            return False
        
        # Second request (should hit cache and be faster)
        await asyncio.sleep(0.1)  # Small delay
        response2 = await self.make_request('GET', f'/api/v1/article/{article_id}')
        
        success2 = (
            response2['status_code'] == 200 and
            isinstance(response2['body'], dict) and
            response2['body']['id'] == response1['body']['id']
        )
        
        # Check if second call is faster (cache hit)
        cache_hit_likely = response2['response_time_ms'] < response1['response_time_ms']
        
        details2 = {
            'status_code': response2['status_code'],
            'response_time_ms': response2['response_time_ms'],
            'first_call_time_ms': response1['response_time_ms'],
            'cache_hit_likely': cache_hit_likely,
            'time_difference_ms': response1['response_time_ms'] - response2['response_time_ms']
        }
        
        if not success2:
            details2['error'] = f"Second call failed, got {response2['status_code']}"
            details2['body'] = response2['body']
            
        self.log_result("Article Detail (Second Call - Cache)", success2, details2)
        
        return success1 and success2
    
    async def test_summarize_endpoint(self):
        """Test /api/v1/summarize endpoint with Nepali and English text"""
        print("\n=== Testing Summarize Endpoint ===")
        
        # Test data - realistic Nepali text (3-4 sentences)
        nepali_text = """काठमाडौं। नेपाल सरकारले आर्थिक वर्ष २०८१-८२ को बजेटमा शिक्षा क्षेत्रलाई उच्च प्राथमिकता दिएको छ। 
        शिक्षा मन्त्रालयका अनुसार यस वर्ष शिक्षा क्षेत्रमा ५० अर्ब रुपैयाँ बजेट विनियोजन गरिएको छ। 
        यो रकम अघिल्लो वर्षको तुलनामा २५ प्रतिशतले बढी हो। सरकारले गुणस्तरीय शिक्षा प्रदान गर्न यो निर्णय गरेको बताएको छ।"""
        
        # Test data - realistic English text (3-4 sentences)  
        english_text = """Kathmandu. The Nepal Stock Exchange (NEPSE) index gained 15.2 points to close at 2,847.3 points on Tuesday.
        Banking sector led the gains with most commercial banks posting positive returns during the trading session.
        A total of 8.2 million shares worth Rs 3.8 billion were traded across 298 companies.
        Market analysts expect the positive momentum to continue in the coming days."""
        
        # Test Nepali summarization
        nepali_payload = {
            "text": nepali_text,
            "lang": "np"
        }
        
        response_np = await self.make_request('POST', '/api/v1/summarize', 
                                            json=nepali_payload,
                                            headers={'Content-Type': 'application/json'})
        
        success_np = (
            response_np['status_code'] == 200 and
            isinstance(response_np['body'], dict) and
            'summary' in response_np['body'] and
            'provider' in response_np['body'] and
            'words' in response_np['body']
        )
        
        # Validate response schema and word count
        word_count_valid_np = False
        provider_valid_np = False
        if success_np:
            word_count_valid_np = (
                isinstance(response_np['body']['words'], int) and
                response_np['body']['words'] <= 60 and
                response_np['body']['words'] > 0
            )
            provider_valid_np = response_np['body']['provider'] in ['google-gemini', 'fallback-extractive']
            
            # Verify actual word count matches reported count
            actual_words = len(response_np['body']['summary'].split())
            word_count_accurate_np = actual_words == response_np['body']['words']
        
        details_np = {
            'status_code': response_np['status_code'],
            'response_time_ms': response_np['response_time_ms'],
            'provider': response_np['body'].get('provider') if success_np else None,
            'reported_words': response_np['body'].get('words') if success_np else None,
            'actual_words': len(response_np['body']['summary'].split()) if success_np else None,
            'word_count_valid': word_count_valid_np,
            'provider_valid': provider_valid_np,
            'summary_preview': response_np['body']['summary'][:100] + '...' if success_np else None
        }
        
        if not success_np:
            details_np['error'] = f"Expected 200 with summary/provider/words, got {response_np['status_code']}"
            details_np['body'] = response_np['body']
        elif not word_count_valid_np:
            details_np['error'] = f"Word count invalid: {response_np['body']['words']} (should be 1-60)"
        elif not provider_valid_np:
            details_np['error'] = f"Invalid provider: {response_np['body']['provider']}"
            
        final_success_np = success_np and word_count_valid_np and provider_valid_np
        self.log_result("Summarize (Nepali)", final_success_np, details_np)
        
        # Test English summarization
        english_payload = {
            "text": english_text,
            "lang": "en"
        }
        
        response_en = await self.make_request('POST', '/api/v1/summarize',
                                            json=english_payload,
                                            headers={'Content-Type': 'application/json'})
        
        success_en = (
            response_en['status_code'] == 200 and
            isinstance(response_en['body'], dict) and
            'summary' in response_en['body'] and
            'provider' in response_en['body'] and
            'words' in response_en['body']
        )
        
        # Validate response schema and word count
        word_count_valid_en = False
        provider_valid_en = False
        if success_en:
            word_count_valid_en = (
                isinstance(response_en['body']['words'], int) and
                response_en['body']['words'] <= 60 and
                response_en['body']['words'] > 0
            )
            provider_valid_en = response_en['body']['provider'] in ['google-gemini', 'fallback-extractive']
            
            # Verify actual word count matches reported count
            actual_words = len(response_en['body']['summary'].split())
            word_count_accurate_en = actual_words == response_en['body']['words']
        
        details_en = {
            'status_code': response_en['status_code'],
            'response_time_ms': response_en['response_time_ms'],
            'provider': response_en['body'].get('provider') if success_en else None,
            'reported_words': response_en['body'].get('words') if success_en else None,
            'actual_words': len(response_en['body']['summary'].split()) if success_en else None,
            'word_count_valid': word_count_valid_en,
            'provider_valid': provider_valid_en,
            'summary_preview': response_en['body']['summary'][:100] + '...' if success_en else None
        }
        
        if not success_en:
            details_en['error'] = f"Expected 200 with summary/provider/words, got {response_en['status_code']}"
            details_en['body'] = response_en['body']
        elif not word_count_valid_en:
            details_en['error'] = f"Word count invalid: {response_en['body']['words']} (should be 1-60)"
        elif not provider_valid_en:
            details_en['error'] = f"Invalid provider: {response_en['body']['provider']}"
            
        final_success_en = success_en and word_count_valid_en and provider_valid_en
        self.log_result("Summarize (English)", final_success_en, details_en)
        
        return final_success_np and final_success_en
    
    async def test_cors(self):
        """Test CORS headers"""
        print("\n=== Testing CORS ===")
        
        response = await self.make_request('OPTIONS', '/api/health')
        
        cors_headers = {
            'access-control-allow-origin': response['headers'].get('access-control-allow-origin'),
            'access-control-allow-methods': response['headers'].get('access-control-allow-methods'),
            'access-control-allow-headers': response['headers'].get('access-control-allow-headers')
        }
        
        success = (
            response['status_code'] in [200, 204] and
            'access-control-allow-origin' in response['headers']
        )
        
        details = {
            'status_code': response['status_code'],
            'cors_headers': cors_headers,
            'all_headers': dict(response['headers'])
        }
        
        if not success:
            details['error'] = f"CORS headers missing or invalid, status: {response['status_code']}"
            
        self.log_result("CORS Headers", success, details)
        return success
    
    async def run_all_tests(self):
        """Run all backend tests"""
        print(f"🚀 Starting Backend API Tests")
        print(f"Base URL: {BASE_URL}")
        print("=" * 60)
        
        test_results = []
        
        # Run all tests
        test_results.append(await self.test_health_endpoint())
        test_results.append(await self.test_categories_endpoint())
        test_results.append(await self.test_news_feed_endpoint())
        test_results.append(await self.test_article_detail_endpoint())
        test_results.append(await self.test_summarize_endpoint())
        test_results.append(await self.test_cors())
        
        # Summary
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        
        passed = sum(test_results)
        total = len(test_results)
        
        for result in self.results:
            status = "✅" if result['success'] else "❌"
            print(f"{status} {result['test']}")
            if not result['success'] and 'error' in result['details']:
                print(f"   └─ {result['details']['error']}")
        
        print(f"\nOverall: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 All tests passed!")
            return True
        else:
            print(f"⚠️  {total - passed} tests failed")
            return False

async def main():
    """Main test runner"""
    try:
        async with APITester() as tester:
            success = await tester.run_all_tests()
            return success
    except Exception as e:
        print(f"❌ Test runner failed: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    exit(0 if success else 1)