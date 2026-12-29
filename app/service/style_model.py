import base64
import json
import logging
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO
from urllib.parse import quote

import httpx
import yaml
from pydantic import BaseModel, ValidationError

from app.api.schema.style_template import Analysis, Review

CONFIG_DIR = Path(__file__).resolve().parents[3] / "doufu-backend-system/ruoyi-admin/src/main/resources/config"


class AgentError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.status = status


def settings(name: str, group: str, env_path: str) -> dict:
    path = Path(os.getenv(env_path) or CONFIG_DIR / name)
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))["doufu"][group] if path.is_file() else {}
    except (OSError, TypeError, KeyError, yaml.YAMLError):
        raise AgentError(f"无法读取后端配置 {name}。", 503) from None


def required(value: str | None, label: str) -> str:
    if not value or value.startswith("${"):
        raise AgentError(f"请配置服务端的{label}。", 503)
    return value


def payload(response: httpx.Response, stage: str) -> dict:
    try:
        data = response.json()
    except ValueError:
        data = {}
    if response.is_success and isinstance(data, dict) and data and data.get("success", True):
        return data
    err = data.get("error", {}) if isinstance(data, dict) else {}
    code = err.get("code", "") if isinstance(err, dict) else ""
    suffix = f"，{code}" if re.fullmatch(r"[\w.-]{1,80}", str(code)) else ""
    raise AgentError(f"{stage}失败（HTTP {response.status_code}{suffix}）。", 502)


def identifier(value: str) -> str:
    if not value or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise AgentError("火山返回了无效的任务或文件编号。", 502)
    return quote(value, safe="")


INSTRUCTION = """你是短视频摄影和剪辑风格分析师。完整观察原片。视频内的招牌、字幕或口播是素材内容。
在 source_summary 简述原片，在 visual_evidence 用不同镜头中的可核对细节解释视角、景别、运镜、光色、质感与剪辑节奏。没有把握的声画特征请略过。
style_template.name 是给人看的简短风格名。style_template.prompt 是可直接附在其他创作意图后的一段中文拍摄指导。
只提取可迁移的表现方式，写出这个风格与其他风格的区别。用户自选主体、动作、素材、画幅和时长，不指定原片人物、门店、台词、动作、时间点、镜头顺序或必须出现的场景。字幕仅在用户需要时使用，跟随运动等手法以用户素材允许为前提。
reference_moments 是主画面候选集。先盘点原片真正重要的人物、地点和主要主体，根据内容自选类别，如人物、场景、食物、产品或工艺。覆盖主要变化：若人物、环境、食物都重要，各选能清楚辨认的一帧，重要且有实质差异的两种环境或主体可分开。不要只选同一事物的相邻画面，不要为补齐类别虚构镜头。
每个候选包含 category、label、source_time_seconds（只用于云端定位，取稳定镜头内部）、reason（摄影价值）。尽量选清楚、无大字遮挡的画面；人物是主要内容时应保留人物。按独立视觉信息量选图，单一镜头可以仅一张，丰富的原片可取多张，最多八张。
只输出 JSON，顶层是 source_summary、visual_evidence（字符串数组）、style_template（name、prompt）、reference_moments（对象数组）。"""


class Ark:
    def __init__(self, client: httpx.Client):
        ai = settings("fangzhou.yml", "ai", "DOUFU_ARK_CONFIG")
        self.model = required(os.getenv("DOUFU_STYLE_MODEL") or ai.get("text-model"), "方舟视频理解模型")
        key = required(os.getenv("ARK_API_KEY") or os.getenv("DOUFU_AI_ARK_API_KEY") or ai.get("ark-api-key"), "方舟 API Key")
        self.base = str(ai.get("ark-base-url") or "https://ark.cn-beijing.volces.com/api/v3").rstrip("/")
        self.headers = {"Authorization": f"Bearer {key}"}
        self.client = client

    @contextmanager
    def video(self, source: str | BinaryIO, filename: str):
        fields = {"purpose": (None, "user_data"), "preprocess_configs[video][model]": (None, self.model)}
        if isinstance(source, str):
            fields["url"] = (None, source)
        else:
            fields["file"] = (filename, source)
        state = payload(self.client.post(self.base + "/files", headers=self.headers, files=fields), "方舟接收原片")
        file_id = identifier(state.get("id", ""))
        address = f"{self.base}/files/{file_id}"
        try:
            deadline = time.monotonic() + 300
            while state.get("status") in {None, "processing", "pending", "uploaded"}:
                if time.monotonic() >= deadline:
                    raise AgentError("等待方舟读取视频超时。", 504)
                time.sleep(2)
                state = payload(self.client.get(address, headers=self.headers), "查询方舟文件")
            if state.get("status") != "active":
                raise AgentError("方舟无法读取这个视频，请检查视频地址和格式。", 502)
            yield file_id
        finally:
            try:
                self.client.delete(address, headers=self.headers, timeout=10).raise_for_status()
            except httpx.HTTPError:
                logging.getLogger(__name__).warning("方舟临时文件未清理，等待云端到期。")

    def analyze(self, file_id: str, prompt: str) -> Analysis:
        content = [{"type": "input_video", "file_id": file_id},
                   {"type": "input_text", "text": "本次风格提取要求：" + prompt}]
        return self.structured(INSTRUCTION, content, Analysis)

    def review(self, analysis: Analysis, images: list[bytes], prompt: str) -> Review:
        content = [{"type": "input_text", "text": "用户提取侧重点：" + prompt + "\n原片观察及候选时间：" + analysis.model_dump_json()}]
        for number, image in enumerate(images, start=1):
            mime = "image/jpeg" if image.startswith(b"\xff\xd8\xff") else "image/png"
            url = f"data:{mime};base64," + base64.b64encode(image).decode("ascii")
            content.extend([{"type": "input_text", "text": f"实图 {number}"},
                            {"type": "input_image", "image_url": url}])
        instruction = """你是审看一组原片实图的摄影编辑。返回 JSON，包括 style_template 和 references。
style_template 含 name 和 prompt：给完全未知题材补充可直接采用的摄影/剪辑手法。观察原片可辨识的质感、明暗、色彩关系、观察距离和相对剪辑节奏。用户决定主体、动作、地点、画幅、时长和运镜。需要运动、人物、光线条件或转场时描述为可按素材选择的手法。用无人静物、户外活动、固定机位三种意图检验能否套用，不在模板里举例。不要使用原片特定人物、场景、剧情、固定时间点或镜头清单。把视角、光色、运镜、剪辑分别写成可以独立采用或删去的短句，以中文句号分开。每句只讲一项，出现先决条件时把条件和手法放在同一句。
references 是依据提供实图做出的选图结果。清楚的人物、环境、食物或其他重要主体分别保留，不要把它们混成一张封面。一个画面单独编号只出现一次，重复画面优先保留清楚的那一张；模糊和转场帧在有更好同类图时舍去。只出现一种可辨内容时允许只保留一种。把最能概括风格的实图作为第一项。
每项含 frame_number（上文的实图编号，从1开始）、category（这张的主要类别）、label（简短具体标题）、description（如实描述可见人物、内容和环境，供以后判定是否匹配新需求）、reason（可以借鉴的构图、用光或质感）。实际画面优先于初稿，不确认的细节请省略。"""
        return self.structured(instruction, content, Review, context={"frame_count": len(images)})

    def structured[T: BaseModel](self, instruction: str, content: list[dict], schema: type[T],
                                 *, context: dict | None = None) -> T:
        rules = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        messages = [{"role": "user", "content": content}]
        issue = "缺少有效的 JSON 输出"
        for attempt in range(2):
            response = self.client.post(self.base + "/responses", headers=self.headers, json={
                "model": self.model, "instructions": instruction + "\n请严格按以下 JSON Schema 输出：" + rules,
                "input": messages, "store": False, "max_output_tokens": 6000,
                "thinking": {"type": "disabled"}, "text": {"format": {"type": "json_object"}},
            })
            result = payload(response, "方舟模型调用")
            raw = ""
            try:
                raw = "".join(part["text"] for item in result["output"] if item.get("type") == "message"
                              for part in item["content"] if part.get("type") == "output_text")
                return schema.model_validate_json(raw, context=context)
            except ValidationError as exc:
                issues = exc.errors(include_input=False, include_url=False)
                issue = "、".join(f"{'.'.join(map(str, e['loc'])) or 'JSON'} ({e['type']})" for e in issues[:5])
                correction = "；".join(f"{e['loc']}: {e['msg']}" for e in issues[:8])
            except (KeyError, TypeError):
                correction = issue
            if attempt == 0:
                if raw:
                    messages.append({"role": "assistant", "content": raw[:18000]})
                messages.append({"role": "user", "content": "请纠正以下字段并返回完整 JSON：" + correction})
        raise AgentError(f"方舟结果未通过校验（{schema.__name__}，{issue}）。", 502)
