import os
import shutil
import tempfile

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.pipelines.ingestion_pipeline import run_ingestion_pipeline
from app.schemas import IngestResponse

router = APIRouter(tags=["Ingestion"])


@router.post("/ingest", response_model=IngestResponse)
async def ingest_pdf(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted.")

    tmp_dir = tempfile.mkdtemp()
    tmp_path = os.path.join(tmp_dir, file.filename)
    try:
        with open(tmp_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        result = run_ingestion_pipeline(file_path=tmp_path, filename=file.filename, db=db)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])

    return IngestResponse(
        source_id=result["source_id"],
        filename=file.filename,
        grade=result.get("grade"),
        subject=result.get("subject"),
        chunks_created=result["chunks_saved"],
        questions_generated=result["questions_saved"],
        message=f"Ingested '{file.filename}' - {result['chunks_saved']} chunks, {result['questions_saved']} questions.",
    )
