from httpx import Response

from app.volcengine.schema.volcengine_result_execute_schema import SeedanceAudioResponse

def parse_audio_result(audio_result_json:Response)->SeedanceAudioResponse:
    audio_result_json.raise_for_status()
    return SeedanceAudioResponse.model_validate(audio_result_json.json())
