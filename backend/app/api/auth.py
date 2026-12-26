from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, log_audit
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models.organization import Organization
from app.models.user import User
from app.schemas.auth import TokenOut, UserLogin, UserOut, UserRegister

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email is already registered")

    org_id = None
    if payload.organization_name:
        org = db.query(Organization).filter(Organization.name == payload.organization_name.strip()).first()
        if not org:
            org = Organization(name=payload.organization_name.strip())
            db.add(org)
            db.flush()
        org_id = org.id

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        organization_id=org_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    log_audit(db, user.id, "USER_REGISTER", "user", str(user.id), f"Registered as {user.role}")
    token = create_access_token(subject=user.email, role=user.role, org_id=user.organization_id)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is inactive")

    log_audit(db, user.id, "USER_LOGIN", "user", str(user.id), "User logged in")
    token = create_access_token(subject=user.email, role=user.role, org_id=user.organization_id)
    return TokenOut(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user
