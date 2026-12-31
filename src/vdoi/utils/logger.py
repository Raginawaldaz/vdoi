"""统一标准库日志入口。"""

from __future__ import annotations

import logging

LOGGER_FORMAT = "[%(asctime)s] [%(levelname)s] [%(name)s] [%(funcName)s] - %(message)s"


def get_logger(name: str) -> logging.Logger:
    """返回带统一格式的 logger。

    Args:
        name: logger 名称，通常使用模块名。

    Returns:
        已配置控制台输出的 Logger。
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(LOGGER_FORMAT))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    return logger
