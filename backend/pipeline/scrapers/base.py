import asyncio
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any
import httpx
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)


class Scraper(ABC):
    """Abstract base class for a news scraper."""

    def __init__(self, source_name: str, base_url: str):
        self.source_name = source_name
        self.base_url = base_url
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }

    async def fetch_html(self, url: str) -> Optional[str]:
        """Fetches HTML content from a URL."""
        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                response = await client.get(url, headers=self.headers)
                response.raise_for_status()
                return response.text
        except httpx.RequestError as e:
            logger.error(f"Error fetching {url} for {self.source_name}: {e}")
            return None

    def parse_html(self, html: str) -> BeautifulSoup:
        """Parses HTML content using BeautifulSoup."""
        return BeautifulSoup(html, "lxml")

    @abstractmethod
    async def get_article_urls(self) -> List[str]:
        """
        Fetches the main page and extracts URLs for individual articles.
        Should return a list of absolute URLs.
        """
        pass

    @abstractmethod
    async def extract_article_data(self, url: str) -> Optional[Dict[str, Any]]:
        """
        Extracts structured data from a single article page.
        Returns a dictionary with keys like 'title', 'full_text', 'image_url', etc.
        """
        pass

    async def scrape(self) -> List[Dict[str, Any]]:
        """
        Orchestrates the scraping process:
        1. Gets all article URLs.
        2. For each URL, extracts the article data.
        Returns a list of successfully scraped article data dictionaries.
        """
        article_urls = await self.get_article_urls()
        if not article_urls:
            logger.warning(f"No article URLs found for {self.source_name}.")
            return []

        tasks = [self.extract_article_data(url) for url in article_urls]
        results = await asyncio.gather(*tasks)

        # Filter out None results from failed extractions
        scraped_articles = [res for res in results if res is not None]
        logger.info(f"Successfully scraped {len(scraped_articles)}/{len(article_urls)} articles from {self.source_name}.")
        return scraped_articles
