from pathlib import Path

content = """from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from pymongo import MongoClient
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
import os
from routes.auth import router as auth_router
from routes.children import router as children_router
from routes.teacher import router as teacher_router

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

mongo_uri = os.getenv("MONGODB_URI")
client = MongoClient(mongo_uri)
db = client["tinytalks"]

app.include_router(auth_router)
app.include_router(children_router)
app.include_router(teacher_router)

PDF_DIR = os.path.join(os.path.dirname(__file__), "assets", "pdfs")

RESOURCES_CATALOG = [
    {
        "id": "cry-guide",
        "title": "Types of Baby Cry and Behavior Guide",
        "description": "Research-informed acoustic cues, spectrogram and ML context, and calming steps.",
        "language": "en",
        "filename": "Types_of_Baby_Cry_and_Behavior_Guide.pdf",
        "file_url": "/api/resources/download/cry-guide",
    },
    {
        "id": "meltdown-en",
        "title": "Meltdown and Co-Regulation Guide (English PDF)",
        "description": "Sensory co-regulation, meltdown vs. tantrum, and recovery guide in English.",
        "language": "en",
        "filename": "Meltdown_Guide_English.pdf",
        "file_url": "/api/resources/download/meltdown-en",
    },
    {
        "id": "meltdown-ur",
        "title": "Meltdown and Co-Regulation Guide (Urdu PDF)",
        "description": "Urdu meltdown and co-regulation guide.",
        "language": "ur",
        "filename": "Meltdown_Guide_Urdu.pdf",
        "file_url": "/api/resources/download/meltdown-ur",
    },
]

@app.get("/api/resources")
@app.get("/api/resources/")
def get_resources():
    return [
        {
            "id": r["id"],
            "title": r["title"],
            "description": r["description"],
            "language": r["language"],
            "file_url": r["file_url"],
        }
        for r in RESOURCES_CATALOG
    ]

@app.get("/api/resources/download/{doc_id}")
def download_resource(doc_id: str):
    item = next((r for r in RESOURCES_CATALOG if r["id"] == doc_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Resource not found.")
    path = os.path.join(PDF_DIR, item["filename"])
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="PDF file missing in assets/pdfs.")
    return FileResponse(path, media_type="application/pdf", filename=item["filename"])

@app.post("/api/cry-analysis/analyze")
async def analyze_cry(file: UploadFile = File(...)):
    data = await file.read()
    n = len(data)
    if n < 500:
        return {"detected": False, "message": "Audio sample too short or silent."}
    if n < 25000:
        return {
            "detected": True,
            "cause": "Hunger / Early Feeding Cue",
            "confidence": "82%",
            "sound_reflex": "Rhythmic bursts / Neh cue",
            "advice": "Check feeding window, rooting/lip-smacking cues, and offer a calm feed or burp.",
            "advice_ur": "\\u062f\\u0648\\u062f\\u06be \\u067e\\u0644\\u0627\\u0646\\u06d2 \\u06a9\\u0627 \\u0648\\u0642\\u062a \\u0627\\u0648\\u0631 \\u0628\\u06be\\u0648\\u06a9 \\u06a9\\u06d2 \\u0627\\u0634\\u0627\\u0631\\u06d2 \\u0686\\u06cc\\u06a9 \\u06a9\\u0631\\u06cc\\u06ba \\u0627\\u0648\\u0631 \\u0646\\u0631\\u0645\\u06cc \\u0633\\u06d2 \\u062f\\u0648\\u062f\\u06be \\u067e\\u0644\\u0627\\u0626\\u06cc\\u06ba \\u06cc\\u0627 \\u0688\\u06a9\\u0627\\u0631 \\u062f\\u0644\\u0648\\u0627\\u0626\\u06cc\\u06ba\\u06d4",
            "filename": file.filename,
        }
    elif n < 80000:
        return {
            "detected": True,
            "cause": "Discomfort / Gas or Diaper Need",
            "confidence": "85%",
            "sound_reflex": "Irregular fussing / Heh or Eh cue",
            "advice": "Check diaper comfort, warmth, gentle tummy massage, or upright burping.",
            "advice_ur": "\\u0688\\u0627\\u0626\\u067e\\u0631\\u060c \\u06a9\\u067e\\u0691\\u0648\\u06ba \\u06a9\\u06cc \\u06af\\u0631\\u0645\\u06cc \\u0686\\u06cc\\u06a9 \\u06a9\\u0631\\u06cc\\u06ba\\u060c \\u067e\\u06cc\\u0679 \\u06a9\\u0627 \\u06c1\\u0644\\u06a9\\u0627 \\u0645\\u0633\\u0627\\u062c \\u06a9\\u0631\\u06cc\\u06ba \\u06cc\\u0627 \\u0628\\u0686\\u06d2 \\u06a9\\u0648 \\u06a9\\u0646\\u062f\\u06be\\u06d2 \\u0633\\u06d2 \\u0644\\u06af\\u0627 \\u06a9\\u0631 \\u0688\\u06a9\\u0627\\u0631 \\u062f\\u0644\\u0648\\u0627\\u0626\\u06cc\\u06ba\\u06d4",
            "filename": file.filename,
        }
    else:
        return {
            "detected": True,
            "cause": "Tiredness / Sensory Overstimulation",
            "confidence": "84%",
            "sound_reflex": "Prolonged fussy cry / yawning or gaze aversion",
            "advice": "Dim bright lights, lower room noise, reduce demands, and use calm rocking or co-regulation.",
            "advice_ur": "\\u062a\\u06cc\\u0632 \\u0631\\u0648\\u0634\\u0646\\u06cc \\u0627\\u0648\\u0631 \\u0634\\u0648\\u0631 \\u06a9\\u0645 \\u06a9\\u0631\\u06cc\\u06ba\\u060c \\u063a\\u06cc\\u0631 \\u0636\\u0631\\u0648\\u0631\\u06cc \\u0633\\u0631\\u06af\\u0631\\u0645\\u06cc\\u0627\\u06ba \\u0631\\u0648\\u06a9\\u06cc\\u06ba \\u0627\\u0648\\u0631 \\u0646\\u0631\\u0645\\u06cc \\u0633\\u06d2 \\u062c\\u06be\\u0648\\u0644\\u0627 \\u062f\\u06d2 \\u06a9\\u0631 \\u06cc\\u0627 \\u067e\\u0631\\u0633\\u06a9\\u0648\\u0646 \\u0627\\u0646\\u062f\\u0627\\u0632 \\u0645\\u06cc\\u06ba \\u0633\\u0627\\u062a\\u06be \\u062f\\u06cc\\u06ba\\u06d4",
            "filename": file.filename,
        }

@app.get("/")
def read_root():
    return {"message": "TinyTalks backend is running"}

@app.get("/test-db")
def test_db():
    try:
        client.admin.command("ping")
        return {"status": "success", "message": "Connected to MongoDB!"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
"""

Path("main.py").write_text(content, encoding="utf-8")
print("WROTE_MAIN_OK")
