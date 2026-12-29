from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.route.apply_route import route as apply_route
from app.api.route.chat_route import route
from app.api.route.video_generate_route import video_route
from app.log.get_logger import configure_logging
from app.temporal.temporal_init_worker import video_worker_context


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    async with video_worker_context() as client:
        app.state.temporal = client
        yield


def init_app():
    app = FastAPI(title="抖服视频风格 Agent", lifespan=lifespan)
    app.include_router(route)
    app.include_router(apply_route)
    app.include_router(video_route)

    web = Path(__file__).parent / "app" / "web"
    app.mount("/studio", StaticFiles(directory=web / "studio"), name="studio")

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(web / "index.html")

    return app

if __name__ == "__main__":
    uvicorn.run(init_app(), host="0.0.0.0", port=8982)
