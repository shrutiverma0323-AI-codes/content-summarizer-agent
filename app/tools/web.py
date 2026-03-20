"""Web page fetching and processing tool for summarization."""

import logging
from typing import Literal
from langchain_core.tools import tool
import httpx

logger = logging.getLogger(__name__)


def extract_text_from_html(html_content: str) -> tuple[str, dict]:
    """Extract clean text from HTML content.

    Args:
        html_content: Raw HTML string

    Returns:
        Tuple of (clean_text, metadata)
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html_content, 'lxml')

    # Extract title
    title = soup.title.string.strip() if soup.title and soup.title.string else None

    # Extract meta description
    meta_desc = None
    meta_tag = soup.find('meta', attrs={'name': 'description'})
    if meta_tag and meta_tag.get('content'):
        meta_desc = meta_tag['content']

    # Remove non-content elements
    for element in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'noscript', 'iframe']):
        element.decompose()

    # Try to find main content area
    main_content = soup.find('main') or soup.find('article') or soup.find('div', class_='content') or soup.body

    if main_content:
        text = main_content.get_text(separator='\n', strip=True)
    else:
        text = soup.get_text(separator='\n', strip=True)

    # Clean up excessive whitespace
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    clean_text = '\n\n'.join(lines)

    metadata = {
        "title": title,
        "description": meta_desc,
    }

    return clean_text, metadata


@tool
async def summarize_web_page(
    url: str,
    summary_length: Literal["brief", "medium", "detailed"] = "medium"
) -> dict:
    """Summarize content from a web page URL.

    Args:
        url: Web page URL to fetch and summarize (must start with http:// or https://)
        summary_length: Level of detail - 'brief' (1-2 paragraphs), 'medium' (3-5 paragraphs), or 'detailed' (comprehensive)

    Returns:
        Web page content with metadata for summarization
    """
    logger.info(f"[TOOL] summarize_web_page called: url={url}, length={summary_length}")

    try:
        # Validate URL
        if not url.startswith(('http://', 'https://')):
            return {"error": "Invalid URL. Please provide a URL starting with http:// or https://"}

        # Fetch the page
        async with httpx.AsyncClient(follow_redirects=True, timeout=30.0) as client:
            headers = {
                'User-Agent': 'ContentSummarizerAgent/1.0 (Educational/Research; contact@example.com) Python/httpx',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'en-US,en;q=0.5',
            }

            logger.info(f"[TOOL] Fetching URL: {url}")
            response = await client.get(url, headers=headers)
            response.raise_for_status()

            content_type = response.headers.get('content-type', '')
            logger.info(f"[TOOL] Response: status={response.status_code}, content-type={content_type}")

            # Check if it's HTML
            if 'text/html' not in content_type and 'text/plain' not in content_type:
                return {"error": f"URL does not point to a web page. Content-Type: {content_type}"}

            html_content = response.text

        # Extract text
        text, metadata = extract_text_from_html(html_content)

        if not text.strip():
            return {"error": "No text content could be extracted from the web page"}

        word_count = len(text.split())
        logger.info(f"[TOOL] Extracted {word_count} words from {url}")

        return {
            "url": url,
            "title": metadata.get("title"),
            "description": metadata.get("description"),
            "extracted_text": text,
            "word_count": word_count,
            "summary_length": summary_length
        }

    except httpx.HTTPStatusError as e:
        logger.error(f"[TOOL] HTTP error: {e}")
        return {"error": f"Failed to fetch URL: HTTP {e.response.status_code}"}
    except httpx.TimeoutException:
        logger.error(f"[TOOL] Timeout fetching URL: {url}")
        return {"error": "Request timed out. The page took too long to respond."}
    except Exception as e:
        logger.exception("[TOOL] Web page processing error")
        return {"error": f"Failed to process web page: {str(e)}"}
