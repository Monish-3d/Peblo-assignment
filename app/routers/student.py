from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import QuizQuestion, StudentAnswer
from app.schemas import StudentProfileResponse, SubmitAnswerRequest, SubmitAnswerResponse
from app.services.adaptive_service import get_or_create_profile, update_difficulty

router = APIRouter(tags=["Student"])


@router.post("/submit-answer", response_model=SubmitAnswerResponse)
def submit_answer(body: SubmitAnswerRequest, db: Session = Depends(get_db)):
    question = db.query(QuizQuestion).filter_by(question_id=body.question_id).first()
    if not question:
        raise HTTPException(status_code=404, detail=f"Question '{body.question_id}' not found.")

    is_correct = body.selected_answer.strip().lower() == question.answer.strip().lower()

    db.add(StudentAnswer(
        student_id=body.student_id,
        question_id=body.question_id,
        selected_answer=body.selected_answer,
        is_correct=is_correct,
    ))
    db.commit()

    profile = update_difficulty(db, body.student_id, is_correct)

    return SubmitAnswerResponse(
        is_correct=is_correct,
        correct_answer=question.answer,
        new_difficulty=profile.current_difficulty,
        correct_streak=profile.correct_streak,
        total_correct=profile.total_correct,
        total_attempted=profile.total_attempted,
        message="Correct!" if is_correct else f"Incorrect. The correct answer was: {question.answer}",
    )


@router.get("/student/{student_id}/profile", response_model=StudentProfileResponse)
def get_student_profile(student_id: str, db: Session = Depends(get_db)):
    profile = get_or_create_profile(db, student_id)
    attempted = profile.total_attempted or 1
    return StudentProfileResponse(
        student_id=profile.student_id,
        current_difficulty=profile.current_difficulty,
        correct_streak=profile.correct_streak,
        incorrect_streak=profile.incorrect_streak,
        total_correct=profile.total_correct,
        total_attempted=profile.total_attempted,
        accuracy_percent=round((profile.total_correct / attempted) * 100, 1),
    )
