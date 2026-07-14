import cv2
from ultralytics import YOLO
import numpy as np
import math

def show_camera_live_with_yolo(index=0, model_path="model/yolo/best.pt"):
    """
    실시간 카메라 영상에 YOLOv8 모델을 적용하여 객체를 감지하고,
    감지된 두 객체 사이의 각도를 계산하여 화면에 표시합니다.
    """
    
    try:
        # 1. 학습된 모델 불러오기
        model = YOLO(model_path)
        print(f"✅ 성공: YOLO 모델 '{model_path}' 로드 완료.")
    except Exception as e:
        print(f"❌ 실패: YOLO 모델 로드 오류 - {e}")
        return

    print(f"📷 Camera index {index} 연결 시도 중...")
    
    # 2. 카메라 연결
    # 리눅스 환경의 경우 cv2.CAP_V4L2 백엔드를 명시하면 안정적일 수 있습니다.
    # 에러 발생 시, cv2.CAP_V4L2를 지우고 cap = cv2.VideoCapture(index)로 시도해보세요.
    cap = cv2.VideoCapture(index, cv2.CAP_V4L2)
    
    # 해상도 설정 (선택사항, 모델 입력 크기와 일치시키는 것이 좋을 수 있습니다)
    # cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    # cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
    
    if not cap.isOpened():
        print(f"❌ 실패: 카메라 {index}번을 열 수 없습니다.")
        return
    
    print(f"✅ 성공: 카메라 {index}번 작동 중!")
    print(f"ℹ️  종료하려면 화면을 클릭하고 'q' 키를 누르세요.")

    while True:
        # 3. 프레임 읽기
        ret, frame = cap.read()
        
        if not ret:
            print("❌ 오류: 프레임을 읽을 수 없습니다. (연결 끊김?)")
            break
        
        # 4. YOLOv8 추론 (객체 감지)
        # stream=True 를 사용하면 메모리 효율성이 높아집니다.
        results = model(frame, conf=0.50, verbose=False, stream=True)
        
        # 감지된 결과를 현재 프레임에 그립니다.
        processed_frame = frame
        
        for result in results:
            # result.plot()을 사용하여 바운딩 박스와 레이블을 프레임에 그립니다.
            # 이 부분이 result.boxes.xywhn.cpu().numpy() 등을 처리하기 전에
            # 먼저 실행되어야 프레임에 시각화됩니다.
            processed_frame = result.plot() 
            
            # 정규화된 좌표 데이터 가져오기 (x_center, y_center, w, h)
            # data: numpy.ndarray, shape=(num_detections, 4)
            data = result.boxes.xywhn.cpu().numpy()
            num_detections = len(data)
            
            # 5. 두 객체 감지 시 각도 계산 및 표시
            if num_detections == 2:
                # 좌표를 (x_center, y_center)로 사용
                x1, y1 = data[0][0], data[0][1]
                x2, y2 = data[1][0], data[1][1]
                
                dy = y2 - y1
                dx = x2 - x1
                
                if dy != 0:
                    angle_rad = np.arctan(dx / dy)
                else:
                    angle_rad = np.pi / 2 if dx >= 0 else -np.pi / 2

                angle_deg = angle_rad * 180.0 / np.pi
                
                text = f"Angle: {angle_deg:.2f} deg ({angle_rad:.2f} rad)"
                
                cv2.putText(
                    processed_frame, 
                    text, 
                    (20, 50), # 표시 위치 (x, y)
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    1, # 글꼴 크기
                    (0, 255, 0), # 색상 (BGR: 녹색)
                    2 # 두께
                )
            
            # 그 외 감지 개수일 경우 메시지 표시
            elif num_detections != 0:
                text = f"Detected: {num_detections} objects (Need 2 for angle)"
                cv2.putText(
                    processed_frame, 
                    text, 
                    (20, 50), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    1, 
                    (0, 0, 255), # 색상 (BGR: 빨간색)
                    2
                )
        
        # 6. 화면에 표시
        cv2.imshow(f'Camera {index} Live View with YOLO', processed_frame)
        
        # 7. 키 입력 대기 (1ms). 'q'를 누르면 루프 탈출
        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("종료 요청됨.")
            break
    
    # 8. 자원 해제
    cap.release()
    cv2.destroyAllWindows()

# 실행
if __name__ == "__main__":
    # 모델 경로와 카메라 인덱스를 프로젝트에 맞게 수정하세요.
    # model_path는 'weight/best.pt'나 'model/yolo/best.pt' 등으로 수정 필요
    YOLO_MODEL_PATH = "model/yolo/best.pt" 
    CAMERA_INDEX = 0 # 보통 내장 카메라는 0, 외부 카메라는 1, 2...
    
    show_camera_live_with_yolo(index=CAMERA_INDEX, model_path=YOLO_MODEL_PATH)


# # 1. YOLO 추론 (verbose=False로 콘솔 출력 최소화)
#                 results = self.model(frame, verbose=False, stream=False)
                
#                 # 2. 결과 처리 및 각도 계산
#                 for r in results:
#                     detected_points = {'red_tape': [], 'yellow_tape': []}
#                     frame_to_display = r.plot() # Bounding box가 그려진 프레임

#                     # 클래스별 중심 좌표 수집
#                     for box in r.boxes:
#                         x1, y1, x2, y2 = box.xyxy.cpu().numpy()[0].astype(int)
#                         cx = (x1 + x2) // 2
#                         cy = (y1 + y2) // 2
#                         class_id = int(box.cls.cpu().numpy()[0])
                        
#                         if class_id in self.model.names:
#                             class_name = self.model.names[class_id]
#                             if class_name in detected_points:
#                                 detected_points[class_name].append((cx, cy))
                    
#                     # 3. 각도 계산 (빨간색, 노란색 테이프가 모두 감지되었을 때)
#                     if detected_points['red_tape'] and detected_points['yellow_tape']:
#                         p_red = detected_points['red_tape'][0]
#                         p_yellow = detected_points['yellow_tape'][0]

#                         dx = p_yellow[0] - p_red[0]
#                         dy = p_yellow[1] - p_red[1]
                        
#                         angle_rad = math.atan2(dy, dx)
                        
#                         # [핵심] inference.py의 각도 공식 적용
#                         current_angle = -math.degrees(angle_rad) - 90
                        
#                         # 디버깅용: 계산된 각도를 화면에 표시 (선택사항)
#                         mid_point = ((p_red[0] + p_yellow[0]) // 2, (p_red[1] + p_yellow[1]) // 2)
#                         angle_text = f"Angle: {current_angle:.1f} deg"
#                         cv2.putText(frame_to_display, angle_text, (mid_point[0], mid_point[1] - 10), 
#                                     cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2)