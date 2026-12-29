import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


class FFmpegTool:
    """按第二字段的整数序号拼接，再合并为 MP4；同类片段参数须一致。"""

    def __init__(self, separator: str, ffmpeg_path: str = 'ffmpeg'):
        if not separator or any(char in separator for char in '/\\\r\n'):
            raise ValueError('separator 不能为空或包含路径分隔符、换行')
        self.separator = separator
        self.ffmpeg_path = ffmpeg_path

    def _sorted_files(self, folder: Path, kind: str) -> list[Path]:
        if not folder.is_dir():
            raise ValueError(f'目录不存在：{folder}')
        indexed = {}
        for path in folder.iterdir():
            if not path.is_file():
                continue
            if path.suffix == '.part':
                raise ValueError(f'存在未完成的下载：{path.name}')
            parts = path.name.split(self.separator, 2)
            if (len(parts) != 3 or parts[0] != kind or not parts[2]
                    or not parts[1].isascii() or not parts[1].isdigit()):
                raise ValueError(f'文件名格式不正确：{path.name}')
            index = int(parts[1])
            if index in indexed:
                raise ValueError(f'{kind} 序号重复：{index}')
            indexed[index] = path.resolve()
        if not indexed:
            raise ValueError(f'{kind} 目录没有文件')
        return [indexed[index] for index in sorted(indexed)]

    def _write_manifest(self, files: list[Path], manifest: Path) -> None:
        lines = ['ffconcat version 1.0']
        for path in files:
            value = path.as_posix()
            if '\n' in value or '\r' in value:
                raise ValueError('文件路径不能包含换行')
            value = value.replace("'", "'\\''")
            lines.append(f"file '{value}'")
        manifest.write_text('\n'.join(lines) + '\n', encoding='utf-8')

    def _run(self, arguments: list[str], *, stopped=None) -> None:
        command = [self.ffmpeg_path, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *arguments]
        with subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as process:
            # communicate 持续排空 stderr，避免错误日志过多导致子进程阻塞。
            while True:
                if stopped is not None and stopped.is_set():
                    process.kill()
                    process.communicate()
                    raise InterruptedError("FFmpeg 已取消")
                try:
                    _, errors = process.communicate(timeout=0.5 if stopped is not None else None)
                    break
                except subprocess.TimeoutExpired:
                    continue
            if process.returncode:
                raise RuntimeError(f"FFmpeg 处理失败：{errors.decode('utf-8', errors='replace')}")

    def merge(self, directory: str | Path, output_path: str | Path) -> Path:
        """directory 下包含 audio/video；成品必须保存在临时目录外。"""
        source = Path(directory).resolve()
        output = Path(output_path).resolve()
        if output.suffix.lower() != '.mp4':
            raise ValueError('输出文件必须使用 .mp4 后缀')
        if output.is_relative_to(source):
            raise ValueError('成品必须保存在下载临时目录之外')
        if output.exists():
            raise FileExistsError(f'输出文件已存在：{output}')
        audio = self._sorted_files(source / 'audio', 'audio')
        video = self._sorted_files(source / 'video', 'video')
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix='media_merge_', dir=output.parent) as temp_dir:
            temp = Path(temp_dir)
            audio_list = temp / 'audio.txt'
            video_list = temp / 'video.txt'
            merged_audio = temp / 'audio.m4a'
            merged_video = temp / 'video.mkv'
            result = temp / 'result.mp4'
            self._write_manifest(audio, audio_list)
            self._write_manifest(video, video_list)
            self._run([
                '-f', 'concat', '-safe', '0', '-i', str(audio_list),
                '-map', '0:a:0', '-vn', '-c:a', 'aac', str(merged_audio),
            ])
            self._run([
                '-f', 'concat', '-safe', '0', '-i', str(video_list),
                '-map', '0:v:0', '-an', '-c:v', 'copy', str(merged_video),
            ])
            self._run([
                '-i', str(merged_video), '-i', str(merged_audio),
                '-map', '0:v:0', '-map', '1:a:0', '-c', 'copy',
                '-movflags', '+faststart', str(result),
            ])
            result.rename(output)
        return output
