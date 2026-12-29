from pathlib import Path
from tempfile import TemporaryDirectory

import httpx


class HttpDownloadTool:
    """下载到独立临时目录；使用 with 时退出自动清理，否则调用 cleanup。"""

    def __init__(self, separator: str,directory:str, timeout: float = 60.0):
        if not separator or any(char in separator for char in '/\\\r\n'):
            raise ValueError('separator 不能为空或包含路径分隔符、换行')
        self.separator = separator
        self.timeout = timeout
        self._temporary = TemporaryDirectory(prefix=directory)
        self._directory = Path(self._temporary.name).resolve()
        self.audio_directory = self._directory / 'audio'
        self.video_directory = self._directory / 'video'
        self.audio_directory.mkdir()
        self.video_directory.mkdir()
        self._closed = False

    def download_file(self, url: str, filename: str) -> Path:
        """文件名格式：audio<分隔符>序号<分隔符>名称，或 video 同格式。"""
        if self._closed:
            raise RuntimeError('临时目录已清理')
        if (not filename or Path(filename).name != filename
                or any(char in filename for char in '/\\:\r\n\x00')):
            raise ValueError('filename 必须是单独的文件名')
        parts = filename.split(self.separator, 2)
        if (len(parts) != 3 or parts[0] not in {'audio', 'video'}
                or not parts[1].isascii() or not parts[1].isdigit() or not parts[2]):
            raise ValueError('文件名必须形如 video#1#xxx.mov 或 audio#1#xxx.wav')
        folder = self._directory / parts[0]
        index = int(parts[1])
        for existing in folder.iterdir():
            fields = existing.name.split(self.separator, 2)
            if len(fields) == 3 and fields[1].isdigit() and int(fields[1]) == index:
                raise ValueError(f'{parts[0]} 序号重复：{index}')
        target = folder / filename
        partial = folder / f'{filename}.part'
        try:
            with httpx.stream('GET', url, follow_redirects=True,
                              timeout=self.timeout) as response:
                response.raise_for_status()
                with partial.open('wb') as file:
                    for chunk in response.iter_bytes(chunk_size=64 * 1024):
                        file.write(chunk)
            partial.replace(target)
        except BaseException:
            partial.unlink(missing_ok=True)
            raise
        return target

    def cleanup(self) -> None:
        self._temporary.cleanup()
        self._closed = True

    def __enter__(self):
        if self._closed:
            raise RuntimeError('临时目录已清理')
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.cleanup()
