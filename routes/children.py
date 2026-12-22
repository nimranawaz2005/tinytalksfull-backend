from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from pymongo import MongoClient
from bson import ObjectId
from dotenv import load_dotenv
import os
from typing import Optional
from routes.auth_utils import get_current_parent_id
from datetime import datetime

load_dotenv()

router = APIRouter()

client = MongoClient(os.getenv("MONGODB_URI"))
db = client["tinytalks"]
parents_collection = db["parents"]


# A child profile needs only a name, a language and a level.
class ChildProfile(BaseModel):
    name: str
    preferred_language: str = "english"
    learning_level: int = 1


class UpdateChildProfile(BaseModel):
    name: Optional[str] = None
    preferred_language: Optional[str] = None
    learning_level: Optional[int] = None


class WordProgressRequest(BaseModel):
    word: str


@router.post("/children")
def add_child(data: ChildProfile, parent_id: str = Depends(get_current_parent_id)):
    child_doc = {
        "_id": ObjectId(),
        "name": data.name,
        "preferred_language": data.preferred_language,
        "learning_level": data.learning_level,
        "progress": {
            "words_learned": [],
            "games_played": [],
            "pictures_tapped": []
        }
    }

    result = parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$push": {"children": child_doc}}
    )

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Parent not found")

    return {"status": "success", "message": "Child profile added", "child_id": str(child_doc["_id"])}


@router.get("/children")
def get_children(parent_id: str = Depends(get_current_parent_id)):
    parent = parents_collection.find_one({"_id": ObjectId(parent_id)})
    if not parent:
        raise HTTPException(status_code=404, detail="Parent not found")

    children = parent.get("children", [])
    for child in children:
        child["_id"] = str(child["_id"])

    return {"status": "success", "children": children}


@router.put("/children/{child_id}")
def update_child(
    child_id: str,
    data: UpdateChildProfile,
    parent_id: str = Depends(get_current_parent_id),
):
    update_fields = {
        f"children.$.{k}": v for k, v in data.dict(exclude_unset=True).items()
    }
    if not update_fields:
        raise HTTPException(status_code=400, detail="No fields to update")

    result = parents_collection.update_one(
        {"_id": ObjectId(parent_id), "children._id": ObjectId(child_id)},
        {"$set": update_fields},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Child not found")

    return {"status": "success", "message": "Child profile updated"}


@router.delete("/children/{child_id}")
def delete_child(child_id: str, parent_id: str = Depends(get_current_parent_id)):
    result = parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$pull": {"children": {"_id": ObjectId(child_id)}}}
    )
    if result.modified_count == 0:
        raise HTTPException(status_code=404, detail="Child not found")
    return {"status": "success", "message": "Child profile deleted"}


@router.post("/children/{child_id}/progress/word")
def record_word_learned(
    child_id: str,
    data: WordProgressRequest,
    parent_id: str = Depends(get_current_parent_id),
):
    result = parents_collection.update_one(
        {"_id": ObjectId(parent_id), "children._id": ObjectId(child_id)},
        {"$addToSet": {"children.$.progress.words_learned": data.word}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Child not found")
    return {"status": "success"}


@router.post("/children/{child_id}/distress-event")
def log_distress_event(
    child_id: str,
    parent_id: str = Depends(get_current_parent_id),
):
    event = {"timestamp": datetime.utcnow().isoformat()}
    result = parents_collection.update_one(
        {"_id": ObjectId(parent_id), "children._id": ObjectId(child_id)},
        {"$push": {"children.$.progress.distress_events": event}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Child not found")
    return {"status": "success"}