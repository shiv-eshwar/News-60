#!/usr/bin/env python3
"""
Focused Summarization Endpoint Test
Tests POST /api/v1/summarize with detailed reporting
"""

import asyncio
import aiohttp
import json
import time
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

async def test_summarization():
    """Test summarization endpoint with detailed reporting"""
    print(f"🔍 Testing Summarization Endpoint")
    print(f"Base URL: {BASE_URL}")
    print("=" * 80)
    
    # Test data - realistic Nepali text
    nepali_text = """काठमाडौं। नेपाल सरकारले आर्थिक वर्ष २०८१-८२ को बजेटमा शिक्षा क्षेत्रलाई उच्च प्राथमिकता दिएको छ। 
    शिक्षा मन्त्रालयका अनुसार यस वर्ष शिक्षा क्षेत्रमा ५० अर्ब रुपैयाँ बजेट विनियोजन गरिएको छ। 
    यो रकम अघिल्लो वर्षको तुलनामा २५ प्रतिशतले बढी हो। सरकारले गुणस्तरीय शिक्षा प्रदान गर्न यो निर्णय गरेको बताएको छ।
    नयाँ बजेटमा प्राथमिक शिक्षादेखि उच्च शिक्षासम्मका सबै तहका लागि कार्यक्रम समावेश गरिएको छ।"""
    
    # Test data - realistic English text  
    english_text = """Kathmandu. The Nepal Stock Exchange (NEPSE) index gained 15.2 points to close at 2,847.3 points on Tuesday.
    Banking sector led the gains with most commercial banks posting positive returns during the trading session.
    A total of 8.2 million shares worth Rs 3.8 billion were traded across 298 companies.
    Market analysts expect the positive momentum to continue in the coming days due to improved investor sentiment and strong quarterly earnings reports."""
    
    timeout = aiohttp.ClientTimeout(total=30)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        
        # Test Nepali summarization
        print("\n🇳🇵 Testing Nepali Summarization")
        print("-" * 50)
        
        nepali_payload = {
            "text": nepali_text,
            "lang": "np"
        }
        
        start_time = time.time()
        async with session.post(f"{BASE_URL}/api/v1/summarize", 
                               json=nepali_payload,
                               headers={'Content-Type': 'application/json'}) as response:
            end_time = time.time()
            nepali_response_time = (end_time - start_time) * 1000
            
            nepali_body = await response.json()
            
            print(f"Status Code: {response.status}")
            print(f"Response Time: {nepali_response_time:.1f}ms")
            print(f"Provider: {nepali_body.get('provider', 'N/A')}")
            print(f"Reported Words: {nepali_body.get('words', 'N/A')}")
            
            if 'summary' in nepali_body:
                actual_words = len(nepali_body['summary'].split())
                print(f"Actual Words: {actual_words}")
                print(f"Word Count Match: {actual_words == nepali_body.get('words', 0)}")
                print(f"Within 60 Word Limit: {actual_words <= 60}")
                print(f"Summary: {nepali_body['summary']}")
            else:
                print(f"Error: {nepali_body}")
        
        # Test English summarization
        print("\n🇺🇸 Testing English Summarization")
        print("-" * 50)
        
        english_payload = {
            "text": english_text,
            "lang": "en"
        }
        
        start_time = time.time()
        async with session.post(f"{BASE_URL}/api/v1/summarize",
                               json=english_payload,
                               headers={'Content-Type': 'application/json'}) as response:
            end_time = time.time()
            english_response_time = (end_time - start_time) * 1000
            
            english_body = await response.json()
            
            print(f"Status Code: {response.status}")
            print(f"Response Time: {english_response_time:.1f}ms")
            print(f"Provider: {english_body.get('provider', 'N/A')}")
            print(f"Reported Words: {english_body.get('words', 'N/A')}")
            
            if 'summary' in english_body:
                actual_words = len(english_body['summary'].split())
                print(f"Actual Words: {actual_words}")
                print(f"Word Count Match: {actual_words == english_body.get('words', 0)}")
                print(f"Within 60 Word Limit: {actual_words <= 60}")
                print(f"Summary: {english_body['summary']}")
            else:
                print(f"Error: {english_body}")
        
        # Summary
        print("\n" + "=" * 80)
        print("📊 SUMMARIZATION TEST RESULTS")
        print("=" * 80)
        
        nepali_success = (response.status == 200 and 'summary' in nepali_body and 
                         nepali_body.get('provider') in ['google-gemini', 'fallback-extractive'] and
                         nepali_body.get('words', 0) <= 60)
        
        english_success = (response.status == 200 and 'summary' in english_body and 
                          english_body.get('provider') in ['google-gemini', 'fallback-extractive'] and
                          english_body.get('words', 0) <= 60)
        
        print(f"✅ Nepali Test: {'PASS' if nepali_success else 'FAIL'}")
        print(f"✅ English Test: {'PASS' if english_success else 'FAIL'}")
        print(f"⏱️  Nepali Response Time: {nepali_response_time:.1f}ms")
        print(f"⏱️  English Response Time: {english_response_time:.1f}ms")
        
        # Check if Google Gemini is working
        nepali_provider = nepali_body.get('provider', '')
        english_provider = english_body.get('provider', '')
        
        if nepali_provider == 'google-gemini' or english_provider == 'google-gemini':
            print("🎉 Google Gemini API is now working!")
        else:
            print("⚠️  Still using fallback provider - Google Gemini may be disabled")
            
        return nepali_success and english_success

if __name__ == "__main__":
    success = asyncio.run(test_summarization())
    exit(0 if success else 1)