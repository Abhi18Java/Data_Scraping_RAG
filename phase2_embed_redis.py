import os
import json
import nltk
import numpy as np
from tqdm import tqdm
from dotenv import load_dotenv
import redis
from redis.commands.search.field import TextField, TagField, VectorField
from redis.commands.search.index_definition import IndexDefinition, IndexType
from sentence_transformers import SentenceTransformer
from logger import get_logger

# Load environment variables
env_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(env_path)

REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', None)

DATA_DIR = os.path.join(os.path.dirname(__file__), 'data')
PAGES_DIR = os.path.join(DATA_DIR, 'pages')

logger = get_logger('embed_redis')

# Download NLTK punkt if not present
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')


# Load embedding model (Google EmbeddingGemma 300M)
logger.info('Loading embedding model...')
model = SentenceTransformer('google/embeddinggemma-300m')


# Connect to Redis
redis_client = redis.Redis(
    host=REDIS_HOST,
    port=REDIS_PORT,
    password=REDIS_PASSWORD,
    decode_responses=False
)

# Ensure Redis index exists
def create_redis_index():
    try:
        # Check if index exists
        if b'chunk_index' in redis_client.execute_command('FT._LIST'):
            logger.info('Redis index already exists.')
            return
    except Exception:
        pass
    try:
        logger.info('Creating Redis index...')
        redis_client.ft('chunk_index').create_index([
            TextField('$.chunk_text', as_name='chunk_text'),
            TagField('$.url', as_name='url'),
            TextField('$.title', as_name='title'),
            TagField('$.chunk_index', as_name='chunk_index'),
            VectorField('$.embedding', 'FLAT', {
                "TYPE": "FLOAT32",
                "DIM": 768,
                "DISTANCE_METRIC": "COSINE"
            }, as_name='embedding')
        ],
        definition=IndexDefinition(prefix=['ditstek_chunk:'], index_type=IndexType.JSON))
        logger.info('Redis index created.')
    except Exception as e:
        logger.error(f'Error creating Redis index: {e}')


# Prepare content chunks for embedding: split content into 3000-character chunks
def prepare_content_chunks(page, chunk_size=3000):
    content = page.get('content', '')
    # Split content into 3000-character chunks
    return [content[i:i+chunk_size] for i in range(0, len(content), chunk_size)]

def get_slug(url):
    from urllib.parse import urlparse
    parsed = urlparse(url)
    slug = parsed.path.strip('/').replace('/', '_')
    return slug or 'home'


# Store each chunk as a separate Redis JSON object
def store_chunk_in_redis(slug, chunk_id, page, chunk_content, embedding):
    key = f"ditstek_chunk:{slug}:chunk_{chunk_id}"
    # Remove last_updated if present
    page_data = dict(page)
    page_data.pop('last_updated', None)
    # Set content to this chunk only
    page_data['content'] = chunk_content
    # Add embedding for this chunk
    page_data['embedding'] = embedding.astype(float).tolist()
    redis_client.json().set(key, '$', page_data)

# Main process

def main():
    create_redis_index()
    page_files = [f for f in os.listdir(PAGES_DIR) if f.endswith('.json')]
    logger.info(f"Processing {len(page_files)} pages for embedding and storing...")
    for page_file in tqdm(page_files, desc="Embedding & storing"):
        with open(os.path.join(PAGES_DIR, page_file), 'r', encoding='utf-8') as f:
            page = json.load(f)
        slug = get_slug(page['url'])
        content_chunks = prepare_content_chunks(page, chunk_size=3000)
        if not content_chunks:
            logger.warning(f"Skipping {page_file} (no content for embedding)")
            continue
        for idx, chunk in enumerate(content_chunks):
            if not chunk.strip():
                continue
            # For embedding, concatenate title, headings, and this chunk
            title = page.get('title', '')
            headings = ' '.join(page.get('headings', [])) if isinstance(page.get('headings', []), list) else str(page.get('headings', ''))
            embedding_input = ' '.join([title, headings, chunk]).strip()
            embedding = model.encode(embedding_input, show_progress_bar=False, normalize_embeddings=True)
            store_chunk_in_redis(slug, idx, page, chunk, np.array(embedding))
    logger.info("All pages embedded and stored in Redis.")

if __name__ == '__main__':
    main()
    logger.info("Phase 2 embedding and Redis storage complete.")
