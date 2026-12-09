import random
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models import Branch, PasswordResetOtp, User
from app.schemas import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LoginResponse,
    ProfileUpdateRequest,
    ResetPasswordRequest,
    UserOut,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def _to_user_out(db: Session, user: User) -> UserOut:
    branch = db.get(Branch, user.branch_id) if user.branch_id else None
    parent_mgr = db.get(User, user.parent_manager_id) if user.parent_manager_id else None
    return UserOut(
        id=user.id,
        login_id=user.login_id,
        email=user.email,
        phone=user.phone,
        full_name=user.full_name,
        role=user.role,
        status=user.status,
        branch_id=user.branch_id,
        branch_name=branch.name if branch else None,
        branch_code=branch.code if branch else None,
        parent_manager_id=user.parent_manager_id,
        parent_manager_name=parent_mgr.full_name if parent_mgr else None,
        hq_name=user.hq_name,
        last_login_at=user.last_login_at,
    )


@router.post("/login", response_model=LoginResponse, summary="Role-based JWT login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(
            User.role == payload.role,
            or_(
                User.login_id == payload.identifier.strip(),
                User.email == payload.identifier.strip(),
                User.phone == payload.identifier.strip(),
            ),
        )
        .first()
    )
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials or role selected",
        )
    if user.status != "Active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive. Contact Admin.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=_to_user_out(db, user))


@router.post("/forgot-password", response_model=ForgotPasswordResponse, summary="Send 6-digit password reset OTP")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(
            User.role == payload.role,
            or_(
                User.login_id == payload.identifier.strip(),
                User.email == payload.identifier.strip(),
                User.phone == payload.identifier.strip(),
            ),
        )
        .first()
    )
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No matching account found for this role",
        )
    otp = f"{random.randint(100000, 999999)}"
    db.add(
        PasswordResetOtp(
            user_id=user.id,
            otp_code=otp,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
    )
    db.commit()
    return ForgotPasswordResponse(
        message="6-digit verification code sent to registered contact.",
        demo_otp=otp,
    )


@router.post("/reset-password", summary="Verify OTP and set a new password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(
            User.role == payload.role,
            or_(
                User.login_id == payload.identifier.strip(),
                User.email == payload.identifier.strip(),
                User.phone == payload.identifier.strip(),
            ),
        )
        .first()
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Account not found")

    otp_row = (
        db.query(PasswordResetOtp)
        .filter(
            PasswordResetOtp.user_id == user.id,
            PasswordResetOtp.otp_code == payload.otp_code,
            PasswordResetOtp.used.is_(False),
        )
        .order_by(PasswordResetOtp.id.desc())
        .first()
    )
    if otp_row is None:
        raise HTTPException(status_code=400, detail="Invalid verification code")

    exp = otp_row.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=timezone.utc)
    if exp < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Verification code expired")

    otp_row.used = True
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password reset successfully"}


@router.post("/change-password", summary="Change authenticated user's password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully"}


@router.get("/me", response_model=UserOut, summary="Get authenticated user profile")
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _to_user_out(db, current_user)


@router.patch("/me", response_model=UserOut, summary="Update permitted profile fields")
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None and payload.full_name.strip():
        current_user.full_name = payload.full_name.strip()
    if payload.email is not None:
        current_user.email = payload.email.strip() or None
    if payload.phone is not None and payload.phone.strip():
        current_user.phone = payload.phone.strip()
    db.commit()
    db.refresh(current_user)
    return _to_user_out(db, current_user)
