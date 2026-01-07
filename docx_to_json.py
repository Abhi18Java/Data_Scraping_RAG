import os
import json
from datetime import datetime, timezone
from docx import Document
from logger import get_logger

DOCX_DIR = os.path.join(os.path.dirname(__file__), 'Docx')
DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
PAGES_DIR = os.path.join(DATA_DIR, 'pages')

logger = get_logger('docx_scraper')

def extract_docx_content(docx_path):
    doc = Document(docx_path)
    title = os.path.splitext(os.path.basename(docx_path))[0]
    headings = []
    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        # Heuristic: treat bold/large font as heading
        if (para.style and para.style.name and para.style.name.startswith('Heading')) or (para.runs and any(run.bold for run in para.runs)):
            headings.append(text)
        else:
            paragraphs.append(text)
    content = '\n'.join(paragraphs)
    return title, headings, content

def get_slug(filename):
    return os.path.splitext(filename)[0].replace(' ', '_').replace('/', '_')

def main():
    if not os.path.exists(DOCX_DIR):
        logger.error(f"Docx folder not found: {DOCX_DIR}")
        return
    docx_files = [f for f in os.listdir(DOCX_DIR) if f.lower().endswith('.docx')]
    logger.info(f"Found {len(docx_files)} docx files.")
    for filename in docx_files:
        path = os.path.join(DOCX_DIR, filename)
        title, headings, content = extract_docx_content(path)
        slug = get_slug(filename)
        page_json = {
            'url': f'docx://{filename}',
            'title': title,
            'headings': headings,
            'content': content,
            'last_updated': datetime.now(tz=timezone.utc).isoformat()
        }
        out_path = os.path.join(PAGES_DIR, f'{slug}.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(page_json, f, ensure_ascii=False, indent=2)
        logger.info(f"Processed {filename} -> {out_path}")

if __name__ == '__main__':
    os.makedirs(PAGES_DIR, exist_ok=True)
    main()
    logger.info("Docx scraping complete.")
