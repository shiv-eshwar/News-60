import uvicorn
from fastapi import FastAPI, Depends, HTTPException, Header, Request
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from backend.database import get_db, close_mongo_connection, connect_to_mongo, db
from backend.pipeline.scrapers.base import Scraper
from backend.pipeline.scrapers.ekantipur import EkantipurScraper
from backend.pipeline.scrapers.onlinekhabar import OnlinekhabarScraper
from backend.pipeline.scrapers.setopati import SetopatiScraper
from backend.routers import auth
from typing import List, Optional, Dict, Any
from pathlib import Path
from datetime import datetime, timedelta
from bson import ObjectId
import os
import logging
import json
import hashlib

# ------------------------------------------------------------------------------------
# Environment & App
# ------------------------------------------------------------------------------------
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ.get('MONGO_URL')
if not mongo_url:
    raise RuntimeError("MONGO_URL not configured in backend/.env")

client = AsyncIOMotorClient(mongo_url)
db_name = os.environ.get('DB_NAME', 'test_database')
db = client[db_name]
ADMIN_INGEST_TOKEN = os.environ.get('ADMIN_INGEST_TOKEN')

# Redis optional (graceful fallback if unavailable)
class RedisLike:
    async def get(self, key: str) -> Optional[str]:
        return None
    async def setex(self, key: str, ttl: int, value: str):
        return None
    async def incr(self, key: str):
        return None

redis_client: Any = RedisLike()
try:
    import redis.asyncio as redis  # type: ignore
    redis_url = os.environ.get('REDIS_URL')
    if redis_url:
        redis_client = redis.from_url(redis_url, decode_responses=True)
except Exception:
    pass

app = FastAPI(title="News60 Nepal API", version="1.2.0")
api_router = APIRouter(prefix="/api")

# ------------------------------------------------------------------------------------
# Models
# ------------------------------------------------------------------------------------
class StatusCheck(BaseModel):
    id: str = Field(default_factory=lambda: str(ObjectId()))
    client_name: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class StatusCheckCreate(BaseModel):
    client_name: str

class ArticleOut(BaseModel):
    id: str
    title: str
    original_url: Optional[str] = None
    summary_60_words: str
    image_url: Optional[str] = None
    source_name: Optional[str] = None
    categories: List[str] = []
    language: str = "np"
    published_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

class FeedResponse(BaseModel):
    items: List[ArticleOut]
    nextCursor: Optional[str] = None

class SummarizeIn(BaseModel):
    text: str
    lang: str = Field(default="np", pattern="^(np|en)$")

class SummarizeOut(BaseModel):
    summary: str
    provider: str
    words: int

class IngestIn(BaseModel):
    title: str
    original_url: Optional[str] = None
    image_url: Optional[str] = None
    source_name: Optional[str] = None
    categories: List[str] = ["top"]
    language: str = Field(default="np", pattern="^(np|en)$")
    full_text: str
    published_at: Optional[datetime] = None

class IngestOut(BaseModel):
    id: str
    inserted: bool
    duplicate: bool = False

# ------------------------------------------------------------------------------------
# Utilities
# ------------------------------------------------------------------------------------
async def ensure_indexes():
    await db.articles.create_index([("published_at", -1)])
    await db.articles.create_index([("categories", 1), ("published_at", -1)])
    await db.articles.create_index("full_text_hash", unique=True)
    await db.articles.create_index([("language", 1), ("published_at", -1)])

async def seed_if_empty():
    count = await db.articles.count_documents({})
    if count > 0:
        return
    now = datetime.utcnow()
    seed_docs = [
        {
            "title": "संघीय संसद् अधिवेशन आजबाट सुरु",
            "original_url": "#",
            "summary_60_words": "सरकारले अधिवेशनमा निर्वाचन, प्रदेश सन्तुलन र आर्थिक पारदर्शितासम्बन्धी विधेयक अघि बढाउने तयारी गरेको छ।",
            "image_url": "https://images.unsplash.com/photo-1593523683787-0e3c71215885",
            "source_name": "नेपाल समाचार",
            "categories": ["top", "politics"],
            "language": "np",
            "published_at": now,
            "created_at": now,
            "full_text_hash": "seed1",
        },
        {
            "title": "NEPSE ticks up slightly, banking leads",
            "original_url": "#",
            "summary_60_words": "Market turns green as sentiment improves; banking leads gains across the sub-indexes.",
            "image_url": "https://images.unsplash.com/photo-1568992687947-868a62a9f521",
            "source_name": "Biz Desk",
            "categories": ["top", "business"],
            "language": "en",
            "published_at": now,
            "created_at": now,
            "full_text_hash": "seed2",
        },
    ]
    await db.articles.insert_many(seed_docs)

CATEGORY_LIST = [
    {"id": "top", "name_np": "मुख्य", "name_en": "Top"},
    {"id": "politics", "name_np": "राजनीति", "name_en": "Politics"},
    {"id": "business", "name_np": "व्यापार", "name_en": "Business"},
    {"id": "sports", "name_np": "खेलकुद", "name_en": "Sports"},
    {"id": "ent", "name_np": "मनोरञ्जन", "name_en": "Entertainment"},
    {"id": "tech", "name_np": "प्रविधि", "name_en": "Tech"},
    {"id": "world", "name_np": "विश्व", "name_en": "World"},
    {"id": "health", "name_np": "स्वास्थ्य", "name_en": "Health"},
    {"id": "travel", "name_np": "यात्रा", "name_en": "Travel"},
    {"id": "edu", "name_np": "शिक्षा", "name_en": "Education"},
    {"id": "weather", "name_np": "मौसम", "name_en": "Weather"},
    {"id": "culture", "name_np": "संस्कृति", "name_en": "Culture"},
]

async def to_article_out(doc: Dict[str, Any]) -> ArticleOut:
    return ArticleOut(
        id=str(doc.get("_id")),
        title=doc.get("title", ""),
        original_url=doc.get("original_url"),
        summary_60_words=doc.get("summary_60_words", ""),
        image_url=doc.get("image_url"),
        source_name=doc.get("source_name"),
        categories=doc.get("categories", []),
        language=doc.get("language", "np"),
        published_at=doc.get("published_at"),
        created_at=doc.get("created_at"),
    )

async def cache_get_json(key: str) -> Optional[Dict[str, Any]]:
    try:
        raw = await redis_client.get(key)
        if not raw:
            return None
        return json.loads(raw)
    except Exception:
        return None

async def cache_set_json(key: str, ttl: int, value: Dict[str, Any]):
    try:
        await redis_client.setex(key, ttl, json.dumps(value, default=str))
    except Exception:
        pass

# ------------------------------------------------------------------------------------
# Summarization Logic (Gemini + fallback)
# ------------------------------------------------------------------------------------
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")

def _word_limit(text: str, max_words: int = 60) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text.strip()
    return " ".join(words[:max_words]).strip()

def _fallback_extractive(text: str, lang: str = "np", max_words: int = 60) -> str:
    import re
    sentences = re.split(r"(?<=[।.!?])\s+", text.strip())
    out = []
    for s in sentences:
        if not s:
            continue
        if len((" ".join(out) + " " + s).split()) > max_words:
            break
        out.append(s)
    summary = " ".join(out) or text[:400]
    return _word_limit(summary, max_words)

def _gemini_prompt(text: str, lang: str) -> str:
    if lang == "np":
        return (
            "तपाईं तथ्यमा आधारित समरी लेखक हुनुहुन्छ। दिइएको समाचार पाठलाई अधिकतम ६० शब्दमा नेपाली भाषामा स्पष्ट, निष्पक्ष र गैर-भड्किलो शैलीमा संक्षेप गर्नुहोस्। "
            "स्रोतले भनेका कुरामात्र समेट्नुहोस्, नयाँ तथ्य नबनाउनुहोस्। समरीमा कुनै इमोजी वा मार्कडाउन प्रयोग नगर्नुहोस्।\n\nसमाचार:\n" + text
        )
    else:
        return (
            "You are a factual summarizer. Summarize the following news article in at most 60 words in clear, neutral English. "
            "Do not invent facts; include only what is supported by the source. No emojis or markdown.\n\nArticle:\n" + text
        )

def _gemini_summarize(text: str, lang: str = "np", max_words: int = 60) -> Optional[str]:
    if not GOOGLE_API_KEY:
        return None
    try:
        import google.generativeai as genai
        genai.configure(api_key=GOOGLE_API_KEY)
        model = genai.GenerativeModel("gemini-2.0-flash")
        prompt = _gemini_prompt(text, lang)
        resp = model.generate_content(prompt)
        if hasattr(resp, "text") and resp.text:
            return _word_limit(resp.text, max_words)
        if getattr(resp, "candidates", None):
            content = resp.candidates[0].content.parts[0].text
            return _word_limit(content, max_words)
        return None
    except Exception as e:
        logging.warning(f"Gemini summarize failed: {e}")
        return None

async def summarize_text(text: str, lang: str = "np", max_words: int = 60) -> SummarizeOut:
    if not text or len(text.strip()) < 30:
        raise HTTPException(status_code=400, detail="Text too short to summarize")
    gen = _gemini_summarize(text, lang=lang, max_words=max_words)
    if gen:
        words = len(gen.split())
        return SummarizeOut(summary=gen, provider="google-gemini", words=words)
    fb = _fallback_extractive(text, lang=lang, max_words=max_words)
    return SummarizeOut(summary=fb, provider="fallback-extractive", words=len(fb.split()))

# ------------------------------------------------------------------------------------
# Rate Limiting (simple, Redis-backed if available)
# ------------------------------------------------------------------------------------
async def rate_limit(request: Request, key_prefix: str, limit: int, window_sec: int = 60):
    ip = request.client.host if request and request.client else "anon"
    key = f"rl:{key_prefix}:{ip}"
    try:
        # try incr with TTL semantics
        cur = await redis_client.get(key)
        if cur is None:
            await redis_client.setex(key, window_sec, "1")
            return
        count = int(cur)
        if count >= limit:
            raise HTTPException(status_code=429, detail="Rate limit exceeded")
        await redis_client.setex(key, window_sec, str(count + 1))
    except Exception:
        # In absence of Redis, allow traffic (or could implement in-memory)
        return

# ------------------------------------------------------------------------------------
# Core Routes
# ------------------------------------------------------------------------------------
@api_router.get("/")
async def root():
    return {"message": "Hello World"}

@api_router.get("/health")
async def health():
    try:
        await db.command("ping")
        mongo_ok = True
    except Exception:
        mongo_ok = False
    return {"status": "ok", "mongo": mongo_ok}

@api_router.post("/status", response_model=StatusCheck)
async def create_status_check(input: StatusCheckCreate):
    obj = StatusCheck(client_name=input.client_name)
    await db.status_checks.insert_one(obj.dict())
    return obj

@api_router.get("/status", response_model=List[StatusCheck])
async def get_status_checks():
    status_checks = await db.status_checks.find().sort("timestamp", -1).to_list(1000)
    return [StatusCheck(**sc) for sc in status_checks]

# ----- Categories -----
@api_router.get("/v1/categories")
async def categories(lang: str = Query("np", pattern="^(np|en)$")):
    data = [
        {"id": c["id"], "name": c["name_np"] if lang == "np" else c["name_en"]}
        for c in CATEGORY_LIST
    ]
    return {"items": data}

# ----- News feed -----
@api_router.get("/v1/news", response_model=FeedResponse)
async def news_feed(
    request: Request,
    category: str = Query("top"),
    lang: str = Query("np", pattern="^(np|en)$"),
    limit: int = Query(20, ge=1, le=50),
    cursor: Optional[str] = None,
):
    await rate_limit(request, "news", limit=120)  # soft limit per IP
    cache_key = None
    use_cache = cursor is None and limit == 20
    if use_cache:
        cache_key = f"feed:{category}:{lang}:page0"
        cached = await cache_get_json(cache_key)
        if cached:
            items = [ArticleOut(**i) for i in cached.get("items", [])]
            return FeedResponse(items=items, nextCursor=cached.get("nextCursor"))

    q: Dict[str, Any] = {"language": lang}
    if category and category != "top":
        q["categories"] = category

    if cursor:
        try:
            q["_id"] = {"$lt": ObjectId(cursor)}
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid cursor")

    docs = await db.articles.find(q).sort([("published_at", -1), ("_id", -1)]).limit(limit + 1).to_list(limit + 1)
    next_cursor_val = None
    if len(docs) > limit:
        next_cursor_val = str(docs[-1]["_id"])
        docs = docs[:limit]

    items_out: List[ArticleOut] = []
    for d in docs:
        items_out.append(await to_article_out(d))

    resp_dict = {"items": [i.dict() for i in items_out], "nextCursor": next_cursor_val}
    if use_cache and cache_key:
        await cache_set_json(cache_key, 300, resp_dict)

    return FeedResponse(items=items_out, nextCursor=next_cursor_val)

# ----- Article -----
@api_router.get("/v1/article/{article_id}", response_model=ArticleOut)
async def article_detail(article_id: str):
    cache_key = f"article:{article_id}"
    cached = await cache_get_json(cache_key)
    if cached:
        return ArticleOut(**cached)

    try:
        _id = ObjectId(article_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid id")

    doc = await db.articles.find_one({"_id": _id})
    if not doc:
        raise HTTPException(status_code=404, detail="Article not found")

    out = await to_article_out(doc)
    await cache_set_json(cache_key, 86400, out.dict())
    return out

# ----- Summarize -----
@api_router.post("/v1/summarize", response_model=SummarizeOut)
async def summarize_endpoint(payload: SummarizeIn, request: Request):
    await rate_limit(request, "summarize", limit=30)
    return await summarize_text(payload.text, lang=payload.lang, max_words=60)

# ----- Ingest -----
@api_router.post("/v1/ingest", response_model=IngestOut)
async def ingest_article(payload: IngestIn, x_ingest_token: Optional[str] = Header(None)):
    if not ADMIN_INGEST_TOKEN or x_ingest_token != ADMIN_INGEST_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

    full_text_hash = hashlib.sha256(payload.full_text.strip().encode("utf-8")).hexdigest()

    existing = await db.articles.find_one({"full_text_hash": full_text_hash})
    if existing:
        return IngestOut(id=str(existing["_id"]), inserted=False, duplicate=True)

    # summarize
    sum_out = await summarize_text(payload.full_text, lang=payload.language, max_words=60)

    doc = {
        "title": payload.title,
        "original_url": payload.original_url,
        "summary_60_words": sum_out.summary,
        "image_url": payload.image_url,
        "source_name": payload.source_name,
        "categories": payload.categories or ["top"],
        "language": payload.language,
        "published_at": payload.published_at or datetime.utcnow(),
        "created_at": datetime.utcnow(),
        "full_text_hash": full_text_hash,
    }
    res = await db.articles.insert_one(doc)

    # Invalidate feed caches for the language + top and provided categories
    try:
        await redis_client.setex(f"feed:top:{payload.language}:page0", 1, json.dumps({}))
        for c in payload.categories:
            await redis_client.setex(f"feed:{c}:{payload.language}:page0", 1, json.dumps({}))
    except Exception:
        pass

    return IngestOut(id=str(res.inserted_id), inserted=True, duplicate=False)

@api_router.post("/v1/run-ingest")
async def run_ingest(x_ingest_token: Optional[str] = Header(None)):
    if not ADMIN_INGEST_TOKEN or x_ingest_token != ADMIN_INGEST_TOKEN:
        raise HTTPException(status_code=401, detail="Unauthorized")

    scrapers: List[Scraper] = [
        EkantipurScraper(),
        OnlinekhabarScraper(),
        SetopatiScraper(),
    ]

    total_scraped = 0
    total_ingested = 0

    for scraper in scrapers:
        try:
            articles = await scraper.scrape()
            total_scraped += len(articles)
            for article_data in articles:
                # Re-use the ingest logic to add to DB
                # Create a payload and call the function directly
                payload = IngestIn(**article_data)
                ingest_result = await ingest_article(payload, x_ingest_token)
                if ingest_result.inserted:
                    total_ingested += 1
        except Exception as e:
            logger.error(f"Error running {scraper.source_name}: {e}")

    return {"status": "ok", "scraped": total_scraped, "ingested": total_ingested}


# ------------------------------------------------------------------------------------
# Startup & CORS
# ------------------------------------------------------------------------------------
@app.on_event("startup")
async def on_startup():
    await ensure_indexes()
    await seed_if_empty()

@app.on_event("shutdown")
async def on_shutdown():
    client.close()

app.include_router(api_router)
app.include_router(auth.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)