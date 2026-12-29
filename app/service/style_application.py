import json
import re

import httpx
from pydantic import BaseModel, Field

from app.api.schema.style_template import Style, StyleResult
from app.service.style_model import AgentError, Ark


class ApplyRequest(BaseModel):
    template: StyleResult
    user_prompt: str = Field(default="", max_length=4000)
    has_user_images: bool = False
    has_user_videos: bool = False


class AppliedTemplate(BaseModel):
    user_prompt: str = Field(description="用户原始创作要求，优先于风格建议")
    style_guidance: str = Field(description="可附加到创作要求的低优先级风格指导")
    selected_reference_ids: list[str] = Field(description="从模板图库中选用的参考图 ID")


class Selection(BaseModel):
    style_indices: list[int] = Field(max_length=128)
    reference_ids: list[str] = Field(max_length=3)


MATCH = """你是创作模板的适配编辑。用户原文决定作品的题材、主体、身份、数量、动作、环境、镜头限制、节奏、时长、画幅和文字要求。
style_options 的每个编号是一句可独立取舍的摄影或剪辑手法。仅选择适合本次要求的编号。对固定机位、禁止快切、禁止字幕等要求逐条检查；一句中任意部分冲突就整句跳过。使用素材并不代表已知其内容，不要假定素材中有人物、运动或特定光线。全部冲突时 style_indices 为空；用户明确拒绝模板时两个数组都为空。
reference_options 是原片中可备选的真实画面，根据实际画面描述逐张核对。只有图中的具体主体、环境或内容与用户创作要求有明确关联，且没有可能带入额外人物、商品、动作、字幕或违背明示限制时才可选。相同的光色、景别、粗略类别（例如‘都是食物’）不足以匹配。
举例：拍无人咖啡豆静物，原片有餐厅人物和火锅，即使同属餐饮也不选；只说低饱和或说‘像这种感觉’时也不选。明确要求火锅食材细节时可选对应的火锅食材图。
用户已有素材时 reference_options 为空。最多选择三张，置信不足时选空。不要改写指令或添加新动作。按 JSON 格式返回 {"style_indices":[整数编号],"reference_ids":["已有的参考图 ID"]}。"""


def style_options(style: Style) -> list[str]:
    # 保留每句话原有的适用条件；替换题材时仅取舍完整拍摄指导。
    return [part.strip() for part in re.findall(r"[^。；;！？!?\n]+[。；;！？!?]*", style.prompt) if part.strip()]


def apply_template(request: ApplyRequest) -> AppliedTemplate:
    template = request.template
    if not request.user_prompt.strip():
        return AppliedTemplate(user_prompt=request.user_prompt, style_guidance=template.style_template.prompt,
                               selected_reference_ids=[])

    options = style_options(template.style_template)
    references = [] if request.has_user_images or request.has_user_videos else template.reference_images
    option_ids = {ref.id for ref in references}
    context = {
        "user_prompt": request.user_prompt,
        "has_user_images": request.has_user_images,
        "has_user_videos": request.has_user_videos,
        "style_options": [{"index": i, "text": text} for i, text in enumerate(options, start=1)],
        "reference_options": [ref.model_dump(include={"id", "category", "label", "description", "reason"})
                              for ref in references],
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(90, connect=10)) as client:
            match = Ark(client).structured(MATCH, [{"type": "input_text", "text": json.dumps(context, ensure_ascii=False)}],
                                           Selection)
    except httpx.TimeoutException:
        raise AgentError("等待火山适配风格超时。", 504) from None
    except httpx.HTTPError:
        raise AgentError("无法连接火山服务完成风格适配。", 502) from None

    # 仅从本地已有模板中选取可用项，避免模型输出的额外动作、外链或无效 ID 进入生成参数。
    selected = set(match.style_indices)
    guidance = "\n".join(text for i, text in enumerate(options, start=1) if i in selected)
    chosen_ids = list(dict.fromkeys(item for item in match.reference_ids if item in option_ids))
    return AppliedTemplate(user_prompt=request.user_prompt, style_guidance=guidance, selected_reference_ids=chosen_ids)
