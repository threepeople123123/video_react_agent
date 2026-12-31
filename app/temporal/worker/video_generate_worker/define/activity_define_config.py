# 视频生成对应执行activity
from pydantic import BaseModel, Field

from app.temporal.worker.las_video_edit_worker.activity.las_video_edit_activity import las_video_edit_activity
from app.temporal.worker.las_video_edit_worker.schema.edit_video_worker_schema import LasVideoEditActivityNameEnum
from app.temporal.worker.video_generate_worker.activity.download_file_and_merge_activity import \
    download_file_and_merge_activity
from app.temporal.worker.video_generate_worker.activity.generate_audio_activity import generate_audio_activity
from app.temporal.worker.video_generate_worker.activity.generate_global_image_activity import \
    generate_global_image_activity
from app.temporal.worker.video_generate_worker.activity.generate_requirement_activity import \
    generate_requirement_activity
from app.temporal.worker.video_generate_worker.activity.generate_video_activity import generate_video_activity
from app.temporal.worker.video_generate_worker.activity.global_material_activity import global_material_activity
from app.temporal.worker.video_generate_worker.activity.script_generate_activity import script_generate_activity
from app.temporal.worker.video_generate_worker.activity.storyboard_generate_activity import storyboard_generate_activity
from app.temporal.worker.video_generate_worker.schema.activity_define_enum_schema import \
    SeedanceGenerateVideoActivityNameEnum

class ActivityDefineConfig(BaseModel):

    # activity 名称
    name:str

    # 最大并发活动数
    max_concurrent_activities:int

    # 执行顺序，相同数字并行，不同数串行，根据数字大小拉决定指定顺序，正拍
    execution_sort :int

    # 启动
    off:bool

    # 每秒任务队列活动数上限
    max_task_queue_activities_per_second:int

    # 从开始到结束的超时时间
    start_to_close_timeout:int = Field(description="",default=3000)

    # 心跳间隔秒数
    heartbeat_seconds:int = Field(description="心跳间隔",default=10)

    # 最大尝试次数
    maximum_attempts:int



VIDEO_GENERATE_ACTIVITIES = {

    ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.GENERATE_REQUIREMENT.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : generate_requirement_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.GLOBAL_MATERIAL.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : global_material_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.GENERATE_SCRIPT.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : script_generate_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.STORYBOARD_GENERATE.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : storyboard_generate_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.IMAGE.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : generate_global_image_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.VIDEO.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : generate_video_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.AUDIO.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : generate_audio_activity

    ,ActivityDefineConfig(
        name=SeedanceGenerateVideoActivityNameEnum.MERGE.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : download_file_and_merge_activity
    ,
}

# 编辑视频对应的activity
EDIT_VIDEO_ACTIVITIES = {

    ActivityDefineConfig(
        name=LasVideoEditActivityNameEnum.LAS_EDIT_VIDEO.value
        ,max_concurrent_activities= 1000
        ,execution_sort=1
        ,max_task_queue_activities_per_second=10
        ,maximum_attempts=2
        ,off=True
    ) : las_video_edit_activity
}