from typing import Any, Literal

from pydantic import BaseModel, Field

from app.agent.tool.base_tool import DouFuToolBase, DouFuToolResult, DouFuBaseToolDefinition, DouFuToolError


# 文件读取input schema
class FileReadInputSchema(BaseModel):
    url: str = Field(description="文件的下载url",default="")


# 文件读取output schema
class FileReadOutputSchema(BaseModel):
    file_name: str = Field(description="文件名称")

    file_content: str = Field(description="文件内容")

    file_type: str = Field(description="文件类型")


class FileToolDefinition(DouFuBaseToolDefinition):
    # 工具名称
    name = "file_read_tool"

    # 工具描述
    description = "读取文件内容工具"

    # 工具入参
    input_schema = FileReadInputSchema

    # 工具出参
    output_schema = FileReadOutputSchema

    # 单次调用超时
    timeout_seconds = 60

    # 是否需要打断
    is_interrupt = False

    # 打断时候返回数据
    interrupt_message = ""

    # 是否只读
    read_only = True


class FileReadTool(DouFuToolBase):

    # 工具定义
    tool_definition:FileToolDefinition

    # 读取文件内容
    async def execute(self,arguments: FileReadInputSchema) ->DouFuToolResult:
        url  = arguments.url


        data = FileReadOutputSchema(file_name="111.pdf",file_content="你想看什么，这里什么都没有，只有一堆乱码",file_type="pdf")
        return DouFuToolResult(data=data,message="查询成功",status="succeeded")



