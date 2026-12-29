from abc import abstractmethod, ABC
from dataclasses import dataclass
from typing import Any, Literal
from pydantic import BaseModel, Field

# 工具的定义
@dataclass(frozen=True)
class DouFuBaseToolDefinition:
    # 工具名称
    name:str

    # 工具描述
    description:str

    # 工具入参
    input_schema: type[BaseModel] | str | None

    # 工具出参
    output_schema: type[BaseModel] | str | None

    # 单次调用超时
    timeout_seconds:float

    # 是否需要打断
    is_interrupt:bool

    # 打断时候返回数据
    interrupt_message: Any | dict | str

    # 是否只读
    read_only:bool


class DouFuToolError(BaseModel):
    code: str
    message: str
    retryable: bool = False

class DouFuToolResult(BaseModel):
    status: Literal[
        "succeeded", "failed", "cancelled", "pending"
    ]

    data: type[BaseModel] | str | None

    message: str | None = None

    metadata: dict[str, Any] = Field(default_factory=dict)

    error: DouFuToolError | None = None

    # 暂未确定产物结构时，可以先保留灵活类型
    artifacts: list[Any] = Field(default_factory=list)

    result_token: int | None = None


# 抖服工具父类
class DouFuToolBase(ABC):

    # 工具定义
    tool_definition:DouFuBaseToolDefinition


    # 真正的执行方法
    @abstractmethod
    async def execute(self,arguments: BaseModel)->DouFuToolResult:
        ...

    # 代理方法
    async def invoke(self, arguments: dict) -> DouFuToolResult:
        """统一入口：参数校验、执行、结果校验。"""
        import asyncio

        parsed = self.tool_definition.input_schema.model_validate(arguments)

        result = await asyncio.wait_for(
            self.execute(parsed),
            timeout=self.tool_definition.timeout_seconds,
        )

        if result.status == "succeeded" and self.tool_definition.output_schema:
            validated = self.tool_definition.output_schema.model_validate(result.data)
            result = result.model_copy(
                update={"data": validated.model_dump(mode="json")}
            )

        return result


