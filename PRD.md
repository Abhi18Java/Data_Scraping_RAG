# **Product Requirements Document (PRD)**

**Project:** Ditstek Website Chatbot Knowledge Base
**Owner:** [Your Name / Team]
**Date:** 2025-10-09

---

## **1. Objective**

To build a **full-text, semantic knowledge base** from the Ditstek website (`https://www.ditstek.com`) to power a retrieval-augmented chatbot. The system will crawl, clean, chunk, embed, and store all textual content into Redis Stack for **fast semantic search**.

---

## **2. Scope**

* Full crawl of **all internal pages** of Ditstek.com.
* Extract **textual content only**: titles, headings, paragraphs.
* Exclude images, videos, or binary files (store only text).
* Clean HTML, scripts, styles, and navigation artifacts.
* Chunk long content (~500 tokens/chunk, 50-token overlap).
* Generate embeddings using **Google EmbeddingGemma (768 dims, free model)**.
* Store chunks in **Redis Stack** with indexing and vector search capability.
* Prepared chunks will be **fetched by another process** (e.g., 5 chunks per query) for LLM-based responses.

---

## **3. Technology Stack**

| Layer                    | Tool / Library                                  | Purpose                                    |
| ------------------------ | ----------------------------------------------- | ------------------------------------------ |
| Async HTTP Requests      | `aiohttp`, `asyncio`                            | Crawl website concurrently                 |
| HTML Parsing             | `BeautifulSoup4`                                | Extract readable text                      |
| Cleaning & Normalization | `re`, `str.strip()`                             | Remove unwanted characters, whitespace     |
| Chunking                 | `nltk` or regex                                 | Split text ~500 tokens, overlap ~50 tokens |
| Embedding                | `sentence-transformers / Google EmbeddingGemma` | Generate 768-dim embeddings                |
| Storage / Vector Search  | `redis-py` + Redis Stack                        | Store text chunks + embeddings             |
| Utilities                | `tqdm`, `json`, `os`                            | Progress, I/O, file management             |

---

## **4. Functional Requirements**

### **4.1 Phase 1 — Web Scraper**

**Input:** `https://www.ditstek.com`
**Process:**

* Crawl all internal pages.
* Extract page metadata: `url`, `title`, `headings`, `paragraphs`.
* Clean text: remove HTML, scripts, styles, navigation elements.
* Save each page JSON under `data/pages/`.
* Update `data/site_index.json` with all visited URLs.

**Output Example (JSON per page):**

```json
{
  "url": "https://www.ditstek.com/services/custom-software-development",
  "title": "Custom Software Development",
  "headings": ["Our Expertise", "Benefits"],
  "content": "Ditstek provides scalable software development...",
  "last_updated": "2025-10-09T12:00:00Z"
}
```

---

### **4.2 Phase 2 — Chunking & Embeddings**

**Input:** JSON files from Phase 1
**Process:**

* Split page content into **chunks (~500 tokens)** with **50-token overlap**.
* Generate embeddings for each chunk using **Google EmbeddingGemma** (768 dimensions, float32).
* Store each chunk in **Redis Stack** with:

  * Key: `ditstek_chunk:<slug>:chunk_<id>`
  * Fields:

    * `chunk_text` → text content
    * `url` → original page URL
    * `title` → page title
    * `chunk_index` → unique chunk ID
    * `embedding` → 768-dim float32 vector

**Redis Schema Example:**

```yaml
index:
  name: chunk_index
  prefix: "ditstek_chunk:"
  storage_type: json

fields:
  - name: chunk_text
    type: text
  - name: url
    type: tag
  - name: title
    type: text
  - name: chunk_index
    type: tag
  - name: embedding
    type: vector
    attrs:
      algorithm: flat
      distance_metric: cosine
      dtype: float32
      dims: 768
```

---

## **5. Non-Functional Requirements**

* **Performance:** Async crawling to reduce overall scrape time.
* **Scalability:** Chunked embeddings allow retrieval of large pages efficiently.
* **Reliability:** Retry on failed HTTP requests; skip pages that fail after retries.
* **Portability:** Works on local machine or server with Python >=3.10 and Redis Stack.
* **Maintainability:** Two separate modules:

  * `phase1_scraper.py` → crawling + cleaning
  * `phase2_embed_redis.py` → chunking + embedding + Redis

---

## **6. Execution Flow**

1. Run Phase 1: `python phase1_scraper.py`
2. Run Phase 2: `python phase2_embed_redis.py`
3. Redis Stack will have **all chunked embeddings** ready for LLM retrieval.
4. Other chatbot process will fetch **top 5 relevant chunks** per query for response generation.

---

## **7. Assumptions**

* All pages on Ditstek.com are **public and crawlable**.
* No images or binary files will be embedded into chatbot.
* Embeddings are **vector-based**, providing semantic search.
* Free embedding model (`Google EmbeddingGemma`) is sufficient for semantic retrieval.

---

## **8. Future Enhancements**

* Incremental crawling for updated pages only.
* Automatic chunk re-generation on page updates.
* Integration with RAG LLM pipelines for multi-turn conversation.
* Redis search filtering by page type (services, blogs, case studies).

---

## **9. Deliverables**

* `phase1_scraper.py` → async full-site crawler + cleaner
* `phase2_embed_redis.py` → chunker + embeddings + Redis loader
* `data/pages/` → JSON per page
* `data/site_index.json` → master URL index
* Redis Stack populated with semantic vector data.
