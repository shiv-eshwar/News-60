#!/usr/bin/env python3
"""
Focused test for summarization endpoint only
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

async def test_summarize_detailed():
    """Detailed test of summarization endpoint"""
    print(f"Testing summarization endpoint at: {BASE_URL}/api/v1/summarize")
    print("=" * 80)
    
    timeout = aiohttp.ClientTimeout(total=30)
    
    async with aiohttp.ClientSession(timeout=timeout) as session:
        
        # Test data - realistic Nepali text (3-4 sentences)
        nepali_text = """काठमाडौं। नेपाल सरकारले आर्थिक वर्ष २०८१-८२ को बजेटमा शिक्षा क्षेत्रलाई उच्च प्राथमिकता दिएको छ। 
        शिक्षा मन्त्रालयका अनुसार यस वर्ष शिक्षा क्षेत्रमा ५० अर्ब रुपैयाँ बजेट विनियोजन गरिएको छ। 
        यो रकम अघिल्लो वर्षको तुलनामा २५ प्रतिशतले बढी हो। सरकारले गुणस्तरीय शिक्षा प्रदान गर्न यो निर्णय गरेको बताएको छ।"""
        
        # Test data - realistic English text (3-4 sentences)  
        english_text = """Kathmandu. The Nepal Stock Exchange (NEPSE) index gained 15.2 points to close at 2,847.3 points on Tuesday.
        Banking sector led the gains with most commercial banks posting positive returns during the trading session.
        A total of 8.2 million shares worth Rs 3.8 billion were traded across 298 companies.
        Market analysts expect the positive momentum to continue in the coming days."""
        
        print("\n🔍 TESTING NEPALI SUMMARIZATION")
        print("-" * 50)
        print(f"Input text: {nepali_text[:100]}...")
        print(f"Input length: {len(nepali_text.split())} words")
        
        nepali_payload = {
            "text": nepali_text,
            "lang": "np"
        }
        
        start_time = time.time()
        async with session.post(f"{BASE_URL}/api/v1/summarize", 
                               json=nepali_payload,
                               headers={'Content-Type': 'application/json'}) as response:
            end_time = time.time()
            response_time = (end_time - start_time) * 1000
            
            status_code = response.status
            body = await response.json()
            
            print(f"Status Code: {status_code}")
            print(f"Response Time: {response_time:.2f}ms")
            print(f"Response Body: {json.dumps(body, indent=2, ensure_ascii=False)}")
            
            if status_code == 200:
                actual_words = len(body['summary'].split())
                print(f"✅ Summary: {body['summary']}")
                print(f"✅ Provider: {body['provider']}")
                print(f"✅ Reported Words: {body['words']}")
                print(f"✅ Actual Words: {actual_words}")
                print(f"✅ Word Count Valid: {body['words'] <= 60 and body['words'] > 0}")
                print(f"✅ Word Count Accurate: {actual_words == body['words']}")
            else:
                print(f"❌ Request failed with status {status_code}")
        
        print("\n🔍 TESTING ENGLISH SUMMARIZATION")
        print("-" * 50)
        print(f"Input text: {english_text[:100]}...")
        print(f"Input length: {len(english_text.split())} words")
        
        english_payload = {
            "text": english_text,
            "lang": "en"
        }
        
        start_time = time.time()
        async with session.post(f"{BASE_URL}/api/v1/summarize", 
                               json=english_payload,
                               headers={'Content-Type': 'application/json'}) as response:
            end_time = time.time()
            response_time = (end_time - start_time) * 1000
            
            status_code = response.status
            body = await response.json()
            
            print(f"Status Code: {status_code}")
            print(f"Response Time: {response_time:.2f}ms")
            print(f"Response Body: {json.dumps(body, indent=2, ensure_ascii=False)}")
            
            if status_code == 200:
                actual_words = len(body['summary'].split())
                print(f"✅ Summary: {body['summary']}")
                print(f"✅ Provider: {body['provider']}")
                print(f"✅ Reported Words: {body['words']}")
                print(f"✅ Actual Words: {actual_words}")
                print(f"✅ Word Count Valid: {body['words'] <= 60 and body['words'] > 0}")
                print(f"✅ Word Count Accurate: {actual_words == body['words']}")
            else:
                print(f"❌ Request failed with status {status_code}")

if __name__ == "__main__":
    asyncio.run(test_summarize_detailed())