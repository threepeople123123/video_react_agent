"""分镜时间线合成；烧录字幕时 FFmpeg 还需支持 libass/subtitles。"""
import os
import re
import shutil
from pathlib import Path
from uuid import uuid4

from app.ffmpeg.captions import write_captions
from app.ffmpeg.ffmpeg_tool import FFmpegTool
from app.http_client.http_download_tool import HttpDownloadTool
from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import AudioTypeEnum
from app.temporal.worker.video_generate_worker.schema.worker_generate_video_schema import GenerateVideoWorkerParam, GenerateVideoWorkerResult


def _subtitle_cues(path: Path, offset: int, duration: int):
    """SRT 使用音频段内时间；裁掉音频计划范围之外的字幕，再平移到全片。"""
    content = path.read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    stamp = r"(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})"
    for block in re.split(r"\n[ \t]*\n", content.strip()):
        if not block.strip():
            continue
        lines = block.splitlines()
        if lines[0].strip().isdigit():
            lines = lines[1:]
        match = re.fullmatch(rf"\s*{stamp}\s*-->\s*{stamp}(?:[ \t]+.*)?", lines[0]) if lines else None
        if not match or len(lines) < 2:
            raise ValueError(f"字幕 SRT 格式错误：{path.name}")
        numbers = list(map(int, match.groups()))
        def milliseconds(values):
            h, m, s, ms = values
            return ((h * 60 + m) * 60 + s) * 1000 + ms
        start, end = milliseconds(numbers[:4]), milliseconds(numbers[4:])
        if end <= start:
            raise ValueError(f"字幕结束时间不晚于开始时间：{path.name}")
        end = min(end, duration * 1000)
        if start < end:
            yield start + offset * 1000, end + offset * 1000, "\n".join(lines[1:])


def _filter_filename(path: Path) -> str:
    # subprocess 不经过 shell，但仍需依次转义 filter 选项和 filtergraph 两层。
    value = path.resolve().as_posix()
    for char in ("\\", "'", ":"):
        value = value.replace(char, "\\" + char)
    return "".join("\\" + char if char in "\\'[],; " else char for char in value)


def merge_storyboard(param:GenerateVideoWorkerParam, results:list[GenerateVideoWorkerResult], stopped=None) -> Path:
    def check_cancelled():
        if stopped is not None and stopped.is_set():
            raise InterruptedError("合成已取消")

    trace = param.trace_id
    if not trace or trace in (".", "..") or Path(trace).name != trace or ":" in trace:
        raise ValueError("无效的 trace_id")
    executable = shutil.which(os.getenv("FFMPEG_PATH") or "ffmpeg")
    if not executable:
        from imageio_ffmpeg import get_ffmpeg_exe
        executable = get_ffmpeg_exe()
    board = param.master_storyboard
    options = param.options
    fps = options.fps
    audio_plan = [track for track in board.audio if options.enabled(track.audio_type)]
    videos, audio = {}, {}
    for item in results:
        if item.video_exception or item.audio_exception:
            raise ValueError(f"素材生成失败 video={item.video_index}, audio={item.audio_index}")
        if item.video_url:
            if item.video_index in videos:
                raise ValueError(f"视频编号重复 {item.video_index}")
            videos[item.video_index] = item
        if item.audio_urls:
            if item.audio_index in audio:
                raise ValueError(f"音频编号重复 {item.audio_index}")
            audio[item.audio_index] = item
    for kind, actual, plan in (("视频", videos, board.storyboard), ("音频", audio, audio_plan)):
        diff = set(actual) ^ {entry.index for entry in plan}
        if diff:
            raise ValueError(f"{kind}资源与计划不匹配，异常编号 {sorted(diff)}")

    output = Path("doufu_agent", trace, "result.mp4").resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(f"{uuid4().hex}.mp4")
    timeout = param.media.download_timeout if param.media else 60
    with HttpDownloadTool(separator="#", directory="doufu_merge_", timeout=timeout) as client:
        args, graph = [], []
        download_index = 0
        def download(kind, url, suffix):
            nonlocal download_index
            check_cancelled()
            filename = f"{kind}#{download_index}#source.{suffix}"
            download_index += 1
            return client.download_file(url=url, filename=filename)

        def add(kind, url):
            index = len(args) // 2
            path = download(kind, url, "bin")
            args.extend(["-i", str(path)])
            return index

        def concat(labels, target, video=False):
            if not labels:
                raise ValueError(f"缺少 {target} 轨道")
            streams = "".join(f"[{x}]" for x in labels)
            mode = "v=1:a=0" if video else "v=0:a=1"
            graph.append(f"{streams}concat=n={len(labels)}:{mode}[{target}]")

        def shot_audio(tracks, target):
            # 每轨独立补静音，保证缺少某种声音的镜头也占满计划时长。
            labels = []
            for shot in board.storyboard:
                label = tracks.get(shot.index)
                if label is None:
                    label = f"{target}_silent_{shot.index}"
                    graph.append(
                        f"anullsrc=r=48000:cl=stereo,atrim=end_sample={shot.duration * 48000},"
                        f"aformat=sample_fmts=fltp,asetpts=N/SR/TB[{label}]"
                    )
                labels.append(label)
            concat(labels, target)

        music, captions = [], []
        shot_tracks = {AudioTypeEnum.DIALOGUE.value: {}, AudioTypeEnum.AMBIENT_SOUND.value: {}}
        offsets = board.audio_offsets()
        for task in sorted(audio_plan, key=lambda a: a.index):
            asset = audio[task.index]
            if asset.audio_type and asset.audio_type != task.audio_type:
                raise ValueError(f"音频 {task.index} 类型不符")
            if task.audio_type in shot_tracks and asset.video_index != task.video_index:
                raise ValueError(
                    f"{task.audio_type} 音频 {task.index} 计划关联分镜 {task.video_index}，实际关联 {asset.video_index}"
                )
            subtitles = asset.subtitles if options.enable_subtitles and task.audio_type == AudioTypeEnum.DIALOGUE.value else None
            if subtitles:
                subtitle = next((s for s in subtitles if s.format == "srt" and s.url), None)
                if subtitle is None:
                    raise ValueError(f"音频 {task.index} 烧录需要 SRT 字幕，请请求 subtitles.srt")
                path = download("audio", subtitle.url, "srt")
                jsonl = next((s.url for s in subtitles if s.format == "jsonl" and s.url), None)
                cues = list(_subtitle_cues(path, 0, task.duration))
                if cues:
                    captions.append((offsets[task.index] * 1000, cues, jsonl))
            parts = []
            for url in asset.audio_urls:
                n = add("audio", url)
                graph.append(f"[{n}:a:0]aresample=48000,aformat=sample_fmts=fltp:"
                             f"channel_layouts=stereo,asetpts=N/SR/TB[p{n}]")
                parts.append(f"p{n}")
            raw, track = f"raw{task.index}", f"a{task.index}"
            concat(parts, raw)
            # 文件已包含段内留白。只补齐末端或去除计划范围之外的尾部。
            graph.append(f"[{raw}]apad,atrim=end_sample={task.duration * 48000},"
                         f"asetpts=N/SR/TB[{track}]")
            if task.audio_type == AudioTypeEnum.BACKGROUND_MUSIC:
                music.append(track)
            else:
                shot_tracks[task.audio_type][asset.video_index] = track
        if music:
            concat(music, "bgm")
        shot_audio(shot_tracks[AudioTypeEnum.DIALOGUE.value], "speech")
        if shot_tracks[AudioTypeEnum.AMBIENT_SOUND.value]:
            shot_audio(shot_tracks["ambient_sound"], "ambient")

        video_start = len(args)
        clips = []
        for shot in board.storyboard:
            i, d = shot.index, shot.duration
            n = add("video", videos[i].video_url)
            # 保留播放速度，短片补末帧。所有镜头须使用相同画幅和分辨率。
            graph.append(f"[{n}:v:0]setpts=PTS-STARTPTS,fps={fps},setsar=1,format=yuv420p,"
                         f"tpad=stop_mode=clone:stop_duration={d},trim=end_frame={fps*d},"
                         f"setpts=N/({fps}*TB)[v{i}]")
            clips.append(f"v{i}")
        concat(clips, "picture", video=True)
        picture = "picture"
        if captions:
            subtitles_path = client.video_directory.parent / "subtitles.ass"
            first_video = Path(args[video_start + 1])
            write_captions(subtitles_path, executable, first_video, captions, download)
            graph.append(f"[picture]subtitles=filename={_filter_filename(subtitles_path)}[captioned]")
            picture = "captioned"
        # 只有对白触发配乐避让。环境声单独调节音量，避免环境音效压低配乐。
        graph.append(f"[speech]volume={options.dialogue_volume}[dialogue]")
        mix_inputs = ["dialogue"]
        if music:
            graph.extend([
                "[dialogue]asplit=2[control][voice]",
                f"[bgm]volume={options.background_music_volume}[bed]",
                "[bed][control]sidechaincompress=threshold=0.025:ratio=6:attack=15:release=350[ducked]",
            ])
            mix_inputs = ["voice", "ducked"]
        if shot_tracks["ambient_sound"]:
            graph.append(f"[ambient]volume={options.ambient_sound_volume}[ambience]")
            mix_inputs.append("ambience")
        streams = "".join(f"[{label}]" for label in mix_inputs)
        graph.append(
            f"{streams}amix=inputs={len(mix_inputs)}:duration=first:normalize=0,"
            "alimiter=limit=0.97:level=false:latency=true[mix]"
        )
        script = client.video_directory.parent / "timeline.txt"
        script.write_text(";\n".join(graph), encoding="utf-8")
        filter_args = ["-filter_complex", ";".join(graph)]
        if sum(map(len, args + filter_args)) > 26000:
            filter_args = ["-/filter_complex", str(script)]
        try:
            FFmpegTool("#", ffmpeg_path=executable)._run([
                *args, *filter_args,
                "-map", f"[{picture}]", "-map", "[mix]", "-c:v", "libx264",
                "-preset", "veryfast", "-crf", "18", "-c:a", "aac",
                "-b:a", "192k", "-movflags", "+faststart", str(partial)], stopped=stopped)
            check_cancelled()
            partial.replace(output)
        finally:
            partial.unlink(missing_ok=True)
    return output
