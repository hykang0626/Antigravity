import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import customtkinter as ctk
from PIL import Image, ImageTk
import numpy as np
import time
import os
import threading

class ShadowCloneApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Shadow Clone Jutsu (Hand Sign Trigger)")
        self.geometry("1100x850")
        
        # 테마 설정
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        # MediaPipe 모델 경로
        seg_model_path = 'selfie_segmenter.task'
        hand_model_path = 'hand_landmarker.task'
        
        # 1. Selfie Segmenter 설정
        base_options_seg = python.BaseOptions(model_asset_path=seg_model_path)
        options_seg = vision.ImageSegmenterOptions(
            base_options=base_options_seg,
            running_mode=vision.RunningMode.IMAGE,
            output_category_mask=True,
            output_confidence_masks=True
        )
        self.segmenter = vision.ImageSegmenter.create_from_options(options_seg)

        # 2. Hand Landmarker 설정 (양손 인식)
        base_options_hand = python.BaseOptions(model_asset_path=hand_model_path)
        options_hand = vision.HandLandmarkerOptions(
            base_options=base_options_hand,
            running_mode=vision.RunningMode.IMAGE,
            num_hands=2,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5
        )
        self.hand_detector = vision.HandLandmarker.create_from_options(options_hand)

        # 상태 변수
        self.clones = [] 
        self.clone_masks = [] 
        self.max_clones = 5
        self.last_clone_time = 0
        
        # 레이아웃
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # 메인 화면 영역
        self.display_frame = ctk.CTkFrame(self)
        self.display_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        
        self.video_label = ctk.CTkLabel(self.display_frame, text="카메라 연결 중...")
        self.video_label.pack(expand=True, fill="both", padx=10, pady=10)

        # 하단 컨트롤 바
        self.ctrl_frame = ctk.CTkFrame(self)
        self.ctrl_frame.grid(row=1, column=0, padx=20, pady=(0, 20), sticky="ew")

        self.status_text = ctk.CTkLabel(self.ctrl_frame, text="양손을 교차(+)하여 술법을 발동하세요!", 
                                       font=("Pretendard", 16, "bold"), text_color="#00FF00")
        self.status_text.pack(side="left", padx=20, pady=20)

        self.reset_btn = ctk.CTkButton(self.ctrl_frame, text="🔄 모든 분신 해제", 
                                      command=self.reset_clones, 
                                      font=("Pretendard", 16), height=50, fg_color="#333333")
        self.reset_btn.pack(side="right", padx=20, pady=20)

        # 웹캠 설정
        self.cap = cv2.VideoCapture(0)
        self.update_frame()

    def create_clone(self, frame, mask):
        # 이제 정지 이미지를 저장하는 대신 동기화된 분신 개수를 늘립니다.
        if len(self.clones) < self.max_clones:
            # 상태 표시를 위해 리스트에 하나 추가 (더미 데이터)
            self.clones.append(True) 
            self.last_clone_time = time.time()
            print(f"술법 발동! 동기화된 분신 소환됨. (총 {len(self.clones)}명)")

    def reset_clones(self):
        self.clones = []
        print("모든 분신이 해제되었습니다.")

    def shift_image(self, image, x_offset):
        # 이미지를 수평으로 이동시키는 함수
        rows, cols = image.shape[:2]
        M = np.float32([[1, 0, x_offset], [0, 1, 0]])
        return cv2.warpAffine(image, M, (cols, rows))

    def draw_landmarks_manual(self, image, landmarks):
        h, w, _ = image.shape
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
            cv2.circle(image, (cx, cy), 4, (0, 255, 0), -1)
            
        for connection in connections:
            start_idx, end_idx = connection
            if start_idx < len(coords) and end_idx < len(coords):
                cv2.line(image, coords[start_idx], coords[end_idx], (0, 255, 0), 1)

    def check_hand_sign(self, detection_result, frame):
        if not detection_result.hand_landmarks or len(detection_result.hand_landmarks) < 2:
            return False
        
        h1_index = detection_result.hand_landmarks[0][8]
        h2_index = detection_result.hand_landmarks[1][8]
        
        dist = np.sqrt((h1_index.x - h2_index.x)**2 + (h1_index.y - h2_index.y)**2)
        
        # 디버깅용 거리 표시
        cv2.putText(frame, f"Hand Distance: {dist:.3f}", (10, 50), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        
        return dist < 0.12 # 인식을 더 쉽게 0.12로 조정

    def update_frame(self):
        ret, frame = self.cap.read()
        if ret:
            frame = cv2.flip(frame, 1)
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
            
            # 1. 인물 추출 (Segmentation)
            segmentation_result = self.segmenter.segment(mp_image)
            if segmentation_result.confidence_masks:
                prob_mask = segmentation_result.confidence_masks[0].numpy_view()
                current_mask = (prob_mask > 0.5).astype(np.uint8) * 255
            elif segmentation_result.category_mask:
                cat_mask = segmentation_result.category_mask.numpy_view()
                current_mask = (cat_mask > 0).astype(np.uint8) * 255
            else:
                current_mask = np.zeros((frame.shape[0], frame.shape[1]), dtype=np.uint8)
            
            # 2. 손동작 인식
            hand_result = self.hand_detector.detect(mp_image)
            
            # 3. 술법 감지 (자동 생성)
            if self.check_hand_sign(hand_result, frame):
                if time.time() - self.last_clone_time > 1.5:
                    self.create_clone(frame, current_mask)

            # 결과물 합성 - 모든 분신이 실시간으로 따라함
            output_frame = frame.copy()
            
            # 분신 배치 오프셋 (왼쪽, 오른쪽 번갈아가며)
            offsets = [-250, 250, -500, 500, -750, 750, -1000, 1000]
            
            # 현재 활성화된 분신 수만큼 실시간으로 그려줌
            for i in range(len(self.clones)):
                offset = offsets[i]
                
                # 현재 인물을 오프셋만큼 이동
                shifted_frame = self.shift_image(frame, offset)
                shifted_mask = self.shift_image(current_mask, offset)
                
                # 3채널 마스크화
                shifted_mask_3ch = cv2.merge([shifted_mask, shifted_mask, shifted_mask])
                
                # 배경 위에 합성
                output_frame = np.where(shifted_mask_3ch == 255, shifted_frame, output_frame)

            # 4. 랜드마크 그리기 (최상단)
            if hand_result.hand_landmarks:
                for landmarks in hand_result.hand_landmarks:
                    self.draw_landmarks_manual(output_frame, landmarks)

            # 5. 시각 효과
            if time.time() - self.last_clone_time < 1.0:
                cv2.putText(output_frame, "SHADOW CLONE SYNC!", (50, 100), 
                            cv2.FONT_HERSHEY_TRIPLEX, 1.2, (255, 255, 255), 2)
            
            cv2.putText(output_frame, f"Active Clones: {len(self.clones)}", (frame.shape[1]-250, 50), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

            # UI 표시
            display_frame = cv2.cvtColor(output_frame, cv2.COLOR_BGR2RGB)
            w = self.video_label.winfo_width()
            h = self.video_label.winfo_height()
            if w < 100: w = 640
            if h < 100: h = 480
            
            img = Image.fromarray(display_frame)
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
    app = ShadowCloneApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
