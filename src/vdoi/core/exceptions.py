"""业务失败与基础设施失败的统一异常类型。"""


class AppError(Exception):
    """业务可预期失败基类。"""


class ValidationError(AppError):
    """项目配置或幻灯片内容不合法。"""


class PathJailError(AppError):
    """项目路径超出 examples/ 与 projects/ 允许范围。"""


class InfrastructureError(Exception):
    """外部工具、浏览器或网络等基础设施失败。"""


class AudioSynthesisError(InfrastructureError):
    """Edge TTS 配音失败。"""


class MediaDecodeError(InfrastructureError):
    """FFmpeg 解码或封装失败。"""


class BrowserRenderError(InfrastructureError):
    """浏览器启动、截图或逐帧渲染失败。"""
