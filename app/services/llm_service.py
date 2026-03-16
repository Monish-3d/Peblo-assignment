import json
import re
from typing import Any, Dict, List, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from app.config import GEMINI_API_KEY

llm = ChatGoogleGenerativeAI(
    model="gemini-3-flash-preview",
    google_api_key=GEMINI_API_KEY,
    temperature=0.3,
    convert_system_message_to_human=True,
)

TOPIC_PROMPT = ChatPromptTemplate.from_messages([
    ("user", "Extract the main educational topic from this text in 2-4 words. Return ONLY the topic.\n\nText:\n{text}")
])

QUIZ_PROMPT = ChatPromptTemplate.from_messages([
    ("user", (
        "You are a quiz creator for grade {grade} {subject} students.\n"
        "Generate exactly {num_questions} quiz questions from the content below.\n"
        "Topic: {topic}\n"
        "Content:\n{text}\n"
        "Return ONLY a valid JSON array with no markdown fences.\n"
        "Each question must be one of these formats:\n"
        "MCQ: {{\"question\":\"...\",\"type\":\"MCQ\",\"options\":[\"A\",\"B\",\"C\",\"D\"],\"answer\":\"correct option\",\"difficulty\":\"easy|medium|hard\"}}\n"
        "TrueFalse: {{\"question\":\"...\",\"type\":\"TrueFalse\",\"options\":[\"True\",\"False\"],\"answer\":\"True or False\",\"difficulty\":\"easy|medium|hard\"}}\n"
        "FillBlank: {{\"question\":\"The ___ has three sides.\",\"type\":\"FillBlank\",\"options\":null,\"answer\":\"word\",\"difficulty\":\"easy|medium|hard\"}}\n\n"
        "Rules:\n"
        "- difficulty must be exactly: easy, medium, or hard\n"
        "- MCQ must have exactly 4 options; answer must match one option\n"
        "- Questions must be based only on the provided content\n"
        "- Use language appropriate for grade {grade}\n"
    ))
])


def _strip_fences(text: str) -> str:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    return text.strip()


def extract_topic(text: str) -> str:
    try:
        chain = TOPIC_PROMPT | llm | StrOutputParser()
        return chain.invoke({"text": text[:600]}).strip()
    except Exception:
        return "General"


def generate_questions_for_chunk(
    text: str,
    subject: Optional[str],
    grade: Optional[int],
    topic: Optional[str],
    num_questions: int = 3,
) -> List[Dict[str, Any]]:
    try:
        chain = QUIZ_PROMPT | llm | StrOutputParser()
        raw = chain.invoke({
            "text": text,
            "subject": subject or "General",
            "grade": str(grade) if grade else "Unknown",
            "topic": topic or "General",
            "num_questions": num_questions,
        })

        try:
            questions = json.loads(_strip_fences(raw))
        except json.JSONDecodeError:
            return []

        if not isinstance(questions, list):
            return []

        valid = []
        for q in questions:
            if q.get("type") not in ("MCQ", "TrueFalse", "FillBlank"):
                continue
            if not q.get("question") or not q.get("answer"):
                continue
            if q.get("difficulty") not in ("easy", "medium", "hard"):
                q["difficulty"] = "easy"
            if q["type"] in ("MCQ", "TrueFalse") and not isinstance(q.get("options"), list):
                continue
            valid.append(q)

        return valid

    except Exception:
        return []
