from typing import Literal

from pydantic import BaseModel, Field, ConfigDict


class ModelOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    temperature: float | None = Field(default=None, ge=0, le=2)  # 采样随机性
    top_p: float | None = Field(default=None, ge=0, le=1)  # 核采样范围
    max_completion_tokens: int | None = Field(default=None, gt=0)  # 输出上限，含推理 token
    reasoning_effort: Literal[
                          "none", "minimal", "low", "medium", "high", "xhigh", "max"
                      ] | None = None  # 推理强度
    frequency_penalty: float | None = Field(default=None, ge=-2, le=2)  # 词频惩罚
    presence_penalty: float | None = Field(default=None, ge=-2, le=2)  # 出现惩罚
    stop: str | list[str] | None = None  # 停止序列
def build_model_options(
        temperature: float | None = None
        ,top_p: float | None = None
        ,max_completion_tokens: int | None = None
        ,reasoning_effort: Literal["none", "minimal", "low", "medium", "high", "xhigh", "max"] | None = None
        ,frequency_penalty: float | None = None
        ,presence_penalty: float | None = None
        ,stop: str | list[str] | None = None
)->ModelOptions:
    return ModelOptions(
        temperature=temperature
        ,top_p=top_p
        ,max_completion_tokens=max_completion_tokens
        ,reasoning_effort=reasoning_effort
        ,frequency_penalty=frequency_penalty
        ,presence_penalty=presence_penalty
        ,stop=stop
    )