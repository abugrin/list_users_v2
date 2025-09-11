"""
Модуль логирования для приложения экспорта пользователей Яндекс 360.
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional

# Глобальный файл логов для всего приложения
_GLOBAL_LOG_FILE = None
_GLOBAL_HANDLER = None


def initialize_logging() -> Path:
    """
    Инициализирует глобальную систему логирования.
    Создает единый лог-файл для всего приложения.
    
    Returns:
        Путь к созданному лог-файлу
    """
    global _GLOBAL_LOG_FILE, _GLOBAL_HANDLER
    
    # Создаем папку для логов если её нет
    log_dir = Path('logs')
    log_dir.mkdir(exist_ok=True)
    
    # Создаем имя файла с текущей датой и временем запуска
    timestamp = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')
    _GLOBAL_LOG_FILE = log_dir / f'yandex360_exporter_{timestamp}.log'
    
    # Создаем глобальный обработчик для всех логгеров
    _GLOBAL_HANDLER = logging.FileHandler(_GLOBAL_LOG_FILE, encoding='utf-8')
    _GLOBAL_HANDLER.setLevel(logging.INFO)
    
    # Создаем форматтер
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    _GLOBAL_HANDLER.setFormatter(formatter)
    
    return _GLOBAL_LOG_FILE


def setup_logger(name: str = 'yandex360_exporter', log_level: str = 'INFO') -> logging.Logger:
    """
    Настраивает логгер для записи в единый файл без вывода в консоль.
    
    Args:
        name: Имя логгера
        log_level: Уровень логирования (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Настроенный логгер
    """
    global _GLOBAL_HANDLER
    
    # Если глобальная система не инициализирована, инициализируем её
    if _GLOBAL_HANDLER is None:
        initialize_logging()
    
    # Создаем логгер
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper()))
    
    # Удаляем существующие обработчики, чтобы избежать дублирования
    logger.handlers.clear()
    
    # Добавляем глобальный обработчик
    logger.addHandler(_GLOBAL_HANDLER)
    
    # Отключаем распространение на родительские логгеры чтобы избежать вывода в консоль
    logger.propagate = False
    
    return logger


class LoggerMixin:
    """Миксин для добавления логирования в классы."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._logger: Optional[logging.Logger] = None
    
    @property
    def logger(self) -> logging.Logger:
        """Получает или создает логгер для класса."""
        if self._logger is None:
            class_name = self.__class__.__name__
            self._logger = setup_logger(f'yandex360_exporter.{class_name}')
        return self._logger
    
    def log_info(self, message: str):
        """Записывает информационное сообщение в лог."""
        self.logger.info(message)
    
    def log_warning(self, message: str):
        """Записывает предупреждение в лог."""
        self.logger.warning(message)
    
    def log_error(self, message: str, exc_info: bool = False):
        """Записывает ошибку в лог."""
        self.logger.error(message, exc_info=exc_info)
    
    def log_debug(self, message: str):
        """Записывает отладочную информацию в лог."""
        self.logger.debug(message)


def get_app_logger() -> logging.Logger:
    """Получает основной логгер приложения."""
    return setup_logger('yandex360_exporter', 'INFO')


def get_log_file_path() -> Optional[Path]:
    """Возвращает путь к текущему лог-файлу."""
    return _GLOBAL_LOG_FILE


def setup_third_party_logging():
    """Настраивает логирование для сторонних библиотек."""
    global _GLOBAL_HANDLER
    
    # Если глобальная система не инициализирована, инициализируем её
    if _GLOBAL_HANDLER is None:
        initialize_logging()
    
    # Настраиваем логирование для httpx
    httpx_logger = logging.getLogger('httpx')
    httpx_logger.setLevel(logging.WARNING)
    httpx_logger.handlers.clear()
    httpx_logger.addHandler(_GLOBAL_HANDLER)
    httpx_logger.propagate = False
    
    # Настраиваем логирование для других библиотек при необходимости
    # asyncio_throttle_logger = logging.getLogger('asyncio_throttle')
    # asyncio_throttle_logger.setLevel(logging.WARNING)
    # asyncio_throttle_logger.handlers.clear()
    # asyncio_throttle_logger.addHandler(_GLOBAL_HANDLER)
    # asyncio_throttle_logger.propagate = False
