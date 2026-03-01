# PlagiarismCheck

**Free, open-source academic plagiarism checker.** Paste text or upload a PDF/DOCX and get an instant similarity report with highlighted suspicious sentences.

![Screenshot placeholder](https://via.placeholder.com/900x500?text=PlagiarismCheck+Screenshot)

---

## Features

- **Text input** — paste raw text or upload PDF, DOCX, or TXT files (up to 20 MB)
- **Offline-capable engine** — TF-IDF cosine similarity + bigram/trigram Jaccard similarity, no internet required for Quick Check
- **Deep Check mode** — queries Semantic Scholar, CrossRef, and Wikipedia APIs for real academic sources
- **Sentence-level results** — every sentence is scored individually and colour-coded (green / yellow / red)
- **Source list** — matched sources with titles, URLs, DOIs, and similarity percentages
- **Download PDF report** — full breakdown exportable as a PDF
- **Docker-ready** — run the entire stack with one command

---

## How It Works

### Similarity Engine (`engine.py`)

1. **Tokenisation** — text is split into sentences using NLTK's `sent_tokenize` and into paragraphs on blank lines
2. **TF-IDF Cosine Similarity** — scikit-learn `TfidfVectorizer` (unigram + bigram) converts text to vectors; `cosine_similarity` measures the angle between them (paragraph-level)
3. **N-gram Jaccard Similarity** — bigram and trigram sets are built from tokens (stop words removed); Jaccard index = `|intersection| / |union|` (sentence-level)
4. **Combined Score** — `0.60 × cosine + 0.40 × Jaccard`

### Source APIs (`sources.py`)

| API | What is queried | What is returned |
|-----|----------------|------------------|
| [Semantic Scholar](https://api.semanticscholar.org/) | Top 3 key sentences from the text | Paper title + abstract |
| [CrossRef](https://api.crossref.org/) | Top 2 key sentences | DOI + abstract snippet |
| [Wikipedia](https://en.wikipedia.org/api/rest_v1/) | Top 5 noun phrases (NLTK) | Page extract summary |

All APIs are free and require no keys.

---

## Quick Start

### Option 1 — Docker (recommended)

```bash
git clone https://github.com/your-username/plagiarism-checker.git
cd plagiarism-checker
docker-compose up
```

Open [http://localhost:3000](http://localhost:3000).

---

### Option 2 — Manual Setup

#### Backend (Python 3.10+)

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

The API will be running at `http://localhost:8000`.  
Interactive docs: `http://localhost:8000/docs`

#### Frontend (Node 18+)

```bash
cd frontend
cp .env.example .env.local   # edit if your backend runs elsewhere
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Health check |
| `POST` | `/api/check` | Check a text string |
| `POST` | `/api/check/file` | Upload a PDF/DOCX/TXT |
| `GET` | `/api/report/{id}` | Download the PDF report |

### POST `/api/check`

```json
{
  "text": "Your document text here...",
  "deep_check": true,
  "title": "My Paper"
}
```

### POST `/api/check/file`

`multipart/form-data` with fields:
- `file` — the document file
- `deep_check` — `"true"` or `"false"`

---

## Project Structure

```
plagiarism-checker/
├── backend/
│   ├── main.py           # FastAPI app — endpoints
│   ├── extractor.py      # PDF / DOCX / TXT extraction
│   ├── engine.py         # TF-IDF + n-gram similarity
│   ├── sources.py        # Semantic Scholar / CrossRef / Wikipedia
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── page.tsx       # Main page
│   │   │   ├── layout.tsx
│   │   │   └── globals.css
│   │   ├── components/
│   │   │   ├── UploadZone.tsx
│   │   │   ├── ResultsView.tsx
│   │   │   ├── ScoreGauge.tsx
│   │   │   ├── HighlightedText.tsx
│   │   │   └── SourceList.tsx
│   │   └── types/index.ts
│   ├── package.json
│   ├── tailwind.config.js
│   ├── next.config.js
│   └── Dockerfile
├── docker-compose.yml
├── .gitignore
└── README.md
```

---

## Deploying for Free

### Backend → Render.com

1. Push the repo to GitHub.
2. Go to [render.com](https://render.com) → **New Web Service**.
3. Select your repo, set the **Root Directory** to `backend`.
4. Runtime: **Python 3**, Build command: `pip install -r requirements.txt`, Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`.
5. Click **Create Web Service**. Note the URL (e.g., `https://plagiarism-api.onrender.com`).

### Frontend → Vercel

1. Go to [vercel.com](https://vercel.com) → **New Project**.
2. Import the repo, set **Root Directory** to `frontend`.
3. Add environment variable: `NEXT_PUBLIC_API_URL` = your Render backend URL.
4. Click **Deploy**.

---

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Backend API base URL |

---

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/my-feature`
3. Commit your changes: `git commit -m 'Add my feature'`
4. Push: `git push origin feature/my-feature`
5. Open a Pull Request

Ideas for contributions:
- Add support for more file formats (EPUB, LaTeX)
- Integrate additional free APIs (PubMed, arXiv)
- Add a database to cache results
- Add multi-language support

---

## License

MIT License — free to use, modify, and distribute.
