from enum import StrEnum


class SeedanceGenerateVideoActivityNameEnum(StrEnum):

    PLAN= "plan"
    IMAGE= "generate_image"
    VIDEO= "generate_video"
    AUDIO= "generate_audio"
    MERGE= "merge"

class AudioTypeEnum(StrEnum):
    BACKGROUND_MUSIC = "background_music"
    DIALOGUE = "dialogue"
    AMBIENT_SOUND = "ambient_sound"
