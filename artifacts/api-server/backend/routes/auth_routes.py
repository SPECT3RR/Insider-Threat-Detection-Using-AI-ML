from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from datetime import timedelta
from pydantic import BaseModel
from database import get_db
import models
from auth import (
    get_password_hash, verify_password, create_access_token,
    get_current_user, ACCESS_TOKEN_EXPIRE_MINUTES
)
from services.time_utils import utc_isoformat

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    role: str = "analyst"


class LoginRequest(BaseModel):
    email: str
    password: str


class ChangePasswordRequest(BaseModel):
    currentPassword: str
    newPassword: str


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

    db.add(models.AuditLog(
        action="USER_REGISTERED",
        user_id=user.id,
        details=f"New user registered: {user.username} ({user.role})",
        ip_address=request.client.host if request.client else None,
    ))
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
            "createdAt": utc_isoformat(user.created_at),
        }
    }


@router.post("/login")
async def login(body: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == body.email).first()
    if not user or not verify_password(body.password, user.hashed_password):
        db.add(models.AuditLog(
            action="LOGIN_FAILED",
            details=f"Failed login attempt for email: {body.email}",
            ip_address=request.client.host if request.client else None,
        ))
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    db.add(models.AuditLog(
        action="LOGIN_SUCCESS",
        user_id=user.id,
        details=f"User logged in: {user.username}",
        ip_address=request.client.host if request.client else None,
    ))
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
            "createdAt": utc_isoformat(user.created_at),
        }
    }


@router.get("/me")
async def get_me(current_user: models.User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role,
        "createdAt": utc_isoformat(current_user.created_at),
    }


@router.post("/change-password")
async def change_password(
    body: ChangePasswordRequest,
    request: Request,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(body.currentPassword, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if len(body.newPassword) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters")
    if body.currentPassword == body.newPassword:
        raise HTTPException(status_code=400, detail="New password must differ from current password")

    current_user.hashed_password = get_password_hash(body.newPassword)
    db.commit()

    db.add(models.AuditLog(
        action="PASSWORD_CHANGED",
        user_id=current_user.id,
        details=f"Password changed for user: {current_user.username}",
        ip_address=request.client.host if request.client else None,
    ))
    db.commit()

    return {"message": "Password updated successfully"}
