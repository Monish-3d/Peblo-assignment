from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON, Text, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(String, unique=True, index=True, nullable=False)
    filename = Column(String, nullable=False)
    grade = Column(Integer, nullable=True)
    subject = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.utcnow())

    chunks = relationship("ContentChunk", back_populates="source", cascade="all, delete-orphan")


class ContentChunk(Base):
    __tablename__ = "content_chunks"

    id = Column(Integer, primary_key=True, index=True)
    chunk_id = Column(String, unique=True, index=True, nullable=False)
    source_id = Column(String, ForeignKey("source_documents.source_id"), nullable=False)
    grade = Column(Integer, nullable=True)
    subject = Column(String, nullable=True)
    topic = Column(String, nullable=True)
    text = Column(Text, nullable=False)

    source = relationship("SourceDocument", back_populates="chunks")
    questions = relationship("QuizQuestion", back_populates="chunk", cascade="all, delete-orphan")


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id = Column(Integer, primary_key=True, index=True)
    question_id = Column(String, unique=True, index=True, nullable=False)
    chunk_id = Column(String, ForeignKey("content_chunks.chunk_id"), nullable=False)
    question = Column(Text, nullable=False)
    type = Column(String, nullable=False)       # MCQ | TrueFalse | FillBlank
    options = Column(JSON, nullable=True)
    answer = Column(String, nullable=False)
    difficulty = Column(String, nullable=False)  # easy | medium | hard
    subject = Column(String, nullable=True)
    topic = Column(String, nullable=True)
    grade = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.utcnow())

    chunk = relationship("ContentChunk", back_populates="questions")
    student_answers = relationship("StudentAnswer", back_populates="question")


class StudentAnswer(Base):
    __tablename__ = "student_answers"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, index=True, nullable=False)
    question_id = Column(String, ForeignKey("quiz_questions.question_id"), nullable=False)
    selected_answer = Column(String, nullable=False)
    is_correct = Column(Boolean, nullable=False)
    submitted_at = Column(DateTime, default=lambda: datetime.utcnow())

    question = relationship("QuizQuestion", back_populates="student_answers")


class StudentProfile(Base):
    __tablename__ = "student_profiles"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(String, unique=True, index=True, nullable=False)
    current_difficulty = Column(String, default="easy")
    correct_streak = Column(Integer, default=0)
    incorrect_streak = Column(Integer, default=0)
    total_correct = Column(Integer, default=0)
    total_attempted = Column(Integer, default=0)
    updated_at = Column(DateTime, default=lambda: datetime.utcnow())
