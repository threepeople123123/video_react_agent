from typing import Literal, Annotated
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import AudioTypeEnum


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


def non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("文本不能全为空白")
    return value


Text = Annotated[str, Field(min_length=1), AfterValidator(non_blank)]
Second = Annotated[float, Field(ge=0, allow_inf_nan=False)]

class Storyboard(StrictModel):
    index: int = Field(ge=1, description="从1连续编号，按成片顺序排列。")

    duration: int = Field(ge=4, le=15, description="完整分镜时长，单位整秒,每段时长控制在4秒到15秒之间。")

    reference_images: list[int] | None = Field(None, description="按重要性列出本镜需要的参考图序号，从1开始，先用户图片后公共素材。空数组表示无需参考图。")

    last_frame: bool = Field(description="是否提取末帧供下一段首帧使用。")

    video_prompt: Text = Field(
        description="""
            ## video_prompt 视频生成提示词编写规范

            video_prompt 是一段完整、独立、可直接用于 AI 视频生成的中文提示词。
            
            使用 Markdown 一级标题划分内容，各部分之间使用换行分隔，所有内容合并在同一个字符串中返回。
            
            严格按照以下结构生成：
            
            # 场景与灯光
            描述时间、地点、空间环境、前中后景关系、关键布景、材质质感、
            光源方向、明暗关系、色温及整体视觉氛围。
            重点描述影响画面呈现和人物行为的环境信息。
            
            # 角色与服装
            描述出镜人物的身份、年龄特征、外貌、发型、服装、配饰、
            画面站位、身体朝向、可见部位、初始姿势及左右手状态。
            保持人物外貌、服装及空间位置与上下文一致。
            
            # 道具与状态
            描述参与剧情的关键道具，包括外观、材质、颜色、大小、
            初始位置、持有者、握持方式及使用前后的状态。
            明确人物与道具之间的空间关系和接触关系。
            无关键道具时填写“无”。
            
            # 动作与表演
            按照从0秒到分镜结束的连续时间轴进行描述。
            将人物动作、表情、视线、情绪、台词和口型自然融合在对应时间段中。
            
            每个时间段应根据实际剧情描述：
            - 动作主体、动作路径、速度、力度、接触过程及动作结果。
            - 视线方向、眉眼变化、嘴角变化、呼吸及身体姿态。
            - 情绪变化及触发原因。
            - 说话人物、台词原文、发音起止时间及对应口型。
            - 动作之间的自然过渡及最终停留状态。
            
            时间段格式：
            [0-2秒] 描述该时间段内发生的动作与表演。
            [2-5秒] 描述该时间段内发生的动作与表演。
            [5-8秒] 描述该时间段内发生的动作与表演。
            
            根据实际分镜时长和剧情节奏灵活划分时间段。
            时间轴必须完整覆盖整个分镜，不得出现时间空缺或超出分镜时长。
            有对白时，将台词原文直接嵌入对应时间段，明确说话人物和口型。
            旁白不驱动任何出镜人物的口型。
            
            # 镜头与构图
            描述景别、机位高度、拍摄角度、主体位置、构图方式、
            镜头运动方向与速度、焦点变化、景深及同框对象。
            存在对白时，明确说话人物嘴部的可见时间。
            镜头运动应与人物动作和情绪节奏相匹配。

            # 声音与字幕
            视频无音轨，所有人物台词仅用于驱动可见口型。
            描述需要显示的字幕、画面文字、逐字文案、出现时间、
            消失时间、显示位置、字体样式及主体避让要求。
            无字幕和画面文字时明确填写“无字幕，无画面文字”。
            
            ## 编写要求
            
            1. 使用具体、自然、可视化的中文描述，确保内容可以直接用于视频生成。
            2. 只描述画面中能够呈现的内容，避免抽象心理描写。
            3. 同一信息只在最相关的区域详细描述，避免跨区域重复。
            4. 静态信息集中描述，动态变化通过时间轴呈现。
            5. 人物动作符合人体运动规律，道具交互符合真实物理关系。
            6. 保持人物身份、服装、道具、空间位置和光照的连续性。
            7. 台词必须保留原文，不得擅自增删或改写。
            8. 台词发音时长必须合理，口型与发音时间同步。
            9. 分镜结束时明确人物姿态、道具状态和画面构图，便于下一分镜衔接。
            10. 不强行补充与剧情无关的环境、动作、表情或道具细节。
            11. 根据画面复杂程度控制描述长度，优先保留影响视频生成的关键信息。
            12. video_prompt 字段仅填写视频生成提示词正文，不添加解释、分析、代码块或额外说明。
        """
    )

# 音频分段
class AudioSegment(StrictModel):

    speaker: str = Field(description="说话角色编号")

    start: float = Field(ge=0, description="镜头内开始时间，秒")

    end: float = Field(gt=0, description="镜头内计划结束时间，秒")

    text: str = Field(description="需要实际朗读的台词")

    voice_prompt: str = Field(description="语气、情绪、语速描述")


class StoryboardAudio(StrictModel):
    index: int = Field(ge=1, description="音频资源编号，从1递增，先配乐，再按分镜列人声和环境声。")
    speakers: list[str] = Field(default_factory=list, max_length=6, description="本镜实际说话的角色编号，按发言顺序去重。")
    audio_type: AudioTypeEnum = Field(description="""
    background_music:背景音乐，
    dialogue：对话声音，
    ambient_sound：环境声音（例如：周围的车声，周围人哈哈哈大笑声音，青蛙呱呱叫等等，不是画面里面直接人物对话的声音，统统都可以称为环境声音）
    """)
    video_index: int = Field(ge=0, description="背景音乐填 0，对话和环境声填唯一关联的分镜编号，每镜每种最多一轨。")
    duration: int = Field(ge=1, le=200, description="配乐填分段秒数，对话和环境声与所属镜头等长，包含留白。")
    text: Text = Field(description=(
        "独立生成说明。开头写总时长，使用音频段内时间。音乐写统一主题、速度、调性、"
        "配器、节奏变化和首尾衔接。人声逐句写起止时间、人物、演绎、原文和所有留白，"
        "不混入其他声音。环境声按镜头内时间写明声源、起止时间、强弱和留白，不含对白与配乐。"))

    @model_validator(mode="before")
    @classmethod
    def normalize_video_index(cls, data):
        # 兼容历史任务中的单镜头列表和跨镜头配乐列表。
        if not isinstance(data, dict):
            return data
        index = data.get("video_index")
        if data.get("audio_type") == AudioTypeEnum.BACKGROUND_MUSIC:
            return {**data, "video_index": 0}
        if isinstance(index, list) and len(index) == 1:
            return {**data, "video_index": index[0]}
        return data


class MasterStoryboard(StrictModel):
    global_common: Text = Field(description="全片共用的画面风格、人物外貌、服装、声音、商品、工具、场景、位置和连续性要求。")
    music_common: Text = Field(description="统一的音乐主题、BPM、拍号、调性、动机、乐器、音色与情绪发展。")
    storyboard: list[Storyboard] = Field(min_length=1, description="从1连续编号的完整分镜列表。")
    audio: list[StoryboardAudio] = Field(min_length=1, description="先列全片或分段音乐，再按分镜顺序列需要的人声轨和环境声轨。")

    @model_validator(mode="after")
    def validate_audio_links(self):
        durations = {shot.index: shot.duration for shot in self.storyboard}
        if len({track.index for track in self.audio}) != len(self.audio):
            raise ValueError("音频资源编号重复")
        linked = set()
        for track in self.audio:
            if track.audio_type == AudioTypeEnum.BACKGROUND_MUSIC:
                continue
            index = track.video_index
            kind = "对话" if track.audio_type == AudioTypeEnum.DIALOGUE else "环境声"
            key = (track.audio_type, index)
            if index not in durations:
                raise ValueError(f"{kind} {track.index} 引用了不存在的分镜 {index}")
            if key in linked:
                raise ValueError(f"分镜 {index} 重复关联{kind}音轨")
            if track.duration != durations[index]:
                raise ValueError(f"分镜 {index} 的{kind}时长必须为 {durations[index]} 秒")
            linked.add(key)
        return self

    def audio_offsets(self) -> dict[int, int]:
        """对话和环境声跟随镜头，配乐按音频编号连续铺设。"""
        shot_offsets = {}
        elapsed = 0
        for shot in self.storyboard:
            shot_offsets[shot.index] = elapsed
            elapsed += shot.duration

        offsets = {}
        music_start = 0
        for track in sorted(self.audio, key=lambda item: item.index):
            if track.audio_type == AudioTypeEnum.BACKGROUND_MUSIC:
                offsets[track.index] = music_start
                music_start += track.duration
            else:
                offsets[track.index] = shot_offsets[track.video_index]
        return offsets
