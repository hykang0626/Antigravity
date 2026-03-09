import serial
import threading
import time
from typing import Optional, Callable
from jikko.support_log import LogManager, LogType
from jikko.table import ProtocolUART

TAG = "Serial"

HDR1 = 0xFF
HDR2 = 0xFD


# =========================
# CRC16 MODBUS (Arduino 동일)
# poly=0xA001, init=0xFFFF
# =========================
def crc16_modbus(data: bytes, init: int = 0xFFFF) -> int:
    crc = init
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 0x0001:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1
        crc &= 0xFFFF
    return crc


class SerialManager:
    def __init__(
        self,
        baudrate: int = 115200,
        timeout: float = 0.1,
        tx_interval: float = 0.05,
        on_receive_protocol: Optional[Callable[[ProtocolUART], None]] = None,
        show_fps: bool = False,
        device_name: str = "DEVICE"
    ):
        self.baudrate = baudrate
        self.timeout = timeout
        self.tx_interval = tx_interval

        self.on_receive_protocol = on_receive_protocol
        self.show_fps = show_fps
        self.device_name = device_name

        self.ser: Optional[serial.Serial] = None
        self.port: Optional[str] = None

        # =========================
        # RX
        # =========================
        self._rx_thread: Optional[threading.Thread] = None
        self._rx_running = False
        self._rx_buffer = bytearray()
        self._rx_lock = threading.Lock()

        # =========================
        # TX (단일 데이터 반복 송신)
        # =========================
        self._tx_thread: Optional[threading.Thread] = None
        self._tx_running = False
        self._tx_data: Optional[ProtocolUART] = None
        self._tx_lock = threading.Lock()

        # =========================
        # 성공/실패 판정 상태
        # TX 보낸 뒤 다음 TX 전까지 RX(유효 패킷) 1개라도 오면 성공
        # =========================
        self._waiting_rx = False
        self._waiting_lock = threading.Lock()

        # =========================
        # 통계 (FPS/성공률)
        # =========================
        self._stat_lock = threading.Lock()
        self._tx_sent = 0
        self._tx_success = 0
        self._tx_fail = 0
        self._rx_packets = 0
        self._rx_crc_fail = 0

        self._fps_thread: Optional[threading.Thread] = None
        self._fps_running = False

    # =========================
    # Connect / Disconnect
    # =========================
    def connect(self, port: str) -> bool:
        if self.is_connected():
            LogManager.write(LogType.USER, TAG, "이미 연결되어 있습니다.")
            return True

        try:
            self.port = port
            self.ser = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                timeout=self.timeout
            )

            self._start_rx_thread()
            self._start_tx_thread()
            if self.show_fps:
                self._start_fps_thread()

            LogManager.write(LogType.USER, TAG, f"{self.port} 가 연결 되었습니다.")
            return True

        except serial.SerialException as e:
            LogManager.write(LogType.USER, TAG, f"{self.port} 연결실패.. 사유: {e}")
            self.ser = None
            return False

    def disconnect(self):
        self._stop_fps_thread()
        self._stop_tx_thread()
        self._stop_rx_thread()

        if self.ser and self.ser.is_open:
            self.ser.close()
            LogManager.write(LogType.USER, TAG, f"연결 해제 {self.port}")

        self.ser = None
        self.port = None

    def is_connected(self) -> bool:
        return self.ser is not None and self.ser.is_open

    # =========================
    # TX API
    # =========================
    def send_protocol(self, pkt: ProtocolUART):
        """TX 데이터 1개만 유지 (덮어쓰기)"""
        with self._tx_lock:
            self._tx_data = pkt
           # print(self._tx_data)

    def clear_tx(self):
        with self._tx_lock:
            self._tx_data = None

    # =========================
    # TX Thread
    # =========================
    def _start_tx_thread(self):
        if self._tx_thread and self._tx_thread.is_alive():
            return
        self._tx_running = True
        self._tx_thread = threading.Thread(target=self._tx_loop, daemon=True)
        self._tx_thread.start()
        LogManager.write(LogType.DEBUG, TAG,
                         f"TX thread started ({self.tx_interval}s)")

    def _stop_tx_thread(self):
        self._tx_running = False
        if self._tx_thread:
            self._tx_thread.join(timeout=1.0)
            self._tx_thread = None
            LogManager.write(LogType.DEBUG, TAG, "TX thread stopped")

    def _tx_loop(self):
        while self._tx_running:
            try:
                # ✅ 이전 TX에 대한 RX가 없었다면 "실패" 처리 (다음 TX 직전 판정)
                with self._waiting_lock:
                    if self._waiting_rx:
                        with self._stat_lock:
                            self._tx_fail += 1
                        self._waiting_rx = False

                # 최신 TX 데이터 읽기
                with self._tx_lock:
                    pkt = self._tx_data

                if pkt:
                    raw = self._build_packet(pkt)
                    self._write_raw(raw)

                    with self._stat_lock:
                        self._tx_sent += 1

                    # 이번 TX에 대한 RX 대기 시작
                    with self._waiting_lock:
                        self._waiting_rx = True

            except Exception as e:
                LogManager.write(LogType.ERROR, TAG, f"TX error: {e}")

            time.sleep(self.tx_interval)

    def _write_raw(self, data: bytes):
        if self.is_connected():
            self.ser.write(data)
            # print("TX: " + data.hex(" ").upper())

    def _build_packet(self, p: ProtocolUART) -> bytes:
        # P_len = param 개수
        packet = bytearray()
        packet.append(0xFF)
        packet.append(0xFD)
        packet.append(p.parm_len)        # param_len
        packet.append(p.instruction)     # CMD
        packet.extend(p.parm)            # Param...

        # CRC = CMD + Param
        crc = crc16_modbus(packet[3:3 + 1 + p.parm_len])
        packet.append(crc & 0xFF)
        packet.append((crc >> 8) & 0xFF)

        return bytes(packet)

    # =========================
    # RX Thread
    # =========================
    def _start_rx_thread(self):
        if self._rx_thread and self._rx_thread.is_alive():
            return
        self._rx_running = True
        self._rx_thread = threading.Thread(target=self._rx_loop, daemon=True)
        self._rx_thread.start()
        LogManager.write(LogType.DEBUG, TAG, "RX thread started")

    def _stop_rx_thread(self):
        self._rx_running = False
        if self._rx_thread:
            self._rx_thread.join(timeout=1.0)
            self._rx_thread = None
            LogManager.write(LogType.DEBUG, TAG, "RX thread stopped")

    def _rx_loop(self):
        while self._rx_running:
            try:
                if self.ser and self.ser.in_waiting > 0:
                    data = self.ser.read(self.ser.in_waiting)
                    # print("  RX: " + data.hex(" ").upper())

                    with self._rx_lock:
                        self._rx_buffer.extend(data)
                    self._parse_rx_buffer()
                else:
                    time.sleep(0.01)
            except serial.SerialException as e:
                LogManager.write(LogType.ERROR, TAG, f"RX error: {e}")
                break

    def _parse_rx_buffer(self):
        """
        RX packet format (Arduino 기준):
        FF FD | P_len | CMD | Param... | CRC_L | CRC_H

        P_len = param 개수
        CRC16 = CMD + Param
        """
        with self._rx_lock:
            buf = self._rx_buffer

            while True:
                # 최소 패킷 길이: FF FD + P_len + CMD + CRC2 = 6
                if len(buf) < 6:
                    return

                # 헤더 정렬
                if buf[0] != HDR1 or buf[1] != HDR2:
                    buf.pop(0)
                    continue

                param_len = buf[2]
                total_len = 6 + param_len  # header2 + plen1 + cmd1 + param + crc2

                # 아직 전체 패킷 안 들어왔으면 대기
                if len(buf) < total_len:
                    return

                # 프레임 추출
                frame = bytes(buf[:total_len])
                del buf[:total_len]

                # -------------------------
                # frame 구조 분해
                # -------------------------
                # frame[0] = 0xFF
                # frame[1] = 0xFD
                # frame[2] = param_len
                # frame[3] = CMD
                # frame[4 : 4+param_len] = Param
                # frame[-2] = CRC_L
                # frame[-1] = CRC_H

                cmd = frame[3]
                params = list(frame[4:4 + param_len])

                crc_rx = frame[-2] | (frame[-1] << 8)

                # CRC 계산 (CMD + Param)
                crc_calc = crc16_modbus(frame[3:4 + param_len])

                if crc_rx != crc_calc:
                    # CRC 불일치 → 패킷 버림
                    with self._stat_lock:
                        self._rx_crc_fail += 1
                    continue

                # -------------------------
                # 유효 패킷 수신 성공
                # -------------------------
                with self._stat_lock:
                    self._rx_packets += 1

                # 성공 판정:
                # TX 보낸 후 다음 TX 전까지 RX 1개라도 오면 성공
                with self._waiting_lock:
                    if self._waiting_rx:
                        with self._stat_lock:
                            self._tx_success += 1
                        self._waiting_rx = False

                # ProtocolUART 생성
                pkt = ProtocolUART(
                    instruction=cmd,
                    parm_len=param_len,
                    parm=params
                )

                # callback 호출
                if self.on_receive_protocol:
                    try:
                        self.on_receive_protocol(pkt)
                    except Exception as e:
                        LogManager.write(
                            LogType.ERROR,
                            TAG,
                            f"RX callback error: {e}"
                        )

    # =========================
    # FPS Thread
    # =========================

    def _start_fps_thread(self):
        if self._fps_thread and self._fps_thread.is_alive():
            return
        self._fps_running = True
        self._fps_thread = threading.Thread(target=self._fps_loop, daemon=True)
        self._fps_thread.start()
        LogManager.write(LogType.DEBUG, TAG, "FPS thread started")

    def _stop_fps_thread(self):
        self._fps_running = False
        if self._fps_thread:
            self._fps_thread.join(timeout=1.0)
            self._fps_thread = None
            LogManager.write(LogType.DEBUG, TAG, "FPS thread stopped")

    def _fps_loop(self):
        while self._fps_running:
            time.sleep(1.0)

            with self._stat_lock:
                tx_sent = self._tx_sent
                tx_ok = self._tx_success
                tx_fail = self._tx_fail
                rx_pkts = self._rx_packets
                rx_crc_fail = self._rx_crc_fail

                # 1초 단위 출력 후 리셋
                self._tx_sent = 0
                self._tx_success = 0
                self._tx_fail = 0
                self._rx_packets = 0
                self._rx_crc_fail = 0

            total_judge = tx_ok + tx_fail
            success_rate = (tx_ok / total_judge *
                            100.0) if total_judge else 0.0

            # "FPS"는 여기선 1초당 보낸 TX 수로 표기
            LogManager.write(
                LogType.DEBUG,
                TAG,
                f"FPS:{tx_sent - tx_fail} | 성공율:{success_rate:.1f}% "
                f"(보냄:{tx_sent}, 성공:{tx_ok}, 실패:{tx_fail}, CRCfail:{rx_crc_fail})"
            )
