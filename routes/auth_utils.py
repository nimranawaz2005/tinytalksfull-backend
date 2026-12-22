from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
import os
from dotenv import load_dotenv

load_dotenv()
JWT_SECRET = os.getenv("JWT_SECRET")

security = HTTPBearer()

def get_current_parent_id(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        parent_id = payload.get("sub")
        if parent_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        return parent_id
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired token")