import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import customtkinter as ctk
from PIL import Image, ImageTk
import random
import time
import threading
import os

class RPSGame(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Hand Pose 가위바위보 게임 (Tasks API)")
        self.geometry("1200x850")
        
        # 테마 설정
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")

        # MediaPipe Tasks 설정
        model_path = 'hand_landmarker.task'
        if not os.path.exists(model_path):
            print("모델 파일이 없습니다. 다운로드가 필요합니다.")
        
        base_options = python.BaseOptions(model_asset_path=model_path)
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.IMAGE,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5
        )
        self.detector = vision.HandLandmarker.create_from_options(options)

        # 게임 상태 변수
        self.user_choice = None
        self.computer_choice = None
        self.game_result = "준비 완료!"
        self.is_playing = False
        self.countdown = 0
        
        # 레이아웃
        self.grid_columnconfigure(0, weight=2)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # 왼쪽: 카메라 및 인식 화면
        self.cam_frame = ctk.CTkFrame(self)
        self.cam_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        
        self.video_label = ctk.CTkLabel(self.cam_frame, text="카메라 연결 중...")
        self.video_label.pack(expand=True, fill="both", padx=10, pady=10)

        # 오른쪽: 대결 정보 및 결과
        self.info_frame = ctk.CTkFrame(self)
        self.info_frame.grid(row=0, column=1, padx=(0, 20), pady=20, sticky="nsew")

        self.status_label = ctk.CTkLabel(self.info_frame, text="가위바위보!", font=("Pretendard", 32, "bold"))
        self.status_label.pack(pady=40)

        self.comp_label = ctk.CTkLabel(self.info_frame, text="🤖 컴퓨터의 선택:", font=("Pretendard", 18))
        self.comp_label.pack(pady=10)
        
        self.comp_emoji = ctk.CTkLabel(self.info_frame, text="❓", font=("Segoe UI Emoji", 80))
        self.comp_emoji.pack(pady=20)

        self.result_text = ctk.CTkLabel(self.info_frame, text=self.game_result, font=("Pretendard", 24, "bold"), text_color="#FFCC00")
        self.result_text.pack(pady=30)

        self.start_btn = ctk.CTkButton(self.info_frame, text="🎮 게임 시작", command=self.start_game, 
                                      font=("Pretendard", 20, "bold"), height=60)
        self.start_btn.pack(pady=20, padx=20, fill="x")

        # 웹캠 설정
        self.cap = cv2.VideoCapture(0)
        self.update_frame()

    def start_game(self):
        if self.is_playing: return
        
        self.is_playing = True
        self.start_btn.configure(state="disabled")
        self.game_result = "준비..."
        self.result_text.configure(text=self.game_result, text_color="#FFCC00")
        self.comp_emoji.configure(text="❓")
        
        threading.Thread(target=self.run_countdown).start()

    def run_countdown(self):
        for i in range(3, 0, -1):
            self.game_result = str(i)
            self.after(0, lambda v=i: self.result_text.configure(text=str(v)))
            time.sleep(1)
        
        # 판정 순간
        self.game_result = "짠!"
        self.after(0, self.evaluate_game)

    def evaluate_game(self):
        user_gesture = self.user_choice
        
        if not user_gesture:
            self.result_text.configure(text="손이 보이지 않아요!", text_color="red")
            self.start_btn.configure(state="normal")
            self.is_playing = False
            return

        choices = ["가위", "바위", "보"]
        emojis = {"가위": "✌️", "바위": "✊", "보": "🖐️"}
        self.computer_choice = random.choice(choices)
        self.comp_emoji.configure(text=emojis[self.computer_choice])

        result = ""
        color = "white"
        if user_gesture == self.computer_choice:
            result = "비겼습니다!"
            color = "#AAAAAA"
        elif (user_gesture == "가위" and self.computer_choice == "보") or \
             (user_gesture == "바위" and self.computer_choice == "가위") or \
             (user_gesture == "보" and self.computer_choice == "바위"):
            result = "🎉 당신이 이겼습니다!"
            color = "#00FF00"
        else:
            result = "💀 당신이 졌습니다..."
            color = "#FF3333"

        self.result_text.configure(text=result, text_color=color)
        self.start_btn.configure(state="normal")
        self.is_playing = False

    def get_gesture(self, landmarks):
        # landmarks: List of landmarks
        # 8: Index Tip, 12: Middle Tip, 16: Ring Tip, 20: Pinky Tip
        # 5: Index MCP, 9: Middle MCP, 13: Ring MCP, 17: Pinky MCP
        
        finger_tips = [8, 12, 16, 20]
        finger_mcp = [5, 9, 13, 17]
        
        up_counts = 0
        for i in range(4):
            if landmarks[finger_tips[i]].y < landmarks[finger_mcp[i]].y:
                up_counts += 1
        
        # 간단한 판정 로직
        if up_counts == 0:
            return "바위"
        elif up_counts == 4:
            return "보"
        elif up_counts == 2 and landmarks[8].y < landmarks[5].y and landmarks[12].y < landmarks[9].y:
            return "가위"
        else:
            return None

    def draw_landmarks_manual(self, image, landmarks):
        h, w, _ = image.shape
        # 선 그리기 연결 정보
        connections = [
            (0, 1), (1, 2), (2, 3), (3, 4), # 엄지
            (0, 5), (5, 6), (6, 7), (7, 8), # 검지
            (0, 9), (9, 10), (10, 11), (11, 12), # 중지
            (0, 13), (13, 14), (14, 15), (15, 16), # 약지
            (0, 17), (17, 18), (18, 19), (19, 20), # 소지
            (5, 9), (9, 13), (13, 17) # 손바닥
        ]
        
        coords = []
        for lm in landmarks:
            cx, cy = int(lm.x * w), int(lm.y * h)
            coords.append((cx, cy))
            cv2.circle(image, (cx, cy), 5, (0, 255, 0), -1)
            
        for connection in connections:
            start_idx, end_idx = connection
            cv2.line(image, coords[start_idx], coords[end_idx], (0, 255, 0), 2)

    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            
            # 인식 수행
            detection_result = self.detector.detect(mp_image)
            
            self.user_choice = None
            if detection_result.hand_landmarks:
                for hand_landmarks in detection_result.hand_landmarks:
                    # 수동으로 랜드마크 그리기
                    self.draw_landmarks_manual(frame, hand_landmarks)
                    
                    # 제스처 판별
                    self.user_choice = self.get_gesture(hand_landmarks)
                    
                    if self.user_choice:
                        cv2.putText(frame, f"Gesture: {self.user_choice}", (10, 50), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

            # UI 표시
            frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            w = self.video_label.winfo_width()
            h = self.video_label.winfo_height()
            if w < 100: w = 640
            if h < 100: h = 480
            
            img = Image.fromarray(frame)
            img = img.resize((w, h), Image.Resampling.LANCZOS)
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(w, h))
            self.video_label.configure(image=ctk_img, text="")
            self.video_label.image = ctk_img

        self.after(10, self.update_frame)

    def on_closing(self):
        if hasattr(self, 'cap') and self.cap.isOpened():
            self.cap.release()
        self.destroy()

if __name__ == "__main__":
    app = RPSGame()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
