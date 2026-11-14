from fastapi import Query, APIRouter

from taskflow.api.deps import ServiceDep
from taskflow.schemas import TaskIn, TaskOut, TaskPatch

router = APIRouter()

@router.post("/users/{user_id}/tasks", status_code=201)
async def create_task(user_id: int, body: TaskIn, service: ServiceDep) -> TaskOut:
    task = await service.create_task(user_id, body)
    return TaskOut.model_validate(task)

@router.get("/users/{user_id}/tasks")
async def get_tasks(user_id: int, service: ServiceDep, min_priority: int = 1, limit: int = Query(default=10, ge=1, le=100)) -> list[TaskOut]:
    tasks = await service.list_tasks(user_id, min_priority, limit)
    return [TaskOut.model_validate(task) for task in tasks]

@router.get("/tasks/{task_id}")
async def read_task(task_id: int, service: ServiceDep) -> TaskOut:
    task = await service.get_task(task_id)
    return TaskOut.model_validate(task)

@router.patch("/tasks/{task_id}")
async def update_task(task_id: int, service: ServiceDep, patch: TaskPatch) -> TaskOut:
    task = await service.update_task(task_id, patch)
    return TaskOut.model_validate(task)

@router.delete("/tasks/{task_id}", status_code=204)
async def delete_task(task_id: int, service: ServiceDep) -> None:
    await service.delete_task(task_id)