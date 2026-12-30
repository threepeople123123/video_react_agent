from enum import StrEnum


class SeedanceGenerateVideoActivityNameEnum(StrEnum):

    GENERATE_REQUIREMENT = "generate_requirement"
    GENERATE_SCRIPT = "generate_script"
    GLOBAL_MATERIAL = "global_material"
    STORYBOARD_GENERATE = "storyboard_generate"
    PLAN= "plan"
    IMAGE= "generate_image"
    VIDEO= "generate_video"
    AUDIO= "generate_audio"
    MERGE= "merge"

class AudioTypeEnum(StrEnum):
    BACKGROUND_MUSIC = "background_music"
    DIALOGUE = "dialogue"
    AMBIENT_SOUND = "ambient_sound"
