import datetime
from enum import Enum


class LogType(Enum):
    USER = 0
    INFO = 1
    DEBUG = 2
    WARNING = 3
    ERROR = 4


class LogManager:
    _instance = None
    _enabled = True

    _level = LogType.INFO
    _always_show_user = True

    @classmethod
    def _initialize(cls):
        if cls._instance is None:
            cls._instance = cls()

    # ==========================
    # 로그 제어
    # ==========================
    @classmethod
    def stop(cls):
        cls._enabled = False
        print("🛑 LogManager stopped")

    @classmethod
    def start(cls):
        cls._enabled = True
        print("▶️ LogManager started")

    @classmethod
    def set_level(cls, level: LogType):
        cls._level = level
        print(f"🔧 Log level set to {level.name}")

    @classmethod
    def get_level(cls):
        return cls._level

    # ==========================
    # 로그 출력
    # ==========================
    @classmethod
    def write(cls, log_type: LogType, classification: str, message: str):
        cls._initialize()

        if not cls._enabled:
            return

        # 레벨 필터
        if log_type == LogType.USER:
            if not cls._always_show_user:
                return
        else:
            if log_type.value < cls._level.value:
                return

        now = datetime.datetime.now()
        log_time = now.strftime("%H:%M:%S")

        type_str = log_type.name
        print(f"{log_time} [{type_str}] [{classification}] >> {message}")
