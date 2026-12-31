from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints


class GlobalMaterialParam(BaseModel):
    requirement:str

    pictures:list[str]

    video:list[str]

    trace_id:str
NonEmptyText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1),
]


class GlobalPicture(BaseModel):
    asset_id: NonEmptyText = Field(
        description="本次输出内唯一的素材编号，例如 char_01、scene_01、prop_01。"
    )
    type: Literal["characters", "scenes", "props"] = Field(
        description="公共素材类型。characters 表示人物，scenes 表示场景，props 表示道具。"
    )
    name: NonEmptyText = Field(
        description="素材的中文名称。相同人物或地点存在多个视觉版本时，在名称中标明阶段。"
    )
    appears_in: list[NonEmptyText] = Field(
        min_length=1,
        description=(
            """
            该素材适用的分镜编号、时间范围或剧情阶段，每项写一个。
            优先使用输入中已有的编号或时间。只有故事梗概时填写具体剧情阶段。
            """
        ),
    )
    description: NonEmptyText = Field(
        description=(
            """
            可独立交给图像生成模型的中文参考图提示词。
            人物写清年龄段、面部轮廓、五官、发型、可见体态、服装层次、
            材质、配饰位置及稳定的识别特征；精确身高体重仅在用户提供时使用。
            场景写清地点、年代和时段、观察方向、空间布局、门窗和主要陈设的位置关系、
            材质、光源、色彩及该阶段特有的环境状态。
            道具写清轮廓、相对大小、结构、材质、配色、状态和识别细节。
            只描述本条素材，内容应足以指导生成一张可复用的参考图。
            """
        )
    )


class GlobalMaterialResult(BaseModel):
    assets: list[GlobalPicture] | None = Field(
        description="本次需要生成的全部公共素材。无需生成时显式返回空数组。"
        , default=None
    )

    description: str = Field(
        description="""
                用简洁的中文说明本次公共素材的生成决策，理由必须结合用户需求和实际提供的参考素材。
                当 assets 非空时，说明需要生成哪些人物、场景或道具，以及它们在哪些剧情阶段
                需要保持外观或布局一致。若已有参考只覆盖部分需求，指出还需补齐的具体内容。
                当 assets 为空时，说明全部素材均可省略生成的具体依据，例如已有参考可直接复用，
                或主体只出现一次且分镜描述已足以指导生成。
                当部分素材需要生成、部分可以复用时，分别交代两者的理由。
                未提供图片或视频时，根据文字需求判断，不得声称已有参考可复用。
            """
        , default=""
    )