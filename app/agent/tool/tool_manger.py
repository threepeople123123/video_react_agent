from app.agent.tool.base_tool import DouFuToolBase, DouFuToolResult, DouFuToolError


class ToolManger:

    load_tool:list[DouFuToolBase]

    def __init__(self):
        ...

    async def load_tool_list(self):
        subclass = DouFuToolBase.__subclasses__()
        self.load_tool = subclass

    async def get_tool_list(self):
        if self.load_tool:
            return self.load_tool
        # 执行加载逻辑
        await self.load_tool_list()
        # 返回工具列表
        return self.load_tool

    async def invoke(self,tool_name:str,tool_call_id:str)->DouFuToolResult:
        tool_list = await self.get_tool_list()
        tool = next(
            (item for item in tool_list if item.tool_definition.name == tool_name),
            None,
        )
        if tool:
            # await tool.execute()
            ...


        else:
            error = DouFuToolError(code=500,message="工具不存在，检查名称是否正确",retryable=1)
            return DouFuToolResult(error=error,message="工具不存在，检查名称是否正确",status="failed")


