# 视频生成对应执行activity
from app.temporal.worker.las_video_edit_worker.activity.las_video_edit_activity import las_video_edit_activity
from app.temporal.worker.las_video_edit_worker.schema.edit_video_worker_schema import LasVideoEditActivityNameEnum
from app.temporal.worker.video_generate_worker.activity.download_file_and_merge_activity import \
    download_file_and_merge_activity
from app.temporal.worker.video_generate_worker.activity.generate_audio_activity import generate_audio_activity
from app.temporal.worker.video_generate_worker.activity.generate_global_image_activity import \
    generate_global_image_activity
from app.temporal.worker.video_generate_worker.activity.generate_video_activity import generate_video_activity
from app.temporal.worker.video_generate_worker.activity.plan_activity import plan_video
from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import \
    SeedanceGenerateVideoActivityNameEnum

VIDEO_GENERATE_ACTIVITIES = {
    SeedanceGenerateVideoActivityNameEnum.PLAN.value:  plan_video,
    SeedanceGenerateVideoActivityNameEnum.IMAGE.value: generate_global_image_activity,
    SeedanceGenerateVideoActivityNameEnum.VIDEO.value: generate_video_activity,
    SeedanceGenerateVideoActivityNameEnum.AUDIO.value: generate_audio_activity,
    SeedanceGenerateVideoActivityNameEnum.MERGE.value: download_file_and_merge_activity,
}

# 编辑视频对应的activity
EDIT_VIDEO_ACTIVITIES = {
    LasVideoEditActivityNameEnum.LAS_EDIT_VIDEO.value : las_video_edit_activity
}