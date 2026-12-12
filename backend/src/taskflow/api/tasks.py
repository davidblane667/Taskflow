from fastapi import APIRouter, Query

from taskflow.api.deps import CurrentUserDep, ServiceDep
from taskflow.schemas import TaskIn, TaskOut, TaskPatch

router = APIRouter(prefix="/api")


@router.post("/tasks", status_code=201)
async def create_task(current_user: CurrentUserDep, body: TaskIn, service: ServiceDep) -> TaskOut:
    task = await service.create_task(current_user, body)
    return TaskOut.model_validate(task)


@router.get("/tasks")
async def get_tasks(
    current_user: CurrentUserDep,
    service: ServiceDep,
    min_priority: int = 1,
    limit: int = Query(default=10, ge=1, le=100),
) -> list[TaskOut]:
    tasks = await service.list_tasks(current_user, min_priority, limit)
    return [TaskOut.model_validate(task) for task in tasks]


@router.get("/tasks/{task_id}")
async def read_task(task_id: int, current_user: CurrentUserDep, service: ServiceDep) -> TaskOut:
    task = await service.get_task(task_id, current_user)
    return TaskOut.model_validate(task)


@router.patch("/tasks/{task_id}")
async def update_task(
    task_id: int, current_user: CurrentUserDep, service: ServiceDep, patch: TaskPatch
) -> TaskOut:
    task = await service.update_task(task_id, current_user, patch)
    return TaskOut.model_validate(task)


@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: int, current_user: CurrentUserDep, service: ServiceDep) -> None:
    await service.delete_task(task_id, current_user)
