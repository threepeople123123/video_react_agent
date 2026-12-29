"""按成片尺寸排版对白字幕，时间单位为毫秒。"""
import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

import httpx
from PIL import ImageFont

logger = logging.getLogger(__name__)


def _video_size(executable, video):
    # 使用合成时的 FFmpeg 读取解码后的尺寸，兼容没有 ffprobe 的环境。
    result = subprocess.run(
        [executable, "-nostdin", "-hide_banner", "-i", str(video),
         "-vf", "showinfo", "-frames:v", "1", "-an", "-f", "null", "-"],
        capture_output=True, check=True, text=True, errors="replace",
    )
    match = re.search(r"Parsed_showinfo.*?\bs:(\d+)x(\d+)", result.stderr)
    if not match:
        raise ValueError("无法读取字幕画布尺寸")
    return tuple(map(int, match.groups()))


def _caption_font(size):
    if shutil.which("fc-match"):
        match = subprocess.run(
            ["fc-match", "-f", "%{file}\n%{index}", ":lang=zh-cn"],
            capture_output=True, text=True,
        ).stdout.splitlines()
        if len(match) == 2:
            return ImageFont.truetype(match[0], size, index=int(match[1]))
    for path in ("/System/Library/Fonts/Hiragino Sans GB.ttc",
                 "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
                 "C:/Windows/Fonts/msyh.ttc"):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    raise ValueError("字幕烧录需要安装中文字体和 fontconfig")


def _lines(text, font, limit):
    """优先标点或词边界，接近行尾再断行，避免短句被过早拆开。"""
    text = " ".join(text.split()).replace("\\", "＼").replace("{", "｛").replace("}", "｝")
    while text:
        end = 0
        preferred = 0
        for i, char in enumerate(text, 1):
            width = font.getlength(text[:i])
            if width > limit:
                break
            end = i
            if width >= limit * 0.6 and char in "，。！？；：、,.!?;: ":
                preferred = i
        if end == len(text):
            yield text
            return
        end = max(1, end)
        # 标点处提前换行时，避免把原本两行能放下的句子挤到下一屏。
        if len(text) <= 3 * end and font.getlength(text[end:]) <= limit:
            candidates = [
                i for i in range(1, end + 1)
                if font.getlength(text[i:].lstrip()) <= limit
            ]
            def break_cost(i):
                punctuation = text[i - 1] in "，。！？；：、,.!?;: "
                leading_mark = text[i] in "，。！？；：、,.!?;:）】”"
                return leading_mark, not punctuation, abs(i * 2 - len(text))
            end = min(candidates, key=break_cost)
        else:
            end = preferred or end
            if end > 1 and text[end] in "，。！？；：、,.!?;:）】”":
                end -= 1
        yield text[:end].strip()
        text = text[end:].lstrip()


def _word_times(path):
    times = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        for word in entry.get("words") or [entry]:
            text = word.get("text") or word.get("word")
            start = word.get("start_time_ms", word.get("start_time", word.get("start")))
            if isinstance(text, str) and isinstance(start, (int, float)) and 0 <= start < 1e9:
                times.append((text, start))
    return times


def _pages(start, end, lines, times):
    pages = ["\\N".join(lines[i:i + 2]) for i in range(0, len(lines), 2)]
    if end - start < 10 * len(pages):
        raise ValueError("字幕时间太短，无法在原时间内显示全部分页")
    if len(pages) == 1:
        yield start, end, pages[0]
        return

    # 仅使用能与本句文字对齐的字级时间，允许标点、空白有差异。
    words = [re.sub(r"\W", "", page.replace("\\N", "")) for page in pages]
    boundaries = {}
    for scale in (1000, 1):
        parts = []
        pos = 0
        for token, stamp in times:
            ms = round(stamp * scale)
            if start <= ms < end:
                part = re.sub(r"\W", "", token)
                if part:
                    boundaries[pos] = ms
                    parts.append(part)
                    pos += len(part)
        if "".join(parts) == "".join(words):
            break
        boundaries.clear()

    cursor = start
    consumed = 0
    total = sum(map(len, words))
    for i, page in enumerate(pages):
        consumed += len(words[i])
        if i == len(pages) - 1:
            stop = end
        else:
            fraction = consumed / total if total else (i + 1) / len(pages)
            stop = boundaries.get(consumed, round(start + fraction * (end - start)))
            stop = max(cursor + 10, min(stop, end - 10 * (len(pages) - i - 1)))
        yield cursor, stop, page
        cursor = stop


def _stamp(ms):
    seconds, cs = divmod(round(ms / 10), 100)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02}:{seconds:02}.{cs:02}"


def write_captions(path, executable, video, tracks, download):
    width, height = _video_size(executable, video)
    size = max(1, round(min(width * 0.058, height * 0.055)))
    font = _caption_font(size)
    margin = round(width * 0.08)
    bottom = round(height * 0.14)
    outline = max(1, round(size * 0.06))
    events = []
    for offset, cues, jsonl in tracks:
        times = None
        for start, end, text in cues:
            lines = list(_lines(text, font, width - 2 * (margin + outline)))
            if len(lines) > 2 and jsonl and times is None:
                try:
                    times = _word_times(download("audio", jsonl, "jsonl"))
                except (httpx.HTTPError, OSError, ValueError, AttributeError, TypeError, RuntimeError):
                    logger.warning("字级字幕不可用，按句内文字长度分配时间")
                    times = []
            for begin, finish, page in _pages(start, end, lines, times or []):
                events.append((offset + begin, offset + finish, page))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font.getname()[0]},{size},&H00FFFFFF,&H00FFFFFF,&H00111111,&H00000000,0,0,0,0,100,100,0,0,1,{outline},0,2,{margin},{margin},{bottom},1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    path.write_text(header + "".join(
        f"Dialogue: 0,{_stamp(start)},{_stamp(end)},Default,,0,0,0,,{page}\n"
        for start, end, page in sorted(events)
    ), encoding="utf-8")
