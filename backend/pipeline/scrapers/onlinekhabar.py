from typing import List, Dict, Optional, Any
from urllib.parse import urljoin

from backend.pipeline.scrapers.base import Scraper, logger


class OnlinekhabarScraper(Scraper):
    """Scraper for Onlinekhabar news.""" 

    def __init__(self):
        super().__init__("onlinekhabar", "https://www.onlinekhabar.com")

    async def get_article_urls(self) -> List[str]:
        """Fetches main and category pages to extract a larger set of article URLs."""
        urls = set()
        pages_to_scrape = [
            self.base_url,
            urljoin(self.base_url, "/category/business"),
            urljoin(self.base_url, "/category/technology"),
        ]

        fetch_tasks = [self.fetch_html(page_url) for page_url in pages_to_scrape]
        html_contents = await asyncio.gather(*fetch_tasks)

        for html in html_contents:
            if not html:
                continue

            soup = self.parse_html(html)
            # Find links within common article list containers
            for a_tag in soup.select('.ok-news-post a, .post-list-item a, .ok-news-title a'):
                href = a_tag.get("href")
                # Check if it is a valid article url
                if href and 'onlinekhabar.com' in href and '/news/' in href and not href.endswith('/news'):
                    urls.add(href)

        logger.info(f"Found {len(urls)} unique article URLs from {self.source_name}.")
        return list(urls)

    async def extract_article_data(self, url: str) -> Optional[Dict[str, Any]]:
        """Extracts structured data from a single article page."""
        html = await self.fetch_html(url)
        if not html:
            return None

        soup = self.parse_html(html)
        try:
            title_tag = soup.select_one("h1.ok-news-title-txt, h1.entry-title")
            title = title_tag.text.strip() if title_tag else "No title found"

            article_body = soup.select_one(".ok-news-content, .entry-content")
            if not article_body:
                return None

            # Remove script and style elements
            for script_or_style in article_body(['script', 'style']):
                script_or_style.decompose()

            paragraphs = article_body.find_all("p")
            full_text = "\n".join([p.text.strip() for p in paragraphs])

            image_tag = soup.select_one('.ok-news-feature-image img, .featured-image img')
            image_url = image_tag.get("src") if image_tag else None

            return {
                "title": title,
                "original_url": url,
                "image_url": image_url,
                "source_name": self.source_name,
                "full_text": full_text,
                "language": "np",
            }
        except Exception as e:
            logger.error(f"Error extracting data from {url}: {e}")
            return None
