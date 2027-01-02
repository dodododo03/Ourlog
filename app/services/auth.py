from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import utcnow
from app.errors import AppError
from app.models import PushSubscription, User, UserSession
from app.schemas.auth import LoginRequest, ProfileUpdate, SignupRequest
from app.security import hash_password, hash_token, new_token, verify_password

SESSION_LIFETIME = timedelta(days=30)


def _email_taken() -> AppError:
    return AppError(409, "EMAIL_TAKEN", "이미 가입된 이메일입니다.")


def _add_session(db: Session, user_id: int) -> str:
    """세션을 추가하고 원본 토큰을 돌려준다. DB에는 해시만 남는다."""
    token = new_token()
    db.add(
        UserSession(
            user_id=user_id,
            token_hash=hash_token(token),
            expires_at=utcnow() + SESSION_LIFETIME,
        )
    )
    return token


def signup(db: Session, data: SignupRequest) -> tuple[User, str]:
    if db.scalar(select(User.id).where(User.email == data.email)) is not None:
        raise _email_taken()
    user = User(
        email=data.email, password_hash=hash_password(data.password), nickname=data.nickname
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        # 위의 확인과 INSERT 사이에 같은 이메일이 먼저 가입한 경우
        db.rollback()
        raise _email_taken() from None
    token = _add_session(db, user.id)
    db.commit()
    return user, token


def login(db: Session, data: LoginRequest) -> tuple[User, str]:
    user = db.scalar(select(User).where(User.email == data.email))
    if not verify_password(user.password_hash if user else None, data.password):
        raise AppError(
            401, "INVALID_CREDENTIALS", "이메일 또는 비밀번호가 올바르지 않습니다."
        )
    # 만료된 세션을 치우는 별도 작업 대신 로그인할 때 본인 것만 정리한다.
    db.execute(
        delete(UserSession).where(
            UserSession.user_id == user.id, UserSession.expires_at <= utcnow()
        )
    )
    token = _add_session(db, user.id)
    db.commit()
    return user, token


def logout(db: Session, token: str) -> None:
    db.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
    db.commit()


def find_user_by_token(db: Session, token: str) -> User | None:
    return db.scalar(
        select(User)
        .join(UserSession, UserSession.user_id == User.id)
        .where(UserSession.token_hash == hash_token(token), UserSession.expires_at > utcnow())
    )


def update_profile(db: Session, user: User, data: ProfileUpdate) -> User:
    user.nickname = data.nickname
    db.commit()
    return user


def reset_password(db: Session, email: str, new_password: str) -> bool:
    """비밀번호를 바꾸고 모든 기기에서 로그아웃시킨다. 사용자가 없으면 False."""
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        return False
    user.password_hash = hash_password(new_password)
    db.execute(delete(UserSession).where(UserSession.user_id == user.id))
    db.execute(delete(PushSubscription).where(PushSubscription.user_id == user.id))
    db.commit()
    return True
