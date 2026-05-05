"""Logging utilities for ZeroPy"""

import logging
import sys
from pathlib import Path
from typing import Optional
from rich.logging import RichHandler
from rich.console import Console
from rich.theme import Theme
from rich.text import Text
from rich._log_render import LogRender
from datetime import datetime


# Кастомная тема для логгера с желто-оранжевой палитрой
log_theme = Theme({
    "logging.level.info": "#FFA500",      # Оранжевый для INFO
    "logging.level.warning": "#FFD700",   # Желтый для WARNING
    "logging.level.error": "#FF4500",     # Красно-оранжевый для ERROR
    "logging.level.debug": "#FFB700",     # Светло-оранжевый для DEBUG
})

console = Console(highlight=False, theme=log_theme)


class ZeroPyLogRender(LogRender):
    """Кастомный рендерер логов с желто-оранжевой палитрой"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_time = None

    def __call__(
        self,
        console,
        renderables,
        log_time=None,
        time_format=None,
        level=None,
        path=None,
        line_no=None,
        link_path=None,
    ):
        from rich.table import Table
        from rich.containers import Renderables

        output = Table.grid(padding=(0, 1))
        output.add_column(style="#FFB700", width=None if not self.show_time else len("[05/03/26 10:36:16]"))
        output.add_column(style="log.level", width=self.level_width if hasattr(self, 'level_width') else 8)
        output.add_column(ratio=1, style="log.message", overflow="fold")

        row = []

        if self.show_time:
            log_time_display = log_time or console.get_datetime()
            time_format = time_format or self.time_format
            if callable(time_format):
                log_time_text = time_format(log_time_display)
            else:
                time_str = log_time_display.strftime(time_format)
                # Проверяем, совпадает ли время с предыдущим
                if time_str == self._last_time:
                    log_time_text = Text(" " * len(time_str))  # Пустое место вместо времени
                else:
                    log_time_text = Text(time_str)
                    log_time_text.stylize("#FFB700")
                    self._last_time = time_str
            row.append(log_time_text)

        if self.show_level:
            row.append(level)

        row.append(Renderables(renderables))
        output.add_row(*row)

        return output


class ZeroPyRichHandler(RichHandler):
    """Кастомный RichHandler с желто-оранжевой палитрой"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._log_render = ZeroPyLogRender(
            show_time=self._log_render.show_time,
            show_level=self._log_render.show_level,
            show_path=self._log_render.show_path,
            time_format=self._log_render.time_format,
            level_width=self._log_render.level_width,
        )


def setup_logger(
    name: str = "zeropy",
    level: int = logging.INFO,
    log_file: Optional[Path] = None
) -> logging.Logger:
    """
    Setup logger with rich formatting.

    Args:
        name: Logger name
        level: Logging level
        log_file: Optional file path for logging

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Clear existing handlers
    logger.handlers.clear()

    # Rich console handler с кастомным рендерером
    console_handler = ZeroPyRichHandler(
        console=console,
        show_time=True,
        show_path=False,
        markup=True,
        log_time_format="[%m/%d/%y %H:%M:%S]",
        highlighter=None  # Отключаем подсветку синтаксиса
    )
    console_handler.setLevel(level)

    logger.addHandler(console_handler)

    # File handler if specified
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str = "zeropy") -> logging.Logger:
    """Get existing logger or create new one"""
    return logging.getLogger(name)
