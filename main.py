from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pymongo import MongoClient
from dotenv import load_dotenv
import os
import requests
from routes.auth import router as auth_router
from routes.children import router as children_router
from routes.teacher import router as teacher_router

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=".*",
    allow_credentials=False,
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
FLASK_CRY_URL = "http://127.0.0.1:5001/classify-cause"

RESOURCES_CATALOG = [
    {
        "id": "cry-guide",
        "title": "Types of Baby Cry & Behavior Guide (Complete)",
        "description": "Research-backed acoustic cues, spectrogram & ML context, and calming steps.",
        "language": "en",
        "filename": "Types_of_Baby_Cry_and_Behavior_Guide.pdf",
        "file_url": "/api/resources/download/cry-guide",
    },
    {
        "id": "meltdown-en",
        "title": "Meltdown & Co-Regulation Guide (English PDF)",
        "description": "Sensory co-regulation, meltdown vs. tantrum, and recovery steps in English.",
        "language": "en",
        "filename": "Meltdown_Guide_English.pdf",
        "file_url": "/api/resources/download/meltdown-en",
    },
    {
        "id": "meltdown-ur",
        "title": "Meltdown & Co-Regulation Guide (Urdu PDF)",
        "description": "بچوں کے جذباتی دباؤ (میلٹ ڈاؤن) اور پرسکون کرنے کے طریقے — مکمل اردو گائیڈ۔",
        "language": "ur",
        "filename": "Meltdown_Guide_Urdu.pdf",
        "file_url": "/api/resources/download/meltdown-ur",
    },
]

CAUSE_INFO = {
    "hungry": {
        "cause": "Hunger / Early Feeding Cue",
        "sound_reflex": "Short rhythmic bursts / 'Neh' sucking cue",
        "advice": "Check feeding window, rooting/lip-smacking cues, and offer a calm feed or burp.",
        "advice_ur": "دودھ پلانے کا وقت، ہونٹ چٹخانے یا منہ کھولنے کے اشارے چیک کریں اور نرمی سے دودھ پلائیں یا ڈکار دلوائیں۔",
    },
    "tired": {
        "cause": "Tiredness / Sensory Overstimulation",
        "sound_reflex": "Prolonged fussy cry / yawning ('Owh') or gaze aversion",
        "advice": "Dim bright lights, lower room noise, reduce demands, and use calm rocking or co-regulation.",
        "advice_ur": "تیز روشنی اور شور کم کریں، غیر ضروری سرگرمیاں روکیں اور نرمی سے جھولا دے کر یا پرسکون انداز میں ساتھ دیں۔",
    },
    "pain_discomfort": {
        "cause": "Discomfort / Gas or Diaper Need",
        "sound_reflex": "Irregular fussing / 'Heh' or 'Eh' discomfort vocalization",
        "advice": "Check diaper comfort, clothing warmth, gentle tummy massage, or upright burping.",
        "advice_ur": "ڈائپر، کپڑوں کی گرمی چیک کریں، پیٹ کا ہلکا مساج کریں یا بچے کو کندھے سے لگا کر ڈکار دلوائیں۔",
    },
}

@app.get("/api/resources")
@app.get("/api/resources/")
def get_resources():
    return [
        {
            "id": item["id"],
            "title": item["title"],
            "description": item["description"],
            "language": item["language"],
            "file_url": item["file_url"],
        }
        for item in RESOURCES_CATALOG
    ]

@app.get("/api/resources/download/{doc_id}")
def download_resource(doc_id: str):
    item = next((r for r in RESOURCES_CATALOG if r["id"] == doc_id), None)
    if not item:
        raise HTTPException(status_code=404, detail=f"Resource '{doc_id}' not found.")
    path = os.path.join(PDF_DIR, item["filename"])
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"PDF file '{item['filename']}' not found in {PDF_DIR}.")
    return FileResponse(path, media_type="application/pdf", filename=item["filename"])

@app.post("/api/cry-analysis/analyze")
async def analyze_cry(file: UploadFile = File(...)):
    contents = await file.read()
    size_bytes = len(contents)

    if size_bytes < 500:
        return {
            "detected": False,
            "message": "Audio sample is too short. Please record at least 2-3 seconds.",
        }

    # Forward raw audio bytes to the Flask AST model service for real analysis
    try:
        flask_res = requests.post(
            FLASK_CRY_URL,
            data=contents,
            headers={"Content-Type": "application/octet-stream"},
            timeout=60,
        )
    except requests.exceptions.ConnectionError:
        return {
            "detected": False,
            "message": "Cry analysis engine is not running. Please start the Flask model server on port 5001 (python predict_server.py in ml_training folder).",
        }
    except requests.exceptions.Timeout:
        return {"detected": False, "message": "Cry analysis timed out. Please try again."}

    try:
        data = flask_res.json()
    except Exception as e:
        return {"detected": False, "message": f"Cry model returned non-JSON (HTTP {flask_res.status_code}): {flask_res.text[:400]}"}

    # Flask returned a rejection (silence / speech / noise / low confidence)
    if data.get("detected") is False:
        return {
            "detected": False,
            "message": data.get("message", "No clear baby cry detected."),
        }

    # Flask rejected with HTTP error
    if flask_res.status_code != 200:
        return {"detected": False, "message": data.get("error", f"Model returned HTTP {flask_res.status_code}")}

    pred = data.get("predicted_cause")
    info = CAUSE_INFO.get(pred)
    if not info:
        return {"detected": False, "message": f"Unknown cry class returned: {pred}"}

    confidence_pct = int(float(data.get("confidence", 0)) * 100)
    cause_label = info["cause"]
    if data.get("low_confidence_class"):
        cause_label += " (experimental)"

    return {
        "detected": True,
        "cause": cause_label,
        "confidence": f"{confidence_pct}%",
        "sound_reflex": info["sound_reflex"],
        "advice": info["advice"],
        "advice_ur": info["advice_ur"],
        "filename": file.filename,
        "bytes_analyzed": size_bytes,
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

from fastapi.responses import HTMLResponse

@app.get("/api/resources/view/meltdown-ur", response_class=HTMLResponse)
def view_meltdown_urdu():
    return """<!DOCTYPE html><html lang="ur" dir="rtl"><head>
<meta charset="UTF-8"><title>Meltdown Guide</title>
<link href="https://fonts.googleapis.com/css2?family=Noto+Nastaliq+Urdu:wght@400;700&display=swap" rel="stylesheet">
<style>
  body{font-family:'Noto Nastaliq Urdu',serif;max-width:700px;margin:40px auto;padding:30px;line-height:2.2;color:#1e293b;background:#fafaf9}
  h1{color:#15803D;text-align:center;font-size:28px;border-bottom:2px solid #15803D;padding-bottom:12px}
  h2{color:#065F46;font-size:20px;margin-top:24px}
  p{font-size:17px}
</style></head><body>
<h1>میلٹ ڈاؤن اور خود پر قابو پانے کی گائڈ</h1>
<h2>میلٹ ڈاؤن کیا ہے؟</h2>
<p>میلٹ ڈاؤن اس وقت ہوتا ہے جب بچہ حسی دباؤ، تھکن یا جذباتی اوورلوڈ کی وجہ سے خود پر قابو کھو دیتا ہے۔</p>
<h2>۱۔ ابتدائی علامات</h2>
<p>اونچی آوازوں سے پریشانی، تیز روشنی سے آنکھیں بند کرنا، چڑچڑاپن۔</p>
<h2>۲۔ پرسکون جگہ فراہم کریں</h2>
<p>بچے کو خاموش کمرے میں لے جائیں۔ روشنی کم کریں، شور ختم کریں۔</p>
<h2>۳۔ نرم سہارا دیں</h2>
<p>مختصر پرسکون جملے استعمال کریں: میں یہاں ہوں، تم محفوظ ہو۔</p>
<h2>۴۔ بحالی</h2>
<p>پانی پلائیں، کوئی آرام دہ چیز دیں، اور آہستہ آہستہ معمول پر واپس آئیں۔</p>
<h2>۵۔ یاد رکھیں</h2>
<p>میلٹ ڈاؤن کے دوران سزا کام نہیں کرتی۔ صبر اور محبت سب سے زیادہ مؤثر ہیں۔</p>
<h2>کب ڈاکٹر سے رجوع کریں؟</h2>
<p>اگر میلٹ ڈاؤن روزانہ ہو یا ایک گھنٹے سے زیادہ جاری رہے، تو ماہرِ اطفال سے رابطہ کریں۔</p>
<p style="text-align:center;margin-top:30px"><button onclick="window.print()" style="padding:10px 20px;background:#15803D;color:white;border:none;border-radius:6px;cursor:pointer">Print / Save as PDF</button></p>
</body></html>"""


@app.get("/api/children/{child_id}/distress-events")
def get_distress_events(child_id: str):
    from bson import ObjectId
    try:
        oid = ObjectId(child_id)
    except Exception:
        return {"events": []}
    parent = db.parents.find_one({"children._id": oid})
    if not parent:
        return {"events": []}
    for child in parent.get("children", []):
        if child.get("_id") == oid:
            return {"events": child.get("progress", {}).get("distress_events", [])}
    return {"events": []}


from pydantic import BaseModel

class GameScorePayload(BaseModel):
    game_type: str
    score: int
    total: int
    duration_seconds: int = 0

@app.post("/api/children/{child_id}/game-score")
def save_game_score(child_id: str, payload: GameScorePayload):
    """FR-46: Save game score when session ends."""
    from bson import ObjectId
    from datetime import datetime
    try:
        oid = ObjectId(child_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid child_id")
    event = {
        "game_type": payload.game_type,
        "score": payload.score,
        "total": payload.total,
        "percentage": round(100 * payload.score / payload.total) if payload.total else 0,
        "duration_seconds": payload.duration_seconds,
        "played_at": datetime.utcnow().isoformat(),
    }
    result = db.parents.update_one(
        {"children._id": oid},
        {"$push": {"children.$.progress.games_played": event}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Child not found")
    return {"saved": True, "event": event}
