# 🛍️ Hyper-Personalized Commerce

AI-powered e-commerce platform with real-time, session-aware product recommendations. Recommendations visibly adapt as you browse — click a Sports product, and the carousel shifts to sports gear.

## Architecture

```mermaid
graph LR
    subgraph Browser
        FE[React + Vite + Tailwind]
    end

    subgraph Docker Network
        NG[Nginx :5173]
        API[FastAPI :8000]
        PG[(Postgres + pgvector)]
        RD[(Redis 7)]
    end

    FE -->|HTTP| NG
    NG -->|/api/*| API
    NG -->|static| NG
    API -->|SQL + vectors| PG
    API -->|cache + sessions| RD
```

### Data Flow

```mermaid
sequenceDiagram
    participant U as User Browser
    participant API as FastAPI
    participant PG as Postgres
    participant RD as Redis
    participant ML as SentenceTransformers

    U->>API: POST /api/track (view_item)
    API->>PG: Save Event
    API->>RD: Push to session history
    API-->>API: Background: rerank_session()
    API->>PG: Load product embeddings
    API->>ML: Compute session centroid
    API->>RD: Cache re-ranked recs

    U->>API: GET /api/v1/recommend/session/{sid}
    API->>PG: Load all products + embeddings
    API->>RD: Get session history
    API->>ML: Cosine similarity (centroid vs all)
    API->>PG: Popularity counts
    API-->>U: Ranked products (hybrid score)
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18 + Vite + TypeScript + Tailwind CSS |
| Backend | Python 3.13 + FastAPI + SQLModel + Uvicorn |
| Database | PostgreSQL 16 + pgvector extension |
| Cache | Redis 7 |
| ML / Embeddings | sentence-transformers (`all-MiniLM-L6-v2`) |
| Auth | JWT (python-jose + passlib/bcrypt) |
| Infra | Docker + docker-compose |

## Quick Start

### Option 1: Docker (recommended)

```bash
git clone <repo-url>
cd hyper-personalized-commerce
docker compose up --build
```

Wait ~2 minutes for the backend to seed data and generate embeddings. Then:
- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:5173/docs (via nginx proxy)

### Option 2: Local Development

```bash
# Start Postgres + Redis
docker compose up postgres redis -d

# Backend
cd backend
python -m venv .venv
.venv/Scripts/Activate.ps1  # Windows
pip install -r requirements.txt
python -m app.seed            # Seed 50 products
python -m scripts.embed_products  # Generate embeddings
uvicorn app.main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

## API Endpoints

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Create account, returns JWT |
| POST | `/api/v1/auth/login` | Login (OAuth2 form), returns JWT |
| GET | `/api/v1/auth/me` | Get current user (requires token) |

### Products
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/products` | List all products |
| GET | `/api/v1/products/{id}` | Get product detail |

### Recommendations
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/recommend/popular` | Trending products by view count |
| GET | `/api/v1/recommend/session/{sid}` | Session-aware hybrid recs |
| GET | `/api/v1/recommend/{user_id}` | Collaborative filtering recs |

### Tracking
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/track` | Track user event (view, click, add_to_cart) |

## Recommendation Engine

### Hybrid Scoring Formula

```
score = 0.20 × collaborative
      + 0.35 × session_content_similarity
      + 0.30 × category_affinity
      + 0.15 × popularity
```

| Signal | How it works |
|--------|-------------|
| **Collaborative** | SVD matrix factorization from user-item interactions (implicit library) |
| **Session Content** | Cosine similarity between session centroid embedding and product embeddings |
| **Category Affinity** | Frequency of category views in current session |
| **Popularity** | Normalized view counts across all users |

### Real-time Updates
1. User views a product → `POST /api/track`
2. Backend pushes product to Redis session history
3. Background task re-computes hybrid scores for the session
4. Frontend refetches carousel → new recommendations appear

### Cold Start Handling
- **New user (no session history)**: Falls back to `0.6 × collaborative + 0.4 × popularity`
- **Anonymous user (no login)**: Uses session-based signals only (content similarity + category + popularity)
- **No collaborative data**: Falls back to content similarity + category + popularity

## Scaling Thoughts

### Event Pipeline
Replace direct Postgres writes with **Apache Kafka** or **Redis Streams**:
- Events published to a topic → consumed by a worker
- Decouples API latency from event storage
- Enables event replay for model retraining

### Model Serving
- Move embedding inference to a dedicated **model-serving microservice** (e.g., Triton, TorchServe)
- Pre-compute embeddings on product create/update via async worker
- Cache embeddings in Redis for sub-ms retrieval

### Horizontal Scaling
- **API**: Stateless FastAPI behind a load balancer (multiple replicas)
- **Workers**: Separate containers for retraining (cron) and re-ranking (event-driven)
- **Database**: Read replicas for recommendation queries, primary for writes

### A/B Testing
- Route users to different recommendation weights (e.g., 50% → more collaborative, 50% → more content-based)
- Track click-through rate per variant
- Skeleton: randomize `W_COLLAB / W_SESSION / W_CATEGORY / W_POPULARITY` per session

### Cron Retrain
- Schedule collaborative model retraining every N hours:
  ```bash
  # In a cron container:
  python -m scripts.train_collaborative
  python -m scripts.embed_products  # if new products added
  ```
- Hot-swap model by updating Redis cache keys

## Project Structure

```
hyper-personalized-commerce/
├── docker-compose.yml          # Full stack: PG + Redis + Backend + Frontend
├── README.md
├── backend/
│   ├── Dockerfile
│   ├── entrypoint.sh           # Seed → embed → start server
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py             # FastAPI app + CORS + routers
│   │   ├── models.py           # SQLModel: Product, User, Event, Category
│   │   ├── seed.py             # Seed 50 products in 5 categories
│   │   ├── core/
│   │   │   ├── config.py       # Settings (DB, Redis, JWT)
│   │   │   ├── embeddings.py   # SentenceTransformer model + helpers
│   │   │   ├── redis.py        # Redis cache + session history
│   │   │   └── security.py     # JWT + bcrypt
│   │   ├── api/v1/
│   │   │   ├── auth.py         # Register, login, /me
│   │   │   ├── products.py     # CRUD
│   │   │   ├── recommendations.py  # Popular + session hybrid
│   │   │   ├── tracking.py     # Event tracking + re-rank
│   │   │   └── users.py        # User CRUD
│   │   ├── database/
│   │   │   └── session.py      # SQLModel engine + get_db
│   │   └── services/
│   │       └── recommender.py  # Hybrid scoring engine
│   └── scripts/
│       ├── embed_products.py   # Batch embed all products
│       └── train_collaborative.py  # Train SVD model
└── frontend/
    ├── Dockerfile
    ├── nginx.conf              # SPA + API proxy
    ├── src/
    │   ├── App.jsx
    │   ├── main.jsx
    │   ├── lib/
    │   │   ├── api.js          # Axios instance
    │   │   ├── AuthContext.jsx  # JWT auth context
    │   │   └── tracker.js      # Event tracking
    │   ├── components/
    │   │   ├── Navbar.jsx      # Auth-aware nav
    │   │   ├── Footer.jsx
    │   │   ├── ProductCard.jsx
    │   │   └── RecommendationCarousel.jsx
    │   └── pages/
    │       ├── Home.jsx        # Personalized + Trending carousels
    │       ├── ProductList.jsx
    │       ├── ProductDetail.jsx  # "You Might Also Like"
    │       ├── Cart.jsx
    │       ├── Login.jsx
    │       └── Register.jsx
    └── package.json
```

## License

MIT
