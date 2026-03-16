import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ContentChunk, QuizQuestion, SourceDocument
from app.schemas import GenerateQuizRequest, GenerateQuizResponse, QuizResponse, SourceDocumentOut
from app.services.llm_service import generate_questions_for_chunk
from app.services.vector_service import add_question_to_index, is_duplicate_question

router = APIRouter(tags=["Quiz"])


@router.get("/sources", response_model=List[SourceDocumentOut])
def list_sources(db: Session = Depends(get_db)):
    return db.query(SourceDocument).order_by(SourceDocument.created_at.desc()).all()


@router.get("/quiz", response_model=QuizResponse)
def get_quiz(
    topic: Optional[str] = Query(None),
    difficulty: Optional[str] = Query(None),
    subject: Optional[str] = Query(None),
    grade: Optional[int] = Query(None),
    source_id: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    q = db.query(QuizQuestion)

    if topic:
        q = q.filter(QuizQuestion.topic.ilike(f"%{topic}%"))
    if difficulty:
        if difficulty not in ("easy", "medium", "hard"):
            raise HTTPException(status_code=400, detail="difficulty must be easy, medium, or hard")
        q = q.filter(QuizQuestion.difficulty == difficulty)
    if subject:
        q = q.filter(QuizQuestion.subject.ilike(f"%{subject}%"))
    if grade is not None:
        q = q.filter(QuizQuestion.grade == grade)
    if source_id:
        chunk_ids = [c.chunk_id for c in db.query(ContentChunk.chunk_id).filter_by(source_id=source_id).all()]
        if not chunk_ids:
            return QuizResponse(questions=[], total=0)
        q = q.filter(QuizQuestion.chunk_id.in_(chunk_ids))

    total = q.count()
    rows = q.offset(offset).limit(limit).all()

    questions_out = [
        {
            "question_id": r.question_id,
            "question": r.question,
            "type": r.type,
            "options": r.options,
            "difficulty": r.difficulty,
            "subject": r.subject,
            "topic": r.topic,
            "grade": r.grade,
            "source_chunk_id": r.chunk_id,
        }
        for r in rows
    ]
    return QuizResponse(questions=questions_out, total=total)


@router.post("/generate-quiz", response_model=GenerateQuizResponse)
def generate_quiz(body: GenerateQuizRequest, db: Session = Depends(get_db)):
    source = db.query(SourceDocument).filter_by(source_id=body.source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail=f"source_id '{body.source_id}' not found.")

    chunks = db.query(ContentChunk).filter_by(source_id=body.source_id).all()
    if not chunks:
        raise HTTPException(status_code=404, detail="No chunks found for this source.")

    saved = 0
    for chunk in chunks:
        questions = generate_questions_for_chunk(
            text=chunk.text,
            subject=chunk.subject,
            grade=chunk.grade,
            topic=chunk.topic,
            num_questions=body.num_questions_per_chunk,
        )
        for q in questions:
            if is_duplicate_question(q["question"]):
                continue
            question_id = f"Q_{uuid.uuid4().hex[:10].upper()}"
            db.add(QuizQuestion(
                question_id=question_id,
                chunk_id=chunk.chunk_id,
                question=q["question"],
                type=q["type"],
                options=q.get("options"),
                answer=q["answer"],
                difficulty=q["difficulty"],
                subject=chunk.subject,
                topic=chunk.topic,
                grade=chunk.grade,
            ))
            db.flush()
            try:
                add_question_to_index(question_id, q["question"])
            except Exception:
                pass
            saved += 1

    db.commit()
    return GenerateQuizResponse(
        source_id=body.source_id,
        questions_generated=saved,
        message=f"{saved} new questions generated for source '{body.source_id}'.",
    )
