
from pydantic import BaseModel

from app.agent.schmea.global_material_schame import GlobalMaterial


class ScriptGenerateParam(BaseModel):
    requirement:str

    global_material:GlobalMaterial

    pictures:list[str]

    video:list[str]

    trace_id:str


