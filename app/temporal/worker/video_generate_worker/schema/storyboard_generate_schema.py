
from pydantic import BaseModel

from app.agent.schmea.global_material_schame import GlobalMaterial


class StoryboardGenerateParam(BaseModel):
    requirement:str

    script:str

    global_material:GlobalMaterial

    pictures:list[str]

    video:list[str]

    trace_id:str



