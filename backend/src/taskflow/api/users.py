from fastapi import APIRouter

from taskflow.api.deps import ServiceDep
from taskflow.schemas import UserIn, UserOut, UserStats

router = APIRouter()

@router.post("/users", status_code=201)
async def create_user(body: UserIn, service: ServiceDep) -> UserOut:
    user = await service.create_user(body)
    return UserOut.model_validate(user)

@router.get("/users/stats")
async def get_users_stats(service: ServiceDep) -> list[UserStats]:
    return await service.user_stats()