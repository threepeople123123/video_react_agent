from typing import TypeVar, Awaitable
import asyncio

T = TypeVar("T")


async def gather_with_limit(
    limit: int,
    *tasks: Awaitable[T]
) -> list[T]:

    semaphore = asyncio.Semaphore(limit)

    async def execute(task: Awaitable[T]) -> T:
        async with semaphore:
            return await task

    return await asyncio.gather(
        *(execute(task) for task in tasks)
    )