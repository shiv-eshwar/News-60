import asyncio
import os
import logging
import json
from typing import List

import redis.asyncio as redis
from dotenv import load_dotenv

# It's important to load .env before other imports to ensure environment is set up
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / '.env')

from scrapers.base import Scraper
from scrapers.ekantipur import EkantipurScraper
from scrapers.onlinekhabar import OnlinekhabarScraper
from scrapers.setopati import SetopatiScraper

# --- Configuration ---
REDIS_URL = os.environ.get('REDIS_URL')
if not REDIS_URL:
    raise RuntimeError("REDIS_URL not configured in backend/.env")

STREAM_NAME = "scraped_articles_stream"
SCRAPE_INTERVAL_MINUTES = 15

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def run_scraper_and_publish(redis_client: redis.Redis, scraper: Scraper):
    """Runs a single scraper and publishes its findings to the Redis stream."""
    logger.info(f"Starting scrape for {scraper.source_name}...")
    try:
        articles = await scraper.scrape()
        if not articles:
            logger.info(f"No new articles found for {scraper.source_name}.")
            return

        published_count = 0
        for article in articles:
            # The message must be a dictionary of bytes or strings
            article_payload = {k: str(v) for k, v in article.items() if v is not None}
            await redis_client.xadd(STREAM_NAME, {"data": json.dumps(article_payload)})
            published_count += 1

        logger.info(f"Published {published_count} articles from {scraper.source_name} to stream '{STREAM_NAME}'.")

    except Exception as e:
        logger.error(f"An error occurred during scraping or publishing for {scraper.source_name}: {e}", exc_info=True)


async def main_loop():
    """The main worker loop that periodically runs all scrapers."""
    try:
        redis_client = redis.from_url(REDIS_URL, decode_responses=True)
        await redis_client.ping() # Verify connection
        logger.info("Successfully connected to Redis.")
    except Exception as e:
        logger.error(f"Could not connect to Redis at {REDIS_URL}. Exiting. Error: {e}")
        return

    # List of all scrapers to be run
    # List of all scrapers to be run
    scrapers: List[Scraper] = [
        EkantipurScraper(),
        OnlinekhabarScraper(),
        SetopatiScraper(),
    ]

    while True:
        logger.info("--- Starting new scraping cycle ---")
        
        # Run all scrapers concurrently
        tasks = [run_scraper_and_publish(redis_client, s) for s in scrapers]
        await asyncio.gather(*tasks)

        logger.info(f"--- Scraping cycle finished. Waiting for {SCRAPE_INTERVAL_MINUTES} minutes. ---")
        await asyncio.sleep(SCRAPE_INTERVAL_MINUTES * 60)


if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        logger.info("Worker shutting down gracefully.")
