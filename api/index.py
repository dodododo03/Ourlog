"""Vercel이 실행하는 입구. /api로 시작하는 요청이 모두 여기로 온다."""

from app.main import app

__all__ = ["app"]
