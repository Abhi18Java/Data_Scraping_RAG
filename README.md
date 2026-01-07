# Ditstek Website Chatbot Knowledge Base

This project crawls Ditstek.com, extracts and cleans text, chunks content, generates semantic embeddings (Google EmbeddingGemma), and stores them in Redis Stack for fast semantic search.

## Usage
1. Run Phase 1: `python phase1_scraper.py`
2. Run Phase 2: `python phase2_embed_redis.py`

See PRD.md for full requirements.
