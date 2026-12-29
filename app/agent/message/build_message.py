from typing import Any

from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, ToolMessage, AIMessage
from langchain_core.prompts import PromptTemplate

from app.agent.enum.message_enum import RoleEnum, HumanTypeEnum
from app.agent.video_generate_work_flow.video_state import ToolResponse, Message


class BuildMessage:
    def __init__(self):
        ...

    def build_base_message(self, system_prompt: str, system_param: dict | None = None
                           , human_prompt: str | None = None
                           ,human_text: dict | None = None
                           , pictures: list[str] | None =None
                           , video: list[str] | None =None
                           , history_message: list[Message] | None = None,
                           tool_message_list: list[ToolResponse] | None = None) -> list[BaseMessage]:

        base_messages: list[BaseMessage] = []

        if system_prompt:
            system_message = self.build_system_message(system_prompt, system_param)
            base_messages.append(system_message)

        history_message_list = _build_history_message(history_message)
        base_messages.extend(history_message_list)

        if tool_message_list:
            base_messages.extend(_build_tool_messages(tool_message_list))

        if human_prompt or pictures or video:
            human_message = self.build_user_message(
                human_prompt or "", human_text, pictures=pictures, video=video
            )
            base_messages.append(human_message)

        return base_messages

    def build_system_message(self,system_prompt:str,system_param:dict[str,Any]|None =None)->SystemMessage:
        system_param = system_param or {}

        prompt_template = PromptTemplate.from_template(system_prompt)

        content = prompt_template.format(**system_param)

        return SystemMessage(content=content)

    def build_user_message(
        self,
        user_prompt: str,
        user_param: dict[str, Any] | None = None,
        pictures: list[str] | None = None,
        video: list[str] | None = None,
    ) -> HumanMessage:
        text = PromptTemplate.from_template(user_prompt).format(**(user_param or {}))
        if not (pictures or video):
            return HumanMessage(content=text)

        content: list[str | dict[str, Any]] = []
        if text:
            content.append({"type": HumanTypeEnum.TEXT.value, "text": text})
        for url in pictures or []:
            url = (url or "").strip()
            if not url:
                continue
            content.append({"type": "image_url", "image_url": {"url": url}})
        for url in video or []:
            url = (url or "").strip()
            if not url:
                continue
            content.append({"type": "video_url", "video_url": {"url": url}})
        return HumanMessage(content=content)

def _build_history_message(history_message:list[Message]|None=None) -> list[BaseMessage]:
    base_messages:list[BaseMessage] = []
    if history_message:
        for message in history_message:
            if message.role == RoleEnum.HUMAN.value:
                # 历史消息只保存用户对话，不保存视频和图片
                text_items = [c for c in message.content if c.type == HumanTypeEnum.TEXT.value]
                if text_items:
                    base_messages.append(HumanMessage(content=[
                        {"type":content.type,"text":text_items[0].content}
                        for content in message.content
                    ]))
            elif message.role == RoleEnum.ASSISTANT.value:
                base_messages.append(AIMessage(content=message.content[0].content))
    return base_messages

def _build_tool_messages(tool_message:list[ToolResponse]|None=None) -> list[BaseMessage]:
    base_messages:list[BaseMessage] = []
    if tool_message:
        for message in tool_message:
            base_messages.append(ToolMessage(content=message.result,tool_call_id =message.id))
    return base_messages
