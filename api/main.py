"""REST API for Recruitment Copilot (Milestone 2).

Run:   uvicorn api.main:app --reload --port 8000
Docs:  http://localhost:8000/docs   (interactive Swagger UI, try every endpoint from the browser)
"""
import sys
from pathlib import Path
from typing import List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi import FastAPI, File, Form, HTTPException, UploadFile  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from src.api import service  # noqa: E402
from src.config import SUPPORTED_EXTENSIONS  # noqa: E402
from src.embeddings.generator import get_embedder  # noqa: E402
from src.pipeline import ResumeParsingError  # noqa: E402

app = FastAPI(title="Recruitment Copilot API", version="3.0",
              description="Resume parsing, job description analysis, semantic matching, ranking, skill-gap reports, "
                          "interview questions, interview simulation and ATS integration.")

from api.interview_routes import router as interview_router  # noqa: E402

app.include_router(interview_router)


async def _profile(upload: UploadFile):
    name = upload.filename or "resume"
    if not name.lower().endswith(tuple(SUPPORTED_EXTENSIONS)):
        raise HTTPException(415, f"{name}: only PDF and DOCX files are supported.")
    try:
        return service.parse_upload(name, await upload.read())
    except ResumeParsingError as exc:
        raise HTTPException(422, f"{name}: {exc}")


async def _profiles(files: List[UploadFile]):
    if not files:
        raise HTTPException(400, "Upload at least one resume.")
    return [(f.filename or f"resume_{i}", await _profile(f)) for i, f in enumerate(files)]


def _job(description: str, title: str):
    if not description.strip():
        raise HTTPException(400, "job_description must not be empty.")
    job = service.job_from_text(description, title)
    if not job.required_skills:
        raise HTTPException(422, "No skills could be found in the job description.")
    return job


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "embedding_model": get_embedder().name}


@app.post("/parse", tags=["resume"], summary="Resume -> structured candidate profile")
async def parse(file: UploadFile = File(..., description="PDF or DOCX resume")):
    return (await _profile(file)).to_dict()


@app.post("/jobs/analyze", tags=["job"], summary="Job description -> structured requirement profile")
def analyze_job(job_description: str = Form(...), title: str = Form("")):
    return _job(job_description, title).to_dict()


@app.post("/match", tags=["matching"], summary="One resume vs one job: hiring score, gaps, learning plan")
async def match(file: UploadFile = File(...), job_description: str = Form(...), title: str = Form("")):
    return service.match_one(await _profile(file), _job(job_description, title))


@app.post("/rank", tags=["matching"], summary="Rank several resumes for one job")
async def rank(files: List[UploadFile] = File(...), job_description: str = Form(...), title: str = Form("")):
    return service.rank_many(await _profiles(files), _job(job_description, title))


@app.post("/skill-gap", tags=["skill gap"], summary="Skill-gap report with learning path for every resume sent")
async def skill_gap(files: List[UploadFile] = File(...), job_description: str = Form(...), title: str = Form("")):
    return JSONResponse(service.gap_reports(await _profiles(files), _job(job_description, title)))
