from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


# ------ Ingestion----------------------------------------

class IngestResponse(BaseModel):
    source_id: str
    filename: str
    grade: Optional[int]
    subject: Optional[str]
    chunks_created: int
    questions_generated: int
    message: str


# -------------------- Quiz ------------------------------

class QuizQuestionOut(BaseModel):
    question_id: str
    question: str
    type: str
    options: Optional[List[str]] = None
    difficulty: str
    subject: Optional[str] = None
    topic: Optional[str] = None
    grade: Optional[int] = None
    source_chunk_id: str

    class Config:
        from_attributes = True


class QuizResponse(BaseModel):
    questions: List[QuizQuestionOut]
    total: int


# ----- Generate Quiz -------------------------------------------

class GenerateQuizRequest(BaseModel):
    source_id: str
    num_questions_per_chunk: int = 3


class GenerateQuizResponse(BaseModel):
    source_id: str
    questions_generated: int
    message: str

# ------------------ Answer Submission -----------------------

class SubmitAnswerRequest(BaseModel):
    student_id: str
    question_id: str
    selected_answer: str


class SubmitAnswerResponse(BaseModel):
    is_correct: bool
    correct_answer: str
    new_difficulty: str
    correct_streak: int
    total_correct: int
    total_attempted: int
    message: str


# --------Student Profile ----------------------------------------

class StudentProfileResponse(BaseModel):
    student_id: str
    current_difficulty: str
    correct_streak: int
    incorrect_streak: int
    total_correct: int
    total_attempted: int
    accuracy_percent: float


# ------- Source Listing ----------------------------------

class SourceDocumentOut(BaseModel):
    source_id: str
    filename: str
    grade: Optional[int]
    subject: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
