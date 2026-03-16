# Peblo AI — Content Ingestion & Adaptive Quiz Engine

A backend system that ingests educational PDFs, generates quiz questions using Google Gemini, and serves them via a REST API with adaptive difficulty based on student performance.

## Tech Stack

- **FastAPI** — REST API
- **LangGraph** — ingestion pipeline orchestration
- **Google Gemini** (`gemini-2.5-flash`) via LangChain — topic extraction and question generation
- **Google Embeddings** (`gemini-embedding-001`) + **FAISS** — duplicate question detection
- **SQLite + SQLAlchemy** — storage
- **pdfplumber** — PDF text extraction

## Project Structure

```
peblo_assignment/
├── main.py
├── requirements.txt
├── .env.example
├── app/
│   ├── main.py
│   ├── config.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── pipelines/
│   │   └── ingestion_pipeline.py
│   ├── routers/
│   │   ├── ingest.py
│   │   ├── quiz.py
│   │   └── student.py
│   └── services/
│       ├── pdf_service.py
│       ├── llm_service.py
│       ├── vector_service.py
│       └── adaptive_service.py
├── data/pdfs/                  ← place PDFs here
└── sample_outputs/
```

## Setup

```bash
# 1. Create and activate virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
copy .env.example .env         # Windows
# cp .env.example .env         # macOS/Linux
```

Open `.env` and fill in:
```
GEMINI_API_KEY=your_key_here
DATABASE_URL=sqlite:///./peblo.db
FAISS_INDEX_PATH=./faiss_index
```

Get a free Gemini API key at: https://aistudio.google.com

```bash
# 4. Run
python main.py
```

Server runs at http://localhost:8000 — interactive docs at http://localhost:8000/docs

## API Endpoints

### POST `/ingest`
Upload a PDF. Extracts text, chunks it, generates questions, and saves everything to the database.

```bash
curl -X POST http://localhost:8000/ingest \
  -F "file=@peblo_pdf_grade1_math_numbers.pdf"
```

Response:
```json
{
  "source_id": "SRC_A1B2C3D4",
  "filename": "peblo_pdf_grade1_math_numbers.pdf",
  "grade": 1,
  "subject": "Math",
  "chunks_created": 5,
  "questions_generated": 9,
  "message": "Ingested 'peblo_pdf_grade1_math_numbers.pdf' - 5 chunks, 9 questions."
}
```

---

### GET `/quiz`
Retrieve questions. All filters are optional and can be combined.

```bash
curl "http://localhost:8000/quiz"
curl "http://localhost:8000/quiz?difficulty=easy"
curl "http://localhost:8000/quiz?topic=shapes&difficulty=easy"
curl "http://localhost:8000/quiz?subject=Math&grade=1&limit=5"
curl "http://localhost:8000/quiz?source_id=SRC_A1B2C3D4"
```

Query params: `topic`, `difficulty` (easy/medium/hard), `subject`, `grade`, `source_id`, `limit` (default 10), `offset`

Response:
```json
{
  "questions": [
    {
      "question_id": "Q_3F8A12BC90",
      "question": "How many sides does a triangle have?",
      "type": "MCQ",
      "options": ["2", "3", "4", "5"],
      "difficulty": "easy",
      "subject": "Math",
      "topic": "Shapes",
      "grade": 1,
      "source_chunk_id": "SRC_A1B2C3D4_CH_001"
    }
  ],
  "total": 1
}
```

---

### POST `/generate-quiz`
Regenerate questions for a source that's already been ingested, without re-uploading the PDF.

```bash
curl -X POST http://localhost:8000/generate-quiz \
  -H "Content-Type: application/json" \
  -d '{"source_id": "SRC_A1B2C3D4", "num_questions_per_chunk": 3}'
```

---

### GET `/sources`
List all ingested source documents.

```bash
curl http://localhost:8000/sources
```

---

### POST `/submit-answer`
Submit a student's answer. Records the attempt and updates adaptive difficulty.

```bash
curl -X POST http://localhost:8000/submit-answer \
  -H "Content-Type: application/json" \
  -d '{
    "student_id": "S001",
    "question_id": "Q_3F8A12BC90",
    "selected_answer": "3"
  }'
```

Response:
```json
{
  "is_correct": true,
  "correct_answer": "3",
  "new_difficulty": "easy",
  "correct_streak": 1,
  "total_correct": 1,
  "total_attempted": 1,
  "message": "Correct!"
}
```

---

### GET `/student/{student_id}/profile`
View a student's current difficulty level and performance stats.

```bash
curl http://localhost:8000/student/S001/profile
```

Response:
```json
{
  "student_id": "S001",
  "current_difficulty": "medium",
  "correct_streak": 0,
  "incorrect_streak": 1,
  "total_correct": 3,
  "total_attempted": 4,
  "accuracy_percent": 75.0
}
```

---

## How the Ingestion Pipeline Works

When a PDF is uploaded, it goes through a **LangGraph** state machine with 8 sequential nodes:

```
extract_text → clean_text → chunk_text → infer_topics
    → save_chunks → generate_questions → deduplicate → save_questions
```

1. **extract_text** — pulls raw text from the PDF using pdfplumber
2. **clean_text** — removes page numbers, collapses extra whitespace
3. **chunk_text** — splits text into ~600 character chunks, breaking at paragraph/sentence boundaries. Also infers grade and subject from the filename
4. **infer_topics** — calls Gemini to label each chunk with a 2–4 word topic
5. **save_chunks** — writes the source document and all chunks to SQLite
6. **generate_questions** — calls Gemini per chunk to produce MCQ, TrueFalse, and FillBlank questions
7. **deduplicate** — checks each question against the FAISS index and drops near-duplicates (cosine similarity ≥ 0.92)
8. **save_questions** — saves surviving questions to SQLite and indexes them in FAISS

If any node fails, the pipeline stops early and returns the error.

## Question Types

| Type | Description |
|---|---|
| `MCQ` | 4 options, one correct answer |
| `TrueFalse` | Options are `["True", "False"]` |
| `FillBlank` | Sentence with a blank; `options` is null |

Every question includes `source_chunk_id` so it can be traced back to the exact chunk it came from.

## Adaptive Difficulty

Students start at `easy`. After each answer the system updates their profile:

- **3 correct answers in a row** → move up (easy → medium → hard)
- **2 wrong answers in a row** → move down (hard → medium → easy)
- Streak resets after any level change

## Database Schema

| Table | Purpose |
|---|---|
| `source_documents` | One row per ingested PDF |
| `content_chunks` | Text segments extracted from a PDF |
| `quiz_questions` | Generated questions linked to a chunk |
| `student_answers` | Every answer a student has submitted |
| `student_profiles` | Per-student difficulty level and streaks |

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | — | Required. Your Google Gemini API key |
| `DATABASE_URL` | `sqlite:///./peblo.db` | SQLAlchemy connection string |
| `FAISS_INDEX_PATH` | `./faiss_index` | Where the FAISS index is stored on disk |
