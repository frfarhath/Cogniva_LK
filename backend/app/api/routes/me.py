# backend/app/api/routes/me.py
"""Current-user endpoint: the simplest protected route, used to verify authentication."""

from fastapi import APIRouter

from app.api.dependencies import CurrentUser
from app.schemas.me import MeResponse

router = APIRouter(tags=["account"])


@router.get(
    "/me",
    response_model=MeResponse,
    summary="Return the authenticated user",
    responses={401: {"description": "Missing, invalid or expired token"}},
)
def read_me(user: CurrentUser) -> MeResponse:
    return MeResponse.model_validate(user)