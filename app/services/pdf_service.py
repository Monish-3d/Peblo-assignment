import re
from typing import Optional, Tuple
import pdfplumber


def extract_text_from_pdf(file_path: str) -> str:
    text_parts = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n\n".join(text_parts)


def clean_text(raw_text: str) -> str:
    text = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    # remove lines that are just page numbers
    text = re.sub(r"^\s*\d{1,3}\s*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def parse_metadata_from_filename(filename: str) -> Tuple[Optional[int], Optional[str]]:
    """Try to extract grade and subject from filenames like peblo_pdf_grade4_english_grammar.pdf"""
    name = filename.lower()

    grade = None
    grade_match = re.search(r"grade\s*(\d+)", name)
    if grade_match:
        grade = int(grade_match.group(1))

    subject = None
    subject_keywords = {
        "Math": ["math", "numbers", "counting", "shapes", "geometry"],
        "English": ["english", "grammar", "vocabulary", "writing", "reading"],
        "Science": ["science", "plants", "animals", "biology", "physics", "chemistry"],
    }
    for subj, keywords in subject_keywords.items():
        if any(kw in name for kw in keywords):
            subject = subj
            break

    return grade, subject
