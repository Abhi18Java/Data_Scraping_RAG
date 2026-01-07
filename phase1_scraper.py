import asyncio
import aiohttp
from bs4 import BeautifulSoup
import os
import re
import json
from urllib.parse import urljoin, urlparse
from datetime import datetime, timezone
from logger import get_logger
from tqdm import tqdm
import aiofiles

BASE_URL = 'https://www.ditstek.com'
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
PAGES_DIR = os.path.join(DATA_DIR, 'pages')
SITE_INDEX_PATH = os.path.join(DATA_DIR, 'site_index.json')
PROCESSED_URLS_PATH = os.path.join(DATA_DIR, 'processed_urls.json')
SKIPPED_URLS_PATH = os.path.join(DATA_DIR, 'skipped_urls.json')

logger = get_logger('scraper')

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (compatible; DitstekBot/1.0)'
}

CRAWL_CONCURRENCY = 8


def normalize_url(base, link):
    url = urljoin(base, link)
    parsed = urlparse(url)
    # Remove duplicate www
    netloc = parsed.netloc.replace('www.www.', 'www.')
    # Remove double slashes in path
    path = re.sub(r'/+', '/', parsed.path)
    return parsed._replace(netloc=netloc, path=path).geturl()

async def fetch(session, url):
    try:
        async with session.get(url, headers=HEADERS, timeout=20) as resp:
            if resp.status == 200:
                return await resp.text()
            else:
                logger.warning(f"Failed to fetch {url} (status {resp.status})")
    except Exception as e:
        logger.error(f"Exception fetching {url}: {e}")
    return None

def clean_text(html):
    soup = BeautifulSoup(html, 'html.parser')
    # Remove scripts, styles, nav, footer, header
    for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'form']):
        tag.decompose()
    # Remove comments
    for comment in soup.find_all(string=lambda text: isinstance(text, type(soup.Comment))):
        comment.extract()
    # Extract title
    title = soup.title.string.strip() if soup.title and soup.title.string else ''
    # Extract headings
    headings = [h.get_text(strip=True) for h in soup.find_all(re.compile('^h[1-6]$'))]
    # Extract paragraphs
    paragraphs = [p.get_text(strip=True) for p in soup.find_all('p') if p.get_text(strip=True)]
    # Main content as joined paragraphs
    content = '\n'.join(paragraphs)
    return title, headings, content

def get_slug(url):
    parsed = urlparse(url)
    slug = parsed.path.strip('/').replace('/', '_')
    return slug or 'home'


async def crawl():
    visited = set()
    to_visit = {BASE_URL}
    site_index = []
    processed_urls = []
    skipped_urls = []
    connector = aiohttp.TCPConnector(limit=CRAWL_CONCURRENCY)
    async with aiohttp.ClientSession(connector=connector) as session:
        pbar = tqdm(total=1, desc="Crawling pages")
        while to_visit:
            url = to_visit.pop()
            if url in visited:
                continue
            html = await fetch(session, url)
            if not html:
                visited.add(url)
                skipped_urls.append(url)
                continue
            title, headings, content = clean_text(html)
            slug = get_slug(url)
            page_json = {
                'url': url,
                'title': title,
                'headings': headings,
                'content': content,
                'last_updated': datetime.now(tz=timezone.utc).isoformat()
            }
            # Save JSON
            async with aiofiles.open(os.path.join(PAGES_DIR, f'{slug}.json'), 'w', encoding='utf-8') as f:
                await f.write(json.dumps(page_json, ensure_ascii=False, indent=2))
            site_index.append(url)
            processed_urls.append(url)
            visited.add(url)
            # Find internal links
            soup = BeautifulSoup(html, 'html.parser')
            for a in soup.find_all('a', href=True):
                link = normalize_url(BASE_URL, str(a['href']))
                if link.startswith(BASE_URL) and link not in visited:
                    to_visit.add(link)
            pbar.total = len(visited) + len(to_visit)
            pbar.update(1)
    # Save site index
    async with aiofiles.open(SITE_INDEX_PATH, 'w', encoding='utf-8') as f:
        await f.write(json.dumps(site_index, ensure_ascii=False, indent=2))
    # Save processed URLs
    async with aiofiles.open(PROCESSED_URLS_PATH, 'w', encoding='utf-8') as f:
        await f.write(json.dumps(processed_urls, ensure_ascii=False, indent=2))
    # Save skipped URLs
    async with aiofiles.open(SKIPPED_URLS_PATH, 'w', encoding='utf-8') as f:
        await f.write(json.dumps(skipped_urls, ensure_ascii=False, indent=2))
    logger.info(f"Crawled {len(visited)} pages. Site index, processed, and skipped URLs saved.")

if __name__ == '__main__':
    os.makedirs(PAGES_DIR, exist_ok=True)
    asyncio.run(crawl())
    logger.info("Phase 1 scraping complete.")
