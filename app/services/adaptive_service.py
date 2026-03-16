from datetime import datetime
from sqlalchemy.orm import Session
from app.models import StudentProfile

DIFFICULTY_ORDER = ["easy", "medium", "hard"]
PROMOTE_AFTER = 3  # correct streak to go up
DEMOTE_AFTER = 2   # incorrect streak to go down


def get_or_create_profile(db: Session, student_id: str) -> StudentProfile:
    profile = db.query(StudentProfile).filter_by(student_id=student_id).first()
    if not profile:
        profile = StudentProfile(student_id=student_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_difficulty(db: Session, student_id: str, is_correct: bool) -> StudentProfile:
    profile = get_or_create_profile(db, student_id)

    profile.total_attempted += 1
    if is_correct:
        profile.total_correct += 1
        profile.correct_streak += 1
        profile.incorrect_streak = 0
    else:
        profile.incorrect_streak += 1
        profile.correct_streak = 0

    current_idx = DIFFICULTY_ORDER.index(profile.current_difficulty)

    if is_correct and profile.correct_streak >= PROMOTE_AFTER:
        new_idx = min(current_idx + 1, len(DIFFICULTY_ORDER) - 1)
        if new_idx != current_idx:
            profile.current_difficulty = DIFFICULTY_ORDER[new_idx]
            profile.correct_streak = 0
    elif not is_correct and profile.incorrect_streak >= DEMOTE_AFTER:
        new_idx = max(current_idx - 1, 0)
        if new_idx != current_idx:
            profile.current_difficulty = DIFFICULTY_ORDER[new_idx]
            profile.incorrect_streak = 0

    profile.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(profile)
    return profile
