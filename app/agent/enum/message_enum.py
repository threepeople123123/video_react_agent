from enum import Enum


class RoleEnum(str, Enum):
    HUMAN = 'human'
    ASSISTANT = 'assistant'
    SYSTEM = 'system'
    TOOL = 'tool'

class HumanTypeEnum(str,Enum):
    IMAGE = "input_image"
    TEXT = "text"
    FILE = "input_file"
    AUDIO = "input_audio"
    VIDEO = "input_video"