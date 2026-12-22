from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from fastapi.responses import Response
import os
import json
import requests
from dotenv import load_dotenv
from groq import Groq
from routes.auth_utils import get_current_parent_id

load_dotenv()

router = APIRouter()

groq_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

AZURE_SPEECH_KEY = os.getenv("AZURE_SPEECH_KEY")
AZURE_SPEECH_REGION = os.getenv("AZURE_SPEECH_REGION")

WORD_LISTS = {
    "english": ["ball", "water", "milk", "mama", "papa", "dog", "cat", "eat", "more", "up"],
    "urdu": ["گیند", "پانی", "دودھ", "ماما", "بابا", "کتا", "بلی", "کھاؤ", "اور", "اوپر"],
}

PHRASE_LISTS = {
    "english": [
        "I want water", "more please", "help me", "open the door",
        "I want milk", "my turn", "thank you", "I need help",
        "all done", "let's go outside",
    ],
    "urdu": [
        "مجھے پانی چاہیے", "اور دو", "میری مدد کرو", "دروازہ کھولو",
        "مجھے دودھ چاہیے", "میری باری ہے", "شکریہ", "مجھے مدد چاہیے",
        "ختم ہو گیا", "باہر چلتے ہیں",
    ],
}

VOICES = {
    "english": "en-US-JennyNeural",
    "urdu": "ur-PK-UzmaNeural",
}

LANGUAGE_NAMES = {
    "english": "English",
    "urdu": "Urdu",
}


@router.get("/teacher/words")
def get_words(language: str = "english", level: int = 1):
    source = PHRASE_LISTS if level == 2 else WORD_LISTS
    items = source.get(language, source["english"])
    return {"status": "success", "words": items}


def normalize(text: str) -> str:
    return text.strip().lower().replace(".", "").replace(",", "").replace("?", "").replace("!", "")


def ask_teacher_brain(target: str, heard_text: str, language: str, level: int) -> dict:
    language_name = LANGUAGE_NAMES.get(language, "English")
    unit = "phrase" if level == 2 else "word"

    system_prompt = (
        f"You are Wobble, a warm and very patient AI speech teacher for a young child "
        f"who may have a speech delay or autism. You speak only in {language_name}, "
        f"in short, simple, friendly sentences a young child can understand. "
        f"Keep every response under 15 words. NEVER use any language other than "
        f"{language_name} in your reply, and never translate or mix in another language.\n\n"
        f"You are currently helping the child learn to say the {unit} '{target}'. "
        f"The child just said: \"{heard_text}\".\n\n"
        f"Decide: did the child say the target {unit} correctly, even if pronounced "
        f"imperfectly the way a small child would (loose, partial, or simplified "
        f"pronunciation counts as correct)?\n"
        f"If correct: warmly praise them in {language_name} only.\n"
        f"If incorrect, unclear, or they said something different: kindly and gently "
        f"guide them back in {language_name} only, and clearly repeat the target {unit} "
        f"for them to try again. If they said something unrelated, briefly and warmly "
        f"acknowledge it in {language_name} before guiding them back. Never sound "
        f"frustrated or robotic.\n\n"
        'Respond ONLY with compact JSON, no markdown formatting, in exactly this shape: '
        '{"correct": true or false, "say": "your short spoken reply in ' + language_name + '"}'
    )

    try:
        completion = groq_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": heard_text or "(the child was silent)"},
            ],
            temperature=0.6,
            max_tokens=150,
        )
        raw = completion.choices[0].message.content.strip()
        raw = raw.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(raw)
        return {
            "correct": bool(parsed.get("correct", False)),
            "say": parsed.get("say", f"Let's try saying {target} again!"),
        }
    except Exception:
        return {
            "correct": False,
            "say": f"Let's try saying {target} again!",
        }


@router.post("/teacher/check-speech")
async def check_speech(
    target_word: str = Form(...),
    language: str = Form("english"),
    level: int = Form(1),
    audio: UploadFile = File(...),
    parent_id: str = Depends(get_current_parent_id),
):
    audio_bytes = await audio.read()

    if len(audio_bytes) < 2000:
        return {"status": "success", "heard": "", "target": target_word, "correct": False, "silence": True, "say": ""}

    try:
        transcription = groq_client.audio.transcriptions.create(
            file=(audio.filename or "attempt.webm", audio_bytes, audio.content_type or "audio/webm"),
            model="whisper-large-v3",
            language="ur" if language == "urdu" else "en",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Speech recognition failed: {str(e)}")

    heard_text = transcription.text or ""
    heard_norm = normalize(heard_text)

    if heard_norm == "":
        return {"status": "success", "heard": "", "target": target_word, "correct": False, "silence": True, "say": ""}

    brain_result = ask_teacher_brain(target_word, heard_text, language, level)

    return {
        "status": "success",
        "heard": heard_text,
        "target": target_word,
        "correct": brain_result["correct"],
        "silence": False,
        "say": brain_result["say"],
    }


def escape_ssml(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


@router.post("/teacher/speak")
def speak_text(
    text: str = Form(...),
    language: str = Form("english"),
    parent_id: str = Depends(get_current_parent_id),
):
    voice = VOICES.get(language, VOICES["english"])
    lang_code = "ur-PK" if language == "urdu" else "en-US"
    safe_text = escape_ssml(text)

    ssml = f"""
    <speak version='1.0' xml:lang='{lang_code}'>
        <voice name='{voice}'>
            <prosody rate="-25%" pitch="+2%">{safe_text}</prosody>
        </voice>
    </speak>
    """

    url = f"https://{AZURE_SPEECH_REGION}.tts.speech.microsoft.com/cognitiveservices/v1"
    headers = {
        "Ocp-Apim-Subscription-Key": AZURE_SPEECH_KEY,
        "Content-Type": "application/ssml+xml",
        "X-Microsoft-OutputFormat": "audio-24khz-96kbitrate-mono-mp3",
        "User-Agent": "TinyTalks",
    }

    try:
        response = requests.post(url, headers=headers, data=ssml.encode("utf-8"))
        if response.status_code != 200:
            raise HTTPException(status_code=500, detail=f"Azure TTS failed: {response.status_code} {response.text}")
        return Response(content=response.content, media_type="audio/mpeg")
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail=f"Azure TTS request failed: {str(e)}")