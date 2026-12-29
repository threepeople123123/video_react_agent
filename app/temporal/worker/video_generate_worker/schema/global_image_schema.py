from pydantic import BaseModel, Field

from app.agent.schmea.global_material_schame import GlobalPicture


class GlobalImageParam(BaseModel):
    global_picture: GlobalPicture

    trace_id: str
