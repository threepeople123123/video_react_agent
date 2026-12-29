from pydantic import BaseModel


class GlobalMaterialParam(BaseModel):
    requirement:str

    pictures:list[str]

    video:list[str]

    trace_id:str


