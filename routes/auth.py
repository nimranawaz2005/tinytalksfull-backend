from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from passlib.context import CryptContext
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError
from bson import ObjectId
from datetime import datetime, timedelta
from jose import jwt
from dotenv import load_dotenv
import os
import re
from routes.auth_utils import get_current_parent_id

load_dotenv()

router = APIRouter()

client = MongoClient(os.getenv("MONGODB_URI"))
db = client["tinytalks"]
parents_collection = db["parents"]

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

JWT_SECRET = os.getenv("JWT_SECRET")

# Usernames must be unique, ignoring capital letters. The database enforces this too.
try:
    parents_collection.create_index(
        "username", unique=True, collation={"locale": "en", "strength": 2}
    )
except Exception as e:
    print("WARNING: username uniqueness index not created. Delete duplicate usernames in MongoDB Atlas, then restart.", e)


def find_user_by_username(username: str):
    clean = username.strip()
    return parents_collection.find_one(
        {"username": {"$regex": f"^{re.escape(clean)}$", "$options": "i"}}
    )


class SignupRequest(BaseModel):
    name: str
    username: str
    password: str
    security_question_1: str
    security_answer_1: str
    security_question_2: str
    security_answer_2: str
    accepted_terms: bool


class UsernameCheckRequest(BaseModel):
    username: str


@router.post("/check-username")
def check_username(data: UsernameCheckRequest):
    if not data.username.strip():
        return {"available": False}
    return {"available": find_user_by_username(data.username) is None}


@router.post("/signup")
def signup(data: SignupRequest):
    username = data.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Please enter a username")

    if not data.accepted_terms:
        raise HTTPException(status_code=400, detail="You must accept the terms and conditions")

    if data.security_question_1 == data.security_question_2:
        raise HTTPException(status_code=400, detail="Please choose two different security questions")

    if find_user_by_username(username):
        raise HTTPException(status_code=400, detail="This username is already taken")

    hashed_password = pwd_context.hash(data.password)
    hashed_answer_1 = pwd_context.hash(data.security_answer_1.strip().lower())
    hashed_answer_2 = pwd_context.hash(data.security_answer_2.strip().lower())

    parent_doc = {
        "name": data.name,
        "username": username,
        "password": hashed_password,
        "security_question_1": data.security_question_1,
        "security_answer_1": hashed_answer_1,
        "security_question_2": data.security_question_2,
        "security_answer_2": hashed_answer_2,
        "push_notifications_enabled": True,
        "camera_consent_given": False,
        "children": []
    }

    try:
        result = parents_collection.insert_one(parent_doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="This username is already taken")

    return {"status": "success", "message": "Account created", "parent_id": str(result.inserted_id)}


class LoginRequest(BaseModel):
    username: str
    password: str


def create_access_token(parent_id: str):
    expire = datetime.utcnow() + timedelta(days=7)
    payload = {"sub": parent_id, "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


@router.post("/login")
def login(data: LoginRequest):
    parent = find_user_by_username(data.username)
    if not parent:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not pwd_context.verify(data.password, parent["password"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(str(parent["_id"]))

    return {
        "status": "success",
        "access_token": token,
        "parent_name": parent["name"]
    }


class ForgotPasswordRequest(BaseModel):
    username: str


@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest):
    parent = find_user_by_username(data.username)
    if not parent or "security_question_1" not in parent:
        raise HTTPException(status_code=404, detail="No account found with that username")

    return {
        "status": "success",
        "security_question_1": parent["security_question_1"],
        "security_question_2": parent["security_question_2"]
    }


class ResetPasswordRequest(BaseModel):
    username: str
    security_answer_1: str
    security_answer_2: str
    new_password: str


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest):
    parent = find_user_by_username(data.username)
    if not parent or "security_answer_1" not in parent:
        raise HTTPException(status_code=404, detail="No account found with that username")

    if not pwd_context.verify(data.security_answer_1.strip().lower(), parent["security_answer_1"]):
        raise HTTPException(status_code=401, detail="First security answer is incorrect")

    if not pwd_context.verify(data.security_answer_2.strip().lower(), parent["security_answer_2"]):
        raise HTTPException(status_code=401, detail="Second security answer is incorrect")

    new_hashed = pwd_context.hash(data.new_password)
    parents_collection.update_one(
        {"_id": parent["_id"]},
        {"$set": {"password": new_hashed}}
    )
    return {"status": "success", "message": "Password reset successfully"}


class UpdateProfileRequest(BaseModel):
    name: str


@router.put("/me")
def update_profile(data: UpdateProfileRequest, parent_id: str = Depends(get_current_parent_id)):
    result = parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$set": {"name": data.name}}
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Parent not found")
    return {"status": "success", "message": "Profile updated", "name": data.name}


class UpdateUsernameRequest(BaseModel):
    username: str


@router.put("/me/username")
def update_username(data: UpdateUsernameRequest, parent_id: str = Depends(get_current_parent_id)):
    username = data.username.strip()
    if not username:
        raise HTTPException(status_code=400, detail="Please enter a username")

    existing = find_user_by_username(username)
    if existing and str(existing["_id"]) != parent_id:
        raise HTTPException(status_code=400, detail="This username is already taken")

    try:
        result = parents_collection.update_one(
            {"_id": ObjectId(parent_id)},
            {"$set": {"username": username}}
        )
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="This username is already taken")

    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Parent not found")
    return {"status": "success", "username": username}


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


@router.put("/me/password")
def change_password(data: ChangePasswordRequest, parent_id: str = Depends(get_current_parent_id)):
    parent = parents_collection.find_one({"_id": ObjectId(parent_id)})
    if not parent:
        raise HTTPException(status_code=404, detail="Parent not found")

    if not pwd_context.verify(data.current_password, parent["password"]):
        raise HTTPException(status_code=401, detail="Current password is incorrect")

    new_hashed = pwd_context.hash(data.new_password)
    parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$set": {"password": new_hashed}}
    )
    return {"status": "success", "message": "Password updated"}


class NotificationPrefRequest(BaseModel):
    push_notifications_enabled: bool


@router.put("/me/notifications")
def update_notifications(data: NotificationPrefRequest, parent_id: str = Depends(get_current_parent_id)):
    parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$set": {"push_notifications_enabled": data.push_notifications_enabled}}
    )
    return {"status": "success", "push_notifications_enabled": data.push_notifications_enabled}


class SetPinRequest(BaseModel):
    pin: str


@router.post("/me/set-pin")
def set_pin(data: SetPinRequest, parent_id: str = Depends(get_current_parent_id)):
    if not data.pin.isdigit() or len(data.pin) != 4:
        raise HTTPException(status_code=400, detail="PIN must be exactly 4 digits")

    hashed_pin = pwd_context.hash(data.pin)
    parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$set": {"exit_pin": hashed_pin}}
    )
    return {"status": "success"}


class VerifyPinRequest(BaseModel):
    pin: str


@router.post("/me/verify-pin")
def verify_pin(data: VerifyPinRequest, parent_id: str = Depends(get_current_parent_id)):
    parent = parents_collection.find_one({"_id": ObjectId(parent_id)})
    if not parent or "exit_pin" not in parent:
        raise HTTPException(status_code=404, detail="No PIN set for this account")

    if not pwd_context.verify(data.pin, parent["exit_pin"]):
        raise HTTPException(status_code=401, detail="Incorrect PIN")

    return {"status": "success"}


class CameraConsentRequest(BaseModel):
    granted: bool


@router.put("/me/camera-consent")
def set_camera_consent(data: CameraConsentRequest, parent_id: str = Depends(get_current_parent_id)):
    parents_collection.update_one(
        {"_id": ObjectId(parent_id)},
        {"$set": {"camera_consent_given": data.granted}}
    )
    return {"status": "success"}


@router.delete("/me")
def delete_account(parent_id: str = Depends(get_current_parent_id)):
    result = parents_collection.delete_one({"_id": ObjectId(parent_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Parent not found")
    return {"status": "success", "message": "Account deleted"}


@router.get("/me")
def get_me(parent_id: str = Depends(get_current_parent_id)):
    parent = parents_collection.find_one({"_id": ObjectId(parent_id)})
    if not parent:
        raise HTTPException(status_code=404, detail="Parent not found")
    return {
        "status": "success",
        "name": parent["name"],
        "username": parent.get("username", ""),
        "push_notifications_enabled": parent.get("push_notifications_enabled", True),
        "has_exit_pin": "exit_pin" in parent,
        "camera_consent_given": parent.get("camera_consent_given", False),
    }