import asyncio
import os
import logging
import json
import httpx

import redis.asyncio as redis
from dotenv import load_dotenv

# Load environment variables from backend/.env
from pathlib import Path

ROOT_DIR = Path(__file__).parent.parent
load_dotenv(ROOT_DIR / '.env')

# --- Configuration ---
REDIS_URL = os.environ.get('REDIS_URL')
if not REDIS_URL:
    raise RuntimeError("REDIS_URL not configured in backend/.env")

ADMIN_INGEST_TOKEN = os.environ.get('ADMIN_INGEST_TOKEN')
if not ADMIN_INGEST_TOKEN:
    raise RuntimeError("ADMIN_INGEST_TOKEN not configured in backend/.env")

API_BASE_URL = os.environ.get('API_BASE_URL', 'http://127.0.0.1:8000')
INGEST_ENDPOINT = f"{API_BASE_URL}/api/v1/ingest"

STREAM_NAME = "scraped_articles_stream"
CONSUMER_GROUP_NAME = "ingestion_group"
CONSUMER_NAME = f"consumer-{os.getpid()}"

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


async def process_message(message_data: str):
    """Processes a single message by calling the ingest API."""
    try:
        article = json.loads(message_data)
        logger.info(f"Processing article: {article.get('title', 'N/A')[:50]}...")

        headers = {
            "X-Ingest-Token": ADMIN_INGEST_TOKEN,
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(INGEST_ENDPOINT, json=article, headers=headers)

            if response.status_code == 200:
                res_json = response.json()
                if res_json.get('duplicate'):
                    logger.info(f"Article '{article.get('title', 'N/A')[:50]}...' was a duplicate.")
                else:
                    logger.info(f"Successfully ingested article. ID: {res_json.get('id')}")
            else:
                logger.error(f"Failed to ingest article. Status: {response.status_code}, Response: {response.text}")

    except json.JSONDecodeError:
        logger.error("Failed to decode message JSON.")
    except httpx.RequestError as e:
        logger.error(f"HTTP request to ingest endpoint failed: {e}")
    except Exception as e:
        logger.error(f"An unexpected error occurred during message processing: {e}", exc_info=True)


async def main_loop():
    """The main consumer loop that reads from the Redis stream."""
    try:
        redis_client = redis.from_url(REDIS_URL, decode_responses=True)
        await redis_client.ping()
        logger.info("Successfully connected to Redis.")
    except Exception as e:
        logger.error(f"Could not connect to Redis at {REDIS_URL}. Exiting. Error: {e}")
        return

    # Create consumer group, ignore error if it already exists
    try:
        await redis_client.xgroup_create(STREAM_NAME, CONSUMER_GROUP_NAME, id='0', mkstream=True)
        logger.info(f"Created consumer group '{CONSUMER_GROUP_NAME}' for stream '{STREAM_NAME}'.")
    except redis.ResponseError as e:
        if "already exists" in str(e):
            logger.info(f"Consumer group '{CONSUMER_GROUP_NAME}' already exists.")
        else:
            raise

    logger.info(f"Consumer '{CONSUMER_NAME}' starting to listen to stream '{STREAM_NAME}'...")
    while True:
        try:
            # Read from the stream, block for up to 2 seconds
            response = await redis_client.xreadgroup(
                groupname=CONSUMER_GROUP_NAME,
                consumername=CONSUMER_NAME,
                streams={STREAM_NAME: '>'},
                count=1,
                block=2000
            )

            if not response:
                continue # Timeout, loop again

            # response is [[stream_name, [(message_id, {key: val})]]]
            stream_name, messages = response[0]
            message_id, data = messages[0]
            
            await process_message(data['data'])

            # Acknowledge the message was processed
            await redis_client.xack(STREAM_NAME, CONSUMER_GROUP_NAME, message_id)

        except Exception as e:
            logger.error(f"An error occurred in the main consumer loop: {e}", exc_info=True)
            # Wait a moment before retrying to avoid fast failure loops
            await asyncio.sleep(5)


if __name__ == "__main__":
    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        logger.info("Consumer shutting down gracefully.")
