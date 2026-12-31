"""引擎默认参数、帧锁定与页面类型常量。"""

DEFAULT_VOICE = "zh-CN-XiaoxiaoNeural"
DEFAULT_RATE = "+16%"
DEFAULT_FPS = 30
DEFAULT_WIDTH = 1920
DEFAULT_HEIGHT = 1080
DEFAULT_WORKERS = 4
SAMPLE_RATE = 48000
TTS_CONCURRENCY = 6
TTS_TIMEOUT_SEC = 120.0
FFMPEG_TIMEOUT_SEC = 120.0
WORD_BOUNDARY_TICKS = 10_000_000
PCM_SAMPLE_WIDTH_BYTES = 2
PREVIEW_PROGRESS_STEP = 300

PRE_FRAMES_COVER_TOC = 14
PRE_FRAMES_DEFAULT = 9
POST_FRAMES_COVER_OUTRO = 18
POST_FRAMES_TOC_CHAPTER = 14
POST_FRAMES_DEFAULT = 12

SLIDE_TYPES = (
    "cover",
    "toc",
    "chapter",
    "glass_overview",
    "key_numbers",
    "split_image",
    "zoom_focus",
    "outro",
)
IMAGE_SLIDE_TYPES = ("split_image", "zoom_focus")
COVER_TOC_TYPES = ("cover", "toc")
COVER_OUTRO_TYPES = ("cover", "outro")
TOC_CHAPTER_TYPES = ("toc", "chapter")

PREVIEW_RATIO_BY_TYPE = {
    "cover": 0.50,
    "toc": 0.55,
    "chapter": 0.50,
    "glass_overview": 0.72,
    "key_numbers": 0.65,
    "split_image": 0.55,
    "zoom_focus": 0.72,
    "outro": 0.55,
}

ALLOWED_PROJECT_PARENTS = ("examples", "projects")
PROJECT_CONFIG_NAME = "project.json"
SLIDES_NAME = "slides.json"
TIMELINE_NAME = "timeline.json"
MASTER_WAV_NAME = "master_audio.wav"
PRESENTATION_NAME = "presentation.html"
ASSETS_DIR_NAME = "assets"
AUDIO_DIR_NAME = "audio"
PREVIEW_DIR_NAME = "preview"
OUTPUT_DIR_NAME = "output"
