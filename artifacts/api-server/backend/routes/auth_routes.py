from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from datetime import timedelta
from pydantic import BaseModel, EmailStr
from database import get_db
import models
from auth import (
    get_password_hash, verify_password, create_access_token,
    get_current_user, ACCESS_TOKEN_EXPIRE_MINUTES
)

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str = "analyst"


class LoginRequest(BaseModel):
    email: str
    password: str


@router.post("/register", status_code=201)
async def register(body: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    if db.query(models.User).filter(models.User.email == body.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(models.User).filter(models.User.username == body.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")
    if len(body.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    if body.role not in ["admin", "analyst"]:
        raise HTTPException(status_code=400, detail="Invalid role")

    user = models.User(
        username=body.username,
        email=body.email,
        hashed_password=get_password_hash(body.password),
        role=body.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    audit = models.AuditLog(
        action="USER_REGISTERED",
        user_id=user.id,
        details=f"New user registered: {user.username} ({user.role})",
        ip_address=request.client.host if request.client else None,
    )
    db.add(audit)
    db.commit()

    token = create_access_token(
        {"sub": str(user.id)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "createdAt": user.created_at.isoformat(),
        }
    }


@router.post("/login")
async def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == body.email).first()
    if not user or not verify_password(body.password, user.hashed_password):
        audit = models.AuditLog(
            action="LOGIN_FAILED",
            details=f"Failed login attempt for email: {body.email}",
            ip_address=request.client.host if request.client else None,
        )
        db.add(audit)
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    audit = models.AuditLog(
        action="LOGIN_SUCCESS",
        user_id=user.id,
        details=f"User logged in: {user.username}",
        ip_address=request.client.host if request.client else None,
    )
    db.add(audit)
    db.commit()

    token = create_access_token(
        {"sub": str(user.id)},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
            "createdAt": user.created_at.isoformat(),
        }
    }


@router.get("/me")
async def get_me(current_user: models.User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role,
        "createdAt": current_user.created_at.isoformat(),
    }
