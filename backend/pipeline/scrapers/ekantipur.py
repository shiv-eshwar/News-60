import asyncio
from typing import List, Dict, Optional, Any
from urllib.parse import urljoin

from backend.pipeline.scrapers.base import Scraper, logger


class EkantipurScraper(Scraper):
    """Scraper for Ekantipur news."""

    def __init__(self):
        super().__init__("ekantipur", "https://ekantipur.com")

    async def get_article_urls(self) -> List[str]:
        """Fetches main and category pages to extract a larger set of article URLs."""
        urls = set()
        # Pages to scrape: homepage + key categories
        pages_to_scrape = [
            self.base_url,
            urljoin(self.base_url, "news"),      # Latest News
            urljoin(self.base_url, "business"),  # Business
        ]

        # Create a list of tasks to fetch all pages concurrently
        fetch_tasks = [self.fetch_html(page_url) for page_url in pages_to_scrape]
        html_contents = await asyncio.gather(*fetch_tasks)

        for html in html_contents:
            if not html:
                continue

            soup = self.parse_html(html)
            # Find links within common article list containers
            for a_tag in soup.select("article.normal-news-list--item > a, .special-news-list article a, .category-news-list > .item > a"):
                href = a_tag.get("href")
                # Ensure it's a valid article link and not something else
                if href and href.startswith("/") and "/video/" not in href:
                    full_url = urljoin(self.base_url, href)
                    urls.add(full_url)

        logger.info(f"Found {len(urls)} unique article URLs from {self.source_name}.")
        return list(urls)

    async def extract_article_data(self, url: str) -> Optional[Dict[str, Any]]:
        """Extracts structured data from a single article page."""
        html = await self.fetch_html(url)
        if not html:
            return None

        soup = self.parse_html(html)
        try:
            title_tag = soup.select_one("h1.article-header__title")
            title = title_tag.text.strip() if title_tag else "No title found"

            article_body = soup.select_one(".article-body")
            if not article_body:
                return None

            # Extract text from all paragraphs
            paragraphs = article_body.find_all("p")
            full_text = "\n".join([p.text.strip() for p in paragraphs])

            # Extract main image
            image_tag = soup.select_one(".article-image img, .article-body figure img")
            image_url = image_tag.get("src") if image_tag else None

            return {
                "title": title,
                "original_url": url,
                "image_url": image_url,
                "source_name": self.source_name,
                "full_text": full_text,
                "language": "np", # Ekantipur is primarily Nepali
            }
        except Exception as e:
            logger.error(f"Error extracting data from {url}: {e}")
            return None
