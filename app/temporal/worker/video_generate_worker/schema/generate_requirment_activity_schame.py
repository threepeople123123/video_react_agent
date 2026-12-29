from pydantic import BaseModel


class GenerateRequirementActivityParam(BaseModel):
    human:str

    pictures:list[str]

    video:list[str]

    trace_id:str


