import cv2
import customtkinter as ctk
from PIL import Image, ImageTk
import os
from datetime import datetime
import threading
import time
import sys

# jikko 라이브러리 경로 추가
sys.path.append(os.path.join(os.getcwd(), "new_hex_test"))
from jikko.jikko import Pyjikko, A0

class WebcamApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("AI Webcam Studio with Arduino")
        self.geometry("1100x750")
        
        # 테마 설정
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # 폴더 생성
        self.save_path = "captures"
        if not os.path.exists(self.save_path):
            os.makedirs(self.save_path)

        # 아두이노 설정
        self.arduino = None
        self.arduino_port = "COM15"  # COM15로 수정
        self.cds_pin = A0
        self.led_pin = 5
        self.cds_threshold = 300  # 조도센서 임계값 300으로 수정
        self.is_arduino_connected = False
        
        # 레이아웃 구성
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # 왼쪽: 웹캠 화면 영역
        self.cam_frame = ctk.CTkFrame(self)
        self.cam_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        
        self.video_label = ctk.CTkLabel(self.cam_frame, text="카메라 로딩 중...")
        self.video_label.pack(expand=True, fill="both", padx=10, pady=10)

        # 하단 컨트롤 영역
        self.ctrl_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.ctrl_frame.grid(row=1, column=0, pady=(0, 20))

        self.capture_btn = ctk.CTkButton(self.ctrl_frame, text="📸 사진 찍기", command=self.capture_image, 
                                        font=("Pretendard", 18, "bold"), height=50, width=200)
        self.capture_btn.pack(side="left", padx=10)

        self.arduino_status_label = ctk.CTkLabel(self.ctrl_frame, text="아두이노 연결 시도 중...", font=("Pretendard", 12))
        self.arduino_status_label.pack(side="left", padx=10)

        # 오른쪽: 갤러리 영역
        self.gallery_frame = ctk.CTkFrame(self, width=250)
        self.gallery_frame.grid(row=0, column=1, rowspan=2, padx=(0, 20), pady=20, sticky="nsew")
        
        self.gallery_title = ctk.CTkLabel(self.gallery_frame, text="갤러리", font=("Pretendard", 20, "bold"))
        self.gallery_title.pack(pady=10)

        self.scroll_gallery = ctk.CTkScrollableFrame(self.gallery_frame)
        self.scroll_gallery.pack(expand=True, fill="both", padx=5, pady=5)

        # 웹캠 설정
        self.cap = cv2.VideoCapture(0)
        
        # 초기화 실행
        self.init_arduino()
        self.update_webcam()
        self.load_gallery()

    def init_arduino(self):
        def connect():
            try:
                self.arduino = Pyjikko()
                if self.arduino.serial_connect(self.arduino_port):
                    self.is_arduino_connected = True
                    self.arduino_status_label.configure(text=f"아두이노 연결됨 ({self.arduino_port})", text_color="green")
                    # 센서 모니터링 스레드 시작
                    threading.Thread(target=self.monitor_sensors, daemon=True).start()
                else:
                    self.arduino_status_label.configure(text="연결 실패 (포트 확인 요망)", text_color="red")
            except Exception as e:
                self.arduino_status_label.configure(text=f"에러: {str(e)[:20]}...", text_color="red")

        threading.Thread(target=connect, daemon=True).start()

    def monitor_sensors(self):
        last_trigger_time = 0
        while self.is_arduino_connected:
            try:
                cds_value = self.arduino.cds_read(self.cds_pin)
                # print(f"CDS Value: {cds_value}") # 디버깅용
                
                # 조도센서 값이 임계값을 넘고 (가려짐), 마지막 촬영 후 2초 경과 시
                if cds_value > self.cds_threshold and (time.time() - last_trigger_time) > 2.0:
                    print(f"센서 트리거 발생! 값: {cds_value}")
                    self.capture_image()
                    last_trigger_time = time.time()
                
                time.sleep(0.1)
            except Exception as e:
                print(f"센서 읽기 오류: {e}")
                time.sleep(1)

    def update_webcam(self):
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            
            # 레이아웃에 맞게 리사이즈 (동적 크기 반영)
            w = self.video_label.winfo_width()
            h = self.video_label.winfo_height()
            if w < 100: w = 640
            if h < 100: h = 480
            
            img = Image.fromarray(frame)
            img = img.resize((w, h), Image.Resampling.LANCZOS)
            
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))
            self.video_label.configure(image=ctk_img, text="")
            self.video_label.image = ctk_img

        self.after(10, self.update_webcam)

    def capture_image(self):
        ret, frame = self.cap.read()
        if ret:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"capture_{timestamp}.jpg"
            filepath = os.path.join(self.save_path, filename)
            
            # 이미지 파일 저장
            cv2.imwrite(filepath, frame)
            print(f"이미지 저장됨: {filepath}")
            
            # 아두이노 LED 피드백
            if self.is_arduino_connected:
                def led_feedback():
                    self.arduino.digital_write(self.led_pin, True)
                    time.sleep(2.0)  # 2초간 점등으로 수정
                    self.arduino.digital_write(self.led_pin, False)
                threading.Thread(target=led_feedback, daemon=True).start()
            
            # UI 업데이트 (갤러리 추가) - 메인 스레드에서 실행되도록 after 사용
            self.after(0, lambda: self.add_to_gallery(filepath))

    def load_gallery(self):
        for widget in self.scroll_gallery.winfo_children():
            widget.destroy()

        if not os.path.exists(self.save_path): return
        
        files = [os.path.join(self.save_path, f) for f in os.listdir(self.save_path) if f.endswith(('.png', '.jpg', '.jpeg'))]
        files.sort(key=os.path.getmtime, reverse=True)

        for f in files:
            self.add_to_gallery(f)

    def add_to_gallery(self, image_path):
        try:
            img = Image.open(image_path)
            # 썸네일 크기 고정
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(180, 135))
            
            img_btn = ctk.CTkButton(self.scroll_gallery, text="", image=ctk_img, 
                                   fg_color="transparent", hover_color="#2B2B2B",
                                   command=lambda p=image_path: self.open_full_image(p))
            img_btn.pack(pady=5)
        except Exception as e:
            print(f"갤러리 로딩 실패: {e}")

    def open_full_image(self, path):
        os.startfile(path)

    def on_closing(self):
        self.is_arduino_connected = False
        if self.arduino:
            try: self.arduino.exit_safe("App closing...")
            except: pass
        if hasattr(self, 'cap') and self.cap.isOpened():
            self.cap.release()
        self.destroy()

if __name__ == "__main__":
    app = WebcamApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
