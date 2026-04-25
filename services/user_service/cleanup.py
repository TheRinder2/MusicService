from sqlalchemy import delete
from sqlalchemy.orm import Session

from models import AuthSession, PasswordResetToken
from security import now_utc


# Expired auth artifacts are cleaned up out-of-band so request handlers stay focused on user flows.
def cleanup_expired_auth_artifacts(db: Session) -> dict[str, int]:
    current_time = now_utc()
    deleted_sessions = db.execute(
        delete(AuthSession).where(
            (AuthSession.expires_at <= current_time) | (AuthSession.revoked_at.is_not(None)),
        )
    ).rowcount or 0
    deleted_reset_tokens = db.execute(
        delete(PasswordResetToken).where(
            (PasswordResetToken.expires_at <= current_time) | (PasswordResetToken.used_at.is_not(None)),
        )
    ).rowcount or 0
    db.commit()
    return {
        "deletedAuthSessions": deleted_sessions,
        "deletedPasswordResetTokens": deleted_reset_tokens,
    }


def main() -> None:
    from database import SessionLocal

    db = SessionLocal()
    try:
        result = cleanup_expired_auth_artifacts(db)
    finally:
        db.close()
    print(result)


if __name__ == "__main__":
    main()
