import uuid
from typing import Any, Dict, List, Optional, TypedDict

from langgraph.graph import START, END, StateGraph
from sqlalchemy.orm import Session

from app.models import ContentChunk, QuizQuestion, SourceDocument
from app.services.llm_service import extract_topic, generate_questions_for_chunk
from app.services.pdf_service import clean_text as clean_text_fn, extract_text_from_pdf, parse_metadata_from_filename
from app.services.vector_service import add_question_to_index, is_duplicate_question

CHUNK_SIZE = 600
CHUNK_OVERLAP = 80
MIN_CHUNK_LENGTH = 80
QUESTIONS_PER_CHUNK = 2


class IngestionState(TypedDict):
    file_path: str
    filename: str
    db: Any
    raw_text: str
    clean_text: str
    grade: Optional[int]
    subject: Optional[str]
    source_id: str
    chunks: List[Dict]
    questions: List[Dict]
    deduplicated_questions: List[Dict]
    chunks_saved: int
    questions_saved: int
    error: Optional[str]


def node_extract_text(state: IngestionState) -> IngestionState:
    try:
        state["raw_text"] = extract_text_from_pdf(state["file_path"])
    except Exception as e:
        state["error"] = f"PDF extraction failed: {e}"
    return state


def node_clean_text(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    state["clean_text"] = clean_text_fn(state["raw_text"])
    return state


def split_into_chunks(text: str) -> List[str]:
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + CHUNK_SIZE, len(text))
        if end < len(text):
            para = text.rfind("\n\n", start, end)
            if para != -1 and para > start + CHUNK_SIZE // 2:
                end = para
            else:
                sent = max(text.rfind(". ", start, end), text.rfind("? ", start, end))
                if sent != -1 and sent > start + CHUNK_SIZE // 3:
                    end = sent + 1
                else:
                    word = text.rfind(" ", start, end)
                    if word != -1:
                        end = word
        chunk = text[start:end].strip()
        if len(chunk) >= MIN_CHUNK_LENGTH:
            chunks.append(chunk)
        start = end - CHUNK_OVERLAP if end - CHUNK_OVERLAP > start else end
    return chunks


def node_chunk_text(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    grade, subject = parse_metadata_from_filename(state["filename"])
    state["grade"] = grade
    state["subject"] = subject
    state["source_id"] = f"SRC_{uuid.uuid4().hex[:8].upper()}"
    state["chunks"] = [
        {"chunk_id": f"{state['source_id']}_CH_{i:03d}", "text": text, "topic": None}
        for i, text in enumerate(split_into_chunks(state["clean_text"]), start=1)
    ]
    return state


def node_infer_topics(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    for chunk in state["chunks"]:
        chunk["topic"] = extract_topic(chunk["text"])
    return state


def node_save_chunks(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    db: Session = state["db"]
    db.add(SourceDocument(
        source_id=state["source_id"],
        filename=state["filename"],
        grade=state["grade"],
        subject=state["subject"],
    ))
    for ch in state["chunks"]:
        db.add(ContentChunk(
            chunk_id=ch["chunk_id"],
            source_id=state["source_id"],
            grade=state["grade"],
            subject=state["subject"],
            topic=ch["topic"],
            text=ch["text"],
        ))
    db.commit()
    state["chunks_saved"] = len(state["chunks"])
    return state


def node_generate_questions(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    all_questions = []
    for ch in state["chunks"]:
        qs = generate_questions_for_chunk(
            text=ch["text"],
            subject=state["subject"],
            grade=state["grade"],
            topic=ch["topic"],
            num_questions=QUESTIONS_PER_CHUNK,
        )
        for q in qs:
            q["source_chunk_id"] = ch["chunk_id"]
            q["subject"] = state["subject"]
            q["grade"] = state["grade"]
            q["topic"] = ch["topic"]
        all_questions.extend(qs)
    state["questions"] = all_questions
    return state


def node_deduplicate(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    seen = set()
    unique = []
    for q in state["questions"]:
        text = q.get("question", "").strip().lower()
        if text in seen:
            continue
        seen.add(text)
        if is_duplicate_question(q["question"]):
            continue
        unique.append(q)
    state["deduplicated_questions"] = unique
    return state


def node_save_questions(state: IngestionState) -> IngestionState:
    if state.get("error"):
        return state
    db: Session = state["db"]
    saved = 0
    for q in state["deduplicated_questions"]:
        question_id = f"Q_{uuid.uuid4().hex[:10].upper()}"
        db.add(QuizQuestion(
            question_id=question_id,
            chunk_id=q["source_chunk_id"],
            question=q["question"],
            type=q["type"],
            options=q.get("options"),
            answer=q["answer"],
            difficulty=q["difficulty"],
            subject=q.get("subject"),
            topic=q.get("topic"),
            grade=q.get("grade"),
        ))
        db.flush()
        try:
            add_question_to_index(question_id, q["question"])
        except Exception:
            pass
        saved += 1
    db.commit()
    state["questions_saved"] = saved
    return state


def route(state: IngestionState) -> str:
    return "error" if state.get("error") else "ok"


def build_graph():
    graph = StateGraph(IngestionState)
    nodes = ["extract_text", "clean_text", "chunk_text", "infer_topics",
             "save_chunks", "generate_qs", "deduplicate", "save_questions"]

    graph.add_node("extract_text", node_extract_text)
    graph.add_node("clean_text", node_clean_text)
    graph.add_node("chunk_text", node_chunk_text)
    graph.add_node("infer_topics", node_infer_topics)
    graph.add_node("save_chunks", node_save_chunks)
    graph.add_node("generate_qs", node_generate_questions)
    graph.add_node("deduplicate", node_deduplicate)
    graph.add_node("save_questions", node_save_questions)

    graph.add_edge(START, 'extract_text')

    for i in range(len(nodes) - 1):
        graph.add_conditional_edges(nodes[i], route, {"ok": nodes[i + 1], "error": END})
    graph.add_edge(nodes[-1], END)
    return graph.compile()

ingestion_graph = build_graph()


def run_ingestion_pipeline(file_path: str, filename: str, db: Session) -> Dict:
    final = ingestion_graph.invoke({
        "file_path": file_path,
        "filename": filename,
        "db": db,
        "raw_text": "",
        "clean_text": "",
        "grade": None,
        "subject": None,
        "source_id": "",
        "chunks": [],
        "questions": [],
        "deduplicated_questions": [],
        "chunks_saved": 0,
        "questions_saved": 0,
        "error": None,
    })
    return {
        "source_id": final.get("source_id", ""),
        "grade": final.get("grade"),
        "subject": final.get("subject"),
        "chunks_saved": final.get("chunks_saved", 0),
        "questions_saved": final.get("questions_saved", 0),
        "error": final.get("error"),
    }
