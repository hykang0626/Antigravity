import threading
import time
import signal
import sys
from enum import IntEnum
from enum import Enum
import math
from typing import Callable, Optional, Any

import jikko.SerialM as SerialM
from jikko.support_log import LogManager, LogType
from jikko.table import ProtocolUART

# ======= 외부에서 사용 가능하도록 하는 상수
A0 = 14
A1 = 15
A2 = 16
A3 = 17
A4 = 18
A5 = 19
A6 = 20

# 네오픽셀 지정 컬러 처리 클래스


class NeoColor(Enum):
    """
        9가지 네오픽셀 색상을 사용할 수 있는 클래스입니다.
    """
    RED = (255, 0, 0)
    ORANGE = (255, 140, 0)
    YELLOW = (255, 255, 0)
    GREEN = (0, 255, 0)
    BLUE = (0, 0, 255)
    INDIGO = (75, 0, 130)
    PURPLE = (128, 0, 128)
    WHITE = (255, 255, 255)
    BLACK = (0, 0, 0)

    def rgb(self):
        return [self.value[0], self.value[1], self.value[2]]

# 도트매트릭스 지정 모양 처리 클래스


class Dotmatrix_IMG():
    """
        12가지 도트매트릭스 이미지을 사용할 수 있는 클래스입니다.
    """

    Smile = "smile"
    Angry = "angry"
    Sad = "sad"
    Happy = "happy"
    Right = "right"
    Left = "left"
    Down = "down"
    Up = "up"
    X_Shape = "x"
    Circle = "circle"
    Empty_Heart = "empty_heart"
    Heart = "heart"


class Pyjikko(threading.Thread):
    def __init__(self, _log=False, port: str | None = None):
        super().__init__(daemon=False)  # ✅ daemon=False: 안전종료 핵심
        self._stop_event = threading.Event()

        # 로그 레벨 (원하는 대로)
        LogManager.set_level(LogType.USER)

        self.serial = SerialM.SerialManager(
            on_receive_protocol=self.__on_rx,
            show_fps=True,
            device_name="JIKKO",
            tx_interval=0.033
        )
        # ======== 변수 저장공간
        self.cmd_sleep = 0.033
        self.motor1_pin = []  # dir1, dir2, speed
        self.motor2_pin = []  # dir1, dir2, speed

        # ✅ Ctrl+C 안전 종료 핸들러 등록 (메인 스레드에서 호출되어야 함)
        try:
            signal.signal(signal.SIGINT, self._on_sigint)
        except Exception:
            # 일부 환경(쓰레드/임베디드)에서는 signal 등록이 실패할 수 있음
            pass

        # 옵션: 생성 시 바로 연결
        if port:
            self.serial_connect(port)

        self.start()  # 백그라운드 관리 루프 시작

        self.rx_enable = False
        self.rx_protocol = ProtocolUART(
            0,
            0,
            []
        )

        self.tx_protocol = ProtocolUART(
            0,
            0,
            []
        )

    # -------------------------
    # 메인 루프 (종료 관리용)
    # -------------------------

    def run(self):
        while not self._stop_event.is_set():
            time.sleep(0.05)

    # -------------------------
    # Ctrl+C 핸들러
    # -------------------------
    def _on_sigint(self, sig, frame):
        self.exit_safe("프로그램을 종료합니다. 잠시만 기다려주세요")

    # -------------------------
    # 연결
    # -------------------------
    def serial_connect(self, port: str) -> bool:
        rt = self.serial.connect(port)
        if not rt:
            print("Serial Connect Failed")
            return False

        # ✅ 괄호/들여쓰기 오류 수정
        self.serial.send_protocol(ProtocolUART(
            instruction=0x00,
            parm_len=1,
            parm=[10]
        ))

        time.sleep(2)
        return True

    # -------------------------
    # RX 콜백
    # -------------------------

    # -------------------------
    # 안전 종료 (중요)
    # -------------------------
    def exit_safe(self, msg: str | None = None, code: int = 1):
        # 여러번 호출 방지
        if self._stop_event.is_set():
            return

        self._stop_event.set()

        if msg:
            print(f"\033[31m{msg}\033[0m", file=sys.stderr)
        else:
            print(f"\033[31m프로그램을 종료합니다.\033[0m", file=sys.stderr)

        # 시리얼/스레드 정리
        try:
            if self.serial:
                self.serial.disconnect()
        except Exception:
            pass

        # stdout flush (fatal 방지)
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass

        # ✅ thread join (daemon shutdown 충돌 방지)
        try:
            if self.is_alive():
                self.join(timeout=1.5)
        except Exception:
            pass

        raise SystemExit(code)

    # -------------------------
    # 내부 유틸: bool -> u8
    # -------------------------
    @staticmethod
    def _b2u8(v: bool) -> int:
        return 1 if v else 0

    # ==================================
    # ======== gpio 제어
    # ===================================
    def digital_write(self, _pin: int, _write: bool):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[digital_write] _pin 범위 에러 (범위 0 ~ 20)")

        w = self._b2u8(_write)

        self.serial.send_protocol(ProtocolUART(
            instruction=0x01,
            parm_len=2,
            parm=[_pin, w]
        ))

        LogManager.write(LogType.DEBUG, "digital_write",
                         f"_pin:{_pin} _write:{w}")
        time.sleep(self.cmd_sleep)

    def led_digital(self, _pin: int, _write: bool):
        self.digital_write(_pin, _write)

    def dc_digital(self, _pin: int, _write: bool):
        self.digital_write(_pin, _write)

    # =================
    def analog_write(self, _pin: int, _write: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[analog_write] _pin 범위 에러 (범위 0 ~ 20)")

        if not (isinstance(_write, int) and 0 <= _write <= 255):
            self.exit_safe("[analog_write] _write 범위 에러 (범위 0 ~ 255)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x02,
            parm_len=2,
            parm=[_pin, _write]
        ))

        LogManager.write(LogType.DEBUG, "analog_write",
                         f"_pin:{_pin} _write:{_write}")
        time.sleep(self.cmd_sleep)

    def led_pwm_write(self, _pin: int, _write: bool):
        self.analog_write(_pin, _write)

    def dc_pwm(self, _pin: int, _write: bool):
        self.analog_write(_pin, _write)

    # ==================================
    # ======== 네오픽셀
    # ===================================

    def neopixel_set(self, _pin: int, _num: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[neopixel_set] _pin 범위 에러 (범위 0 ~ 20)")

        if not (isinstance(_num, int) and 0 <= _num <= 100):
            self.exit_safe("[neopixel_set] _num 범위 에러 (범위 0 ~ 100)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x05,
            parm_len=2,
            parm=[_pin, _num]
        ))
        LogManager.write(LogType.DEBUG, "neopixel_set",
                         f"_pin:{_pin} _num:{_num}")
        time.sleep(self.cmd_sleep)

    def neopixel_bright(self, _pin: int, _bright: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[neopixel_bright] _pin 범위 에러 (범위 0 ~ 20)")

        if not (isinstance(_bright, int) and 0 <= _bright <= 255):
            self.exit_safe("[neopixel_bright] _bright 범위 에러 (범위 0 ~ 100)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x06,
            parm_len=2,
            parm=[_pin, _bright]
        ))
        LogManager.write(LogType.DEBUG, "neopixel_bright",
                         f"_pin:{_pin} _bright:{_bright}")
        time.sleep(self.cmd_sleep)

    def neopixel_display_all(self, _pin: int, *_rgb):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[neopixel_display_all] _pin 범위 에러 (범위 0 ~ 20)")

        if len(_rgb) == 1 and isinstance(_rgb[0], NeoColor):
            # Enum 값을 받은 경우
            color_enum = _rgb[0]
            color = color_enum.value
        elif len(_rgb) == 1 and isinstance(_rgb[0], tuple):
            # 3개의 정수값이 담긴 튜플을 받은 경우
            # color_tuple = _rgb[0]
            color = _rgb[0]
        elif len(_rgb) == 3 and all(isinstance(arg, int) for arg in _rgb):
            # 3개의 정수값을 받은 경우
            color = _rgb
        else:
            self.exit_safe("[neopixel_display_all] 색 입력값이 올바른 매개변수 형식이 아닙니다.")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x07,
            parm_len=4,
            parm=[_pin, color[0], color[1], color[2]]
        ))
        # LogManager.write(LogType.DEBUG, "neopixel_display_all", f"_pin:{_pin} rgb:{_rgb}")
        time.sleep(self.cmd_sleep)

    def neopixel_display(self, _pin: int, _who: int,  *_rgb):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[neopixel_display] _pin 범위 에러 (범위 0 ~ 20)")

        if not (isinstance(_pin, int) and 0 <= _who <= 100):
            self.exit_safe("[neopixel_display] _who 범위 에러 (범위 0 ~ 20)")

        if len(_rgb) == 1 and isinstance(_rgb[0], NeoColor):
            # Enum 값을 받은 경우
            color_enum = _rgb[0]
            color = color_enum.value
        elif len(_rgb) == 1 and isinstance(_rgb[0], tuple):
            # 3개의 정수값이 담긴 튜플을 받은 경우
            # color_tuple = _rgb[0]
            color = _rgb[0]
        elif len(_rgb) == 3 and all(isinstance(arg, int) for arg in _rgb):
            # 3개의 정수값을 받은 경우
            color = _rgb
        else:
            self.exit_safe("[neopixel_display] 색 입력값이 올바른 매개변수 형식이 아닙니다.")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x08,
            parm_len=5,
            parm=[_pin, _who, color[0], color[1], color[2]]
        ))
        # LogManager.write(LogType.DEBUG, "neopixel_display", f"_pin:{_pin} rgb:{_rgb}")
        time.sleep(self.cmd_sleep)

    def neopixel_clear(self, _pin: int):
        self.neopixel_display_all(_pin, 0, 0, 0)

    # ==================================
    # ======== LCD
    # ===================================

    def lcd_set(self, _i2c_lcd: int, _x: int, _y: int):
        if not (isinstance(_i2c_lcd, int) and 0 <= _i2c_lcd <= 127):
            self.exit_safe("[lcd_set] _i2c_lcd 범위 에러 (범위 0 ~ 127)")
        if not (isinstance(_x, int) and 0 <= _x <= 20):
            self.exit_safe("[lcd_set] _x 범위 에러 (범위 0 ~ 20)")
        if not (isinstance(_y, int) and 0 <= _y <= 4):
            self.exit_safe("[lcd_set] _y 범위 에러 (범위 0 ~ 4)")
        # ======================================
        self.serial.send_protocol(ProtocolUART(
            instruction=0x0B,
            parm_len=3,
            parm=[_i2c_lcd, _x, _y]
        ))
        LogManager.write(LogType.DEBUG, "lcd_set",
                         f"_i2c_lcd:{_i2c_lcd} _x:{_x} _y:{_y}")
        time.sleep(self.cmd_sleep)

    def lcd_display(self, _x: int, _y: int, _text: str = "Hello, jikko!"):
        if not (isinstance(_x, int) and 0 <= _x <= 20):
            LogManager.write(LogType.ERROR, "lcd_display",
                             f"_x 범위 에러 (0~20): {_x}")
            return

        if not (isinstance(_y, int) and 0 <= _y <= 4):
            LogManager.write(LogType.ERROR, "lcd_display",
                             f"_y 범위 에러 (0~4): {_y}")
            return

        # ✅ ASCII로 변환하되, 못 바꾸는 문자는 '?'로 치환
        # errors='replace' → ASCII 불가 문자를 '?'로 바꿈
        raw = _text.encode("ascii", errors="replace")

        # ✅ 20바이트 초과면 자르기 (멈추지 않음)
        if len(raw) > 20:
            LogManager.write(LogType.WARNING, "lcd_display",
                             "text 20byte 초과 → 잘라서 전송")
            raw = raw[:20]

        # ✅ 20바이트 미만이면 공백 패딩
        raw = raw.ljust(20, b'\x20')

        parms = [_x, _y] + list(raw)

        self.serial.send_protocol(ProtocolUART(
            instruction=0x0C,
            parm_len=22,     # x + y + text(20)
            parm=parms
        ))

        time.sleep(self.cmd_sleep)

    def lcd_clear(self):
        self.serial.send_protocol(ProtocolUART(
            instruction=0x0D,
            parm_len=1,     # x + y + text(20)
            parm=[0]
        ))

        time.sleep(self.cmd_sleep)

    # ==================================
    # ======== DF PLAYER MP3 입니다.
    # ===================================

    def mp3_set(self, _rx: int, _tx: int):
        if not (isinstance(_rx, int) and 0 <= _rx <= 20):
            self.exit_safe("[mp3_set] _rx 범위 에러 (범위 0 ~ 20)")
        if not (isinstance(_tx, int) and 0 <= _tx <= 20):
            self.exit_safe("[mp3_set] _tx 범위 에러 (범위 0 ~ 20)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x10,
            parm_len=2,
            parm=[_rx, _tx]
        ))
        LogManager.write(LogType.DEBUG, "mp3_set", f"_rx:{_rx} _tx:{_tx}")
        time.sleep(self.cmd_sleep)

    def mp3_volume(self, _volume: int):
        if not (isinstance(_volume, int) and 0 <= _volume <= 30):
            self.exit_safe("[mp3_volume] _volume 범위 에러 (범위 0 ~ 30)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x11,
            parm_len=1,
            parm=[_volume]
        ))
        LogManager.write(LogType.DEBUG, "mp3_volume", f"_volume:{_volume}")
        time.sleep(self.cmd_sleep)

    def mp3_play(self, _play: int):
        if not (isinstance(_play, int) and 0 <= _play <= 100):
            self.exit_safe("[mp3_play] _play 범위 에러 (범위 0 ~ 100)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x12,
            parm_len=1,
            parm=[_play]
        ))
        LogManager.write(LogType.DEBUG, "mp3_play", f"_play:{_play}")
        time.sleep(self.cmd_sleep)

    def mp3_play_time(self, _play: int, _sec: int):
        if not (isinstance(_play, int) and 0 <= _play <= 100):
            self.exit_safe("[mp3_play_time] _play 범위 에러 (범위 0 ~ 100)")
        if not (isinstance(_play, int) and 0 <= _sec <= 100):
            self.exit_safe("[mp3_play_time] _sec 범위 에러 (범위 0 ~ 100)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x12,
            parm_len=1,
            parm=[_play]
        ))

        time.sleep(_sec + 0.01)
        self.serial.send_protocol(ProtocolUART(
            instruction=0x12,
            parm_len=1,
            parm=[0]
        ))

        LogManager.write(LogType.DEBUG, "mp3_play_time",
                         f"_play:{_play} , _sec:{_sec}")
        time.sleep(self.cmd_sleep)

    def mp3_stop(self):
        self.serial.send_protocol(ProtocolUART(
            instruction=0x12,
            parm_len=1,
            parm=[0]
        ))
        LogManager.write(LogType.DEBUG, "mp3_play", f"_play:{0}")
        time.sleep(self.cmd_sleep)

    # ==================================
    # ======== 부저 입니다.
    # ===================================
    def buzzer(self, _pin: int, _tone: int, _time: float):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[buzzer] _pin 범위 에러 (0 ~ 20)")
        if not (isinstance(_tone, int) and 0 <= _tone <= 9999):
            self.exit_safe("[buzzer] _tone 범위 에러 (0 ~ 9999)")
        if not isinstance(_time, (int, float)) or _time < 0:
            self.exit_safe("[buzzer] _time 값 에러")

        time_int = int(_time)
        if time_int > 250:
            self.exit_safe("[buzzer] _time 정수부 초과 (최대 250)")

        tone_str = f"{_tone:04d}"
        tone_digits = [int(d) for d in tone_str]

        time_frac = int(round((_time - time_int) * 100))
        if time_frac > 99:
            time_frac = 99  # 안전 클램프

        # -------------------------------
        # 패킷 전송
        packet = ProtocolUART(
            instruction=0x14,
            parm_len=7,
            parm=[
                _pin,
                tone_digits[0], tone_digits[1], tone_digits[2], tone_digits[3],
                time_int, time_frac
            ]
        )

        self.serial.send_protocol(packet)
        time.sleep(_time)

        packet = ProtocolUART(
            instruction=0x14,
            parm_len=7,
            parm=[_pin, 0, 0, 0, 0, 0, 1]
        )

        self.serial.send_protocol(packet)
        time.sleep(0.1)
        time.sleep(self.cmd_sleep)

    # ==================================
    # ======== 서보모터
    # ===================================
    def servo_degree(self, _pin: int, _write: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[servo_degree] _pin 범위 에러 (0 ~ 20)")
        if not (isinstance(_write, int) and 0 <= _write <= 180):
            self.exit_safe("[servo_degree] _write 범위 에러 (0 ~ 180)")

        self.serial.send_protocol(ProtocolUART(
            instruction=0x16,
            parm_len=2,
            parm=[_pin, _write]
        ))
        LogManager.write(LogType.DEBUG, "servo_degree",
                         f"_pin:{_pin} , _angle:{_write}")
        time.sleep(self.cmd_sleep)

    def servo_degree_time(self, _pin: int, _start: int, _stop: int, _sec: int):
        self.serial.send_protocol(ProtocolUART(
            instruction=0x17,
            parm_len=4,
            parm=[_pin, _start, _stop, _sec]
        ))

        time.sleep(int(_sec) + self.cmd_sleep)
        LogManager.write(LogType.DEBUG, "servo_degree_time", "finish")

    # ==================================
    # ======== DC Motor
    # ===================================
    def dc_digital(self, _pin: int, _write: int):
        self.digital_write(_pin, _write)

    def dc_pwm(self, _pin: int, _write: int):
        self.analog_write(_pin, _write)

    def motor1_init(self, dir1: int, dir2: int, speed: int):
        self.motor1_pin = [dir1, dir2, speed]  # 저장함 ><

    def motor2_init(self, dir1: int, dir2: int, speed: int):
        self.motor2_pin = [dir1, dir2, speed]  # 저장함 ><

    def motor1_turn_cw(self, speed: int):
        if speed > 255:
            speed = 255
        self._motor_run(self.motor1_pin, 1, speed)

    def motor1_turn_ccw(self, speed: int):
        if speed > 255:
            speed = 255
        self._motor_run(self.motor1_pin, 2, speed)

    def motor1_turn_stop(self):
        self._motor_run(self.motor1_pin, 0, 0)

    def motor2_turn_cw(self, speed: int):
        if speed > 255:
            speed = 255
        self._motor_run(self.motor2_pin, 1, speed)

    def motor2_turn_ccw(self, speed: int):
        if speed > 255:
            speed = 255
        self._motor_run(self.motor2_pin, 2, speed)

    def motor2_turn_stop(self):
        self._motor_run(self.motor2_pin, 0, 0)

    def _motor_run(self, motor_pins: list, direction: int, speed: int):
        if len(motor_pins) != 3:
            self.exit_safe("motor_pins 초기화 필요 ")

        parms = [motor_pins[2], speed, motor_pins[0], 0, motor_pins[1], 0]

        if direction == 1:  # 정방향
            parms[3] = 0
            parms[5] = 1
        elif direction == 2:  # 역방향
            parms[3] = 1
            parms[5] = 0
        else:  # 정지
            parms[3] = 0
            parms[5] = 0

        self.serial.send_protocol(ProtocolUART(
            instruction=0x30,
            parm_len=6,
            parm=parms
        ))

        # LogManager.write(LogType.DEBUG, "_motor_run", f" motor_pins:{motor_pins} direction:{direction} speed:{speed}")
        time.sleep(self.cmd_sleep)

    # ==================================
    # ======== 도트 매트릭스
    # ===================================

    def dotmatrix_set(self, _DIN, _CS, _CLK):
        self.serial.send_protocol(ProtocolUART(
            instruction=0x18,
            parm_len=3,
            parm=[_DIN, _CS, _CLK]
        ))
        time.sleep(self.cmd_sleep)
        LogManager.write(LogType.DEBUG, "dotmatrix_set",
                         f"_DIN:{_DIN} _CS {_CS} _CLK {_CLK}")

    def dotmatrix_list(self, _image_list: list):
        if type(_image_list) != list:
            self.exit_safe("[dotmatrix_list] _image_list 는 list 형식이여야합니다.")
            return

        if len(_image_list) < 8:
            self.exit_safe("[dotmatrix_list] _image_list 는8개 배열 필요")
            return

        self.serial.send_protocol(ProtocolUART(
            instruction=0x20,
            parm_len=9,
            parm=[
                0,
                _image_list[0],
                _image_list[1],
                _image_list[2],
                _image_list[3],
                _image_list[4],
                _image_list[5],
                _image_list[6],
                _image_list[7],
            ]
        ))

        LogManager.write(LogType.DEBUG, "dotmatrix_list",
                         f"hwo: {0} , {_image_list}")
        time.sleep(self.cmd_sleep)

    def dotmatrix_bright(self, _bright):
        if not (isinstance(_bright, int) and 0 <= _bright <= 16):
            self.exit_safe("[dotmatrix_bright] 밝기값은 최대 15 입니다.")
        self.serial.send_protocol(ProtocolUART(
            instruction=0x19,
            parm_len=2,
            parm=[
                0,
                _bright
            ]
        )
        )
        LogManager.write(LogType.DEBUG, "dotmatrix_bright",
                         f"_bright: {_bright}")
        time.sleep(self.cmd_sleep)

    def dotmarix_draw_hex(self, _hex_image):
        _hex_list = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
        for i in range(0, 8, 1):
            row = (_hex_image >> i * 8) & 0xFF
            _hex_list[i] = row

        self.dotmatrix_list(_hex_list)

    def dotmatrix_image(self, _image_name: str):
        if type(_image_name) != str:
            return

        if _image_name == "heart":
            self.dotmarix_draw_hex(0x183c7effffffff66)
            return

        if _image_name == "empty_heart":
            self.dotmarix_draw_hex(0x1824428181819966)
            return

        if _image_name == "circle":
            self.dotmarix_draw_hex(0x3c4281818181423c)
            return

        if _image_name == "x":
            self.dotmarix_draw_hex(0x8142241818244281)
            return

        if _image_name == "up":
            self.dotmarix_draw_hex(0x18181899db7e3c18)
            return

        if _image_name == "down":
            self.dotmarix_draw_hex(0x183c7edb99181818)
            return

        if _image_name == "left":
            self.dotmarix_draw_hex(0x180c06ffff060c18)
            return

        if _image_name == "right":
            self.dotmarix_draw_hex(0x183060ffff603018)
            return

        if _image_name == "happy":
            self.dotmarix_draw_hex(0x3c42810000a54200)
            return

        if _image_name == "sad":
            self.dotmarix_draw_hex(0x423c00004242e700)
            return

        if _image_name == "angry":
            self.dotmarix_draw_hex(0x81423c0000244281)
            return

        if _image_name == "smile":
            self.dotmarix_draw_hex(0x18243c8142244281)
            return

    def dotmatrix_clean(self):
        self.dotmarix_draw_hex(0x0000000000000000)

    def device_reset(self):

        self.serial.send_protocol(ProtocolUART(
            instruction=0xCC,
            parm_len=1,
            parm=[0]
        ))

        time.sleep(self.cmd_sleep)

    # ==================================
    # ======== 수신 영역 입니다 ㅠㅠㅠㅠㅠㅠㅠ
    # ===================================
    '''
        self.enable_rx_mode = false;
        self.rx_protocol = ProtocolUART( 0, 0, 0)
    '''

    def __on_rx(self, pkt: ProtocolUART):
        # 기대한 instruction인지 확인
        if getattr(self, "_expect_instruction", None) != pkt.instruction:
            return

        # 기본 OK 체크: parm[0]==0xA0
        if not pkt.parm or pkt.parm[0] != 0xA0:
            return

        # 추가 조건(있으면)
        ok_check = getattr(self, "_ok_check", None)
        if ok_check and not ok_check(pkt):
            return

        # print(pkt)
        self.rx_protocol = pkt
        self.rx_enable = True

    def _request(self,
                 instruction: int,
                 params: list[int],
                 timeout: float = 1.5,
                 ok_check: Optional[Callable[[ProtocolUART], bool]] = None,
                 parser: Optional[Callable[[ProtocolUART], Any]] = None):
        """
        instruction/params로 요청 보내고,
        timeout 내 정상 응답 오면 parser(pkt) 결과 반환.
        실패하면 False 반환.
        """
        # TX 세팅
        self.tx_protocol.instruction = instruction
        self.tx_protocol.parm_len = len(params)
        self.tx_protocol.parm = params

        # RX 상태 초기화 (⚠️ send 전에 해야 안전)
        self.rx_enable = False
        self.rx_protocol = None

        # 기대 조건 저장 (on_rx에서 참조)
        self._expect_instruction = instruction
        self._ok_check = ok_check  # None이면 기본 OK만

        # 송신
        self.serial.send_protocol(self.tx_protocol)

        # 대기
        start = time.monotonic()
        while True:
            if self.rx_enable and self.rx_protocol is not None:
                pkt = self.rx_protocol
                if parser:
                    return parser(pkt)
                return pkt  # parser 없으면 pkt 자체 반환

            if time.monotonic() - start > timeout:
                return False

            time.sleep(0.01)

    def switch_read(self, _pin: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[switch_read] _pin 범위 에러 (범위 0 ~ 20)")

        return self._request(
            instruction=0x40,
            params=[_pin],
            timeout=1.5,
            parser=lambda pkt: pkt.parm[1]  # OK(0xA0) 뒤 값 리턴
        )

    def analog_read(self, _pin: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[analog_read] _pin 범위 에러 (범위 0 ~ 20)")

        return self._request(
            instruction=0x42,
            params=[_pin],
            timeout=1.5,
            parser=lambda pkt: (
                (pkt.parm[1] - 48) * 1000 +
                (pkt.parm[2] - 48) * 100 +
                (pkt.parm[3] - 48) * 10 +
                (pkt.parm[4] - 48)
            )
        )

    def cds_read(self, _pin: int):
        return self.analog_read(_pin)

    def soil_read(self, _pin: int):
        return self.analog_read(_pin)

    def sound_read(self, _pin: int):
        return self.analog_read(_pin)

    def ir_read(self, _pin: int):
        return self.analog_read(_pin)

    # =========== 온도 습도 측정
    def temp_read(self, _pin: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[temp_read] _pin 범위 에러 (범위 0 ~ 20)")

        return self._request(
            instruction=0x44,
            params=[_pin],
            timeout=1.5,
            parser=lambda pkt: (
                pkt.parm[1]
            )
        )

    def humi_read(self, _pin: int):
        if not (isinstance(_pin, int) and 0 <= _pin <= 20):
            self.exit_safe("[humi_read] _pin 범위 에러 (범위 0 ~ 20)")

        return self._request(
            instruction=0x44,
            params=[_pin],
            timeout=1.5,
            parser=lambda pkt: (
                pkt.parm[2]
            )
        )

    # ========================
    # ====== 소나 측정입니다.
    # ========================
    def sonic_read(self, _trig: int, _echo: int):
        if not (isinstance(_trig, int) and 0 <= _trig <= 20):
            self.exit_safe("[sonic_read] _trig 범위 에러 (범위 0 ~ 20)")
        if not (isinstance(_echo, int) and 0 <= _echo <= 20):
            self.exit_safe("[sonic_read] _echo 범위 에러 (범위 0 ~ 20)")

        return self._request(
            instruction=0x46,
            params=[_trig, _echo],
            timeout=1.5,
            parser=lambda pkt: (
                # 99.9cm 포맷 조합
                (pkt.parm[1] * 10 + pkt.parm[2]) + (pkt.parm[3] * 0.1)
            )
        )

    def dust_read(self, _pin_led: int, _pin_read: int):
        if not (isinstance(_pin_led, int) and 0 <= _pin_led <= 20):
            self.exit_safe("[dust_read] _pin_led 범위 에러 (범위 0 ~ 20)")
        if not (isinstance(_pin_read, int) and 0 <= _pin_read <= 20):
            self.exit_safe("[dust_read] _pin_read 범위 에러 (범위 0 ~ 20)")

        return self._request(
            instruction=0x48,
            params=[_pin_led, _pin_read],
            timeout=1.5,
            parser=lambda pkt: (
                (pkt.parm[1] - 48) * 1000 +
                (pkt.parm[2] - 48) * 100 +
                (pkt.parm[3] - 48) * 10 +
                (pkt.parm[4] - 48)
            )
        )

    def motor_init(self):
        self.motor1_init(4, 5, 8)
        self.motor2_init(2, 3, 9)

    def motor_forward(self, speed: int):
        self.motor1_turn_cw(speed)
        self.motor2_turn_ccw(speed)

    def motor_back(self, speed: int):
        self.motor1_turn_ccw(speed)
        self.motor2_turn_cw(speed)

    def motor_left(self, speed: int):
        self.motor1_turn_stop()
        self.motor2_turn_cw(speed)

    def motor_right(self, speed: int):
        self.motor1_turn_cw(speed)
        self.motor1_turn_stop()

    def motor_stop(self):
        self.motor1_turn_stop()
        self.motor2_turn_stop()
