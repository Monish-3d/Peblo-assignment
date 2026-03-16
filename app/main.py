from fastapi import FastAPI
from app.database import Base, engine
from app.routers import ingest, quiz, student

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Peblo AI Quiz Engine")

app.include_router(ingest.router)
app.include_router(quiz.router)
app.include_router(student.router)


@app.get("/")
def root():
    return {"message": "Peblo AI Quiz Engine is running", "docs": "/docs"}
