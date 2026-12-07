"""
Authentication & Role-Based Access Control (RBAC) API Router.
"""

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from aquaculture.auth.security import (
    VALID_ROLES,
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from aquaculture.database.db import (
    create_pond,
    create_user,
    get_app_settings,
    get_user_by_email,
    get_user_by_id,
    get_user_by_username,
    list_users,
    update_app_settings,
    update_user_role,
    update_user_status,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=40, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: str = Field(..., min_length=5, max_length=120)
    full_name: str = Field(..., min_length=2, max_length=80)
    password: str = Field(..., min_length=6, max_length=128)


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


class RoleUpdateRequest(BaseModel):
    role: str


class StatusUpdateRequest(BaseModel):
    is_active: bool


def _sanitize_user(user: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
        "is_active": bool(user["is_active"]),
        "created_at": user.get("created_at"),
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(payload: RegisterRequest):
    """Registers a new farmer account, creates their starter pond, and returns an access token."""
    if "@" not in payload.email or "." not in payload.email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Please enter a valid email address.")

    if get_user_by_username(payload.username):
        raise HTTPException(status_code=409, detail="Username is already taken.")

    if get_user_by_email(payload.email):
        raise HTTPException(status_code=409, detail="Email is already registered.")

    user = create_user(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role="farmer",
    )
    # Create an isolated starter pond owned by this farmer
    create_pond(
        pond_id=f"pond_{user['id']}_1",
        name="My Primary Pond",
        species="Rohu (Labeo rohita)",
        volume_liters=50000.0,
        location="Main Farm",
        stocking_count=1000,
        initial_mean_weight_kg=0.05,
        owner_user_id=int(user["id"]),
    )
    token = create_access_token({"sub": str(user["id"]), "username": user["username"], "role": user["role"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _sanitize_user(user),
    }


@router.post("/login")
def login_user(payload: LoginRequest):
    """Authenticates a user by username or email and returns a JWT Bearer token."""
    identifier = payload.username.strip()
    user = get_user_by_username(identifier) or get_user_by_email(identifier.lower())

    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username/email or password.",
        )

    if not user.get("is_active"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled. Contact an administrator.",
        )

    token = create_access_token({"sub": str(user["id"]), "username": user["username"], "role": user["role"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": _sanitize_user(user),
    }


@router.get("/me")
def get_me(current_user: Dict[str, Any] = Depends(get_current_user)):
    """Returns the currently authenticated user profile."""
    return {"user": current_user}


@router.get("/users")
def get_all_users(_admin: Dict[str, Any] = Depends(require_roles("admin"))):
    """Admin-only: Lists all registered users."""
    return {"users": list_users()}


@router.patch("/users/{user_id}/role")
def change_user_role(
    user_id: int,
    payload: RoleUpdateRequest,
    admin_user: Dict[str, Any] = Depends(require_roles("admin")),
):
    """Admin-only: Updates a user's RBAC role."""
    if payload.role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role. Allowed: {sorted(VALID_ROLES)}")
    target = get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target["id"] == admin_user["id"] and payload.role != "admin":
        raise HTTPException(status_code=400, detail="Cannot demote your own active admin account.")
    updated = update_user_role(user_id, payload.role)
    return {"user": _sanitize_user(updated)}  # type: ignore[arg-type]


@router.patch("/users/{user_id}/status")
def change_user_status(
    user_id: int,
    payload: StatusUpdateRequest,
    admin_user: Dict[str, Any] = Depends(require_roles("admin")),
):
    """Admin-only: Enables or disables a user account."""
    target = get_user_by_id(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target["id"] == admin_user["id"] and not payload.is_active:
        raise HTTPException(status_code=400, detail="Cannot disable your own active admin account.")
    updated = update_user_status(user_id, payload.is_active)
    return {"user": _sanitize_user(updated)}  # type: ignore[arg-type]


class AppSettingsRequest(BaseModel):
    default_mean_weight_kg: Optional[float] = Field(None, gt=0.01, le=20.0)
    do_safe_min: Optional[float] = Field(None, ge=1.0, le=12.0)
    do_critical_low: Optional[float] = Field(None, ge=0.5, le=8.0)
    ammonia_safe_max: Optional[float] = Field(None, ge=0.01, le=2.0)


@router.get("/settings")
def read_app_settings(_admin: Dict[str, Any] = Depends(require_roles("admin"))):
    """Admin-only: Reads basic application settings."""
    return {"settings": get_app_settings()}


@router.put("/settings")
def write_app_settings(
    payload: AppSettingsRequest,
    _admin: Dict[str, Any] = Depends(require_roles("admin")),
):
    """Admin-only: Updates basic application settings."""
    updated = update_app_settings(payload.model_dump())
    return {"settings": updated}
