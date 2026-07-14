import sys
import os
import time
import json
import queue
import csv
import threading
import numpy as np
import pandas as pd
import cv2
import math # [추가] 각도 계산을 위한 math 모듈
from ultralytics import YOLO # [추가] YOLO 모델 로드를 위한 ultralytics

from widget.pyqt_importer import *

import matplotlib
matplotlib.use("Qt5Agg")
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.lines as mlines

from widget import LoginWidget, TagEditorWidget, CameraWindow

from agent import AgentController

from mdp import STATES, ACTIONS

class CameraWorker(QThread):
    frame_signal = pyqtSignal(object)
    
    def __init__(self):
        super().__init__()
        self.running = False
        # [수정] 최신 각도 데이터 저장소 초기화
        self.latest_data = {'grab_angle': 0.0} 
        self.lock = threading.Lock()
        
        # [YOLO Model Loading]
        self.model = None
        try:
            # inference.py에서 사용한 경로를 그대로 사용합니다. (로컬 폴더 구조에 맞게)
            model_path = os.path.join(os.getcwd(),'model' ,'yolo', 'best.pt')
            self.model = YOLO(model_path)
            print("[CameraWorker] YOLO 모델 로드 성공.")
        except Exception as e:
            print(f"[CameraWorker] ❌ WARNING: YOLO 모델 로드 실패: {e}")
            self.model = None

    def run(self):
        self.running = True
        print("[Camera] 워커 시작됨. 카메라 연결 시도...")
        
        if not self.model:
            print("[Camera] 모델 로드 실패로 인해 워커를 시작할 수 없습니다.")
            return

        cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
        
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        if not cap.isOpened():
            print("❌ [Camera] 1번 카메라를 열 수 없습니다.")
            self.running = False
            return

        print("✅ [Camera] 연결 성공! 영상 송출 및 추론 시작.")
        
        while self.running:
            ret, frame = cap.read()
            current_angle = 0.0 # 기본 각도 0.0으로 초기화
            
            if ret:
                results = self.model(frame, conf=0.50, verbose=False, stream=True)
                processed_frame = frame

                for result in results:
                    processed_frame = result.plot() 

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
                        current_angle = angle_deg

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
                   
                # 4. 최신 데이터(각도) 업데이트 (Thread-Safe)
                with self.lock:
                    self.latest_data['grab_angle'] = current_angle
                
                # 5. UI 전송 (YOLO 결과 프레임 사용)
                rgb_image = cv2.cvtColor(processed_frame, cv2.COLOR_BGR2RGB)
                self.frame_signal.emit(rgb_image)
            
            else:
                print("⚠️ [Camera] 프레임 읽기 실패 (ret=False)")
                time.sleep(0.1)

            time.sleep(0.03)

        cap.release()
        print("[Camera] 카메라 연결 해제 및 워커 종료")

    def get_latest_data(self):
        with self.lock:
            return self.latest_data.copy()
  
    def stop(self):
        self.running = False
        # QThread가 run() 루프를 안전하게 빠져나올 때까지 대기
        self.wait()


class DataProcessingWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, mode, input_path):
        super().__init__()
        self.mode = mode  # "PROCESS" or "AUGMENT"
        self.input_path = input_path 

    def run(self):
        if self.mode == "PROCESS":
            self.process_data()
        elif self.mode == "AUGMENT":
            self.augment_data()
        self.finished_signal.emit()

    def process_data(self):
        self.log_signal.emit(f"데이터 전처리 시작... (파일 {len(self.input_path)}개)")
        try:
            if not self.input_path:
                self.log_signal.emit("선택된 파일이 없습니다.")
                return
            
            df_list = [pd.read_csv(f) for f in self.input_path]
            df = pd.concat(df_list, ignore_index=True).sort_values('timestamp').reset_index(drop=True)
            
            # trolley dir
            # TODO : CHECK DIR
            dir_sign = np.where(df['plc_trolley_dir'] == 2, -1, 
                           np.where(df['plc_trolley_dir'] == 1, 1, 0))
            # dir_sign = np.where(df['plc_trolley_dir'] == 2, 1, -1)    

        
            # 4) Target Speed 계산 (조이스틱 1의 자리 * 13 * 부호)
            raw_speed = df['joistick_trolley'] % 10
            df['target_trolley_speed'] = (raw_speed * 48.75) * dir_sign
                
                # 5) 실제 속도(State)에도 동일한 부호 적용
            if 'plc_trolley_speed' in df.columns:
                df['plc_trolley_speed'] = df['plc_trolley_speed'].abs() * dir_sign

            # =================================================================
            # 2. Hoist 처리 (조이스틱 기준)
            # =================================================================
            if 'joistick_hoist' in df.columns:
                # 1) 방향 결정
                joy_dir = (df['joistick_hoist'] // 10).astype(int)
                
                # 2) PLC 방향 덮어쓰기
                df['plc_hoist_dir'] = joy_dir
                
                # 3) 부호 결정
                dir_sign = np.where(joy_dir == 2, -1, np.where(joy_dir == 1, 1, 0))
                
                # 4) Target Speed 계산
                raw_speed = df['joistick_hoist'] % 10
                df['target_hoist_speed'] = (raw_speed * 9.8) * dir_sign
                
                # 5) 실제 속도(State) 부호 적용
                if 'plc_hoist_speed' in df.columns:
                    df['plc_hoist_speed'] = df['plc_hoist_speed'].abs() * dir_sign

            # =================================================================
            # 3. 데이터셋 포맷팅
            # =================================================================
            
            df['episode_id'] = (df['timestamp'].diff() > 1.0).cumsum()
            
            cols = ['plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
                    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
                    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed', "grab_angle"] 
            
            for c in cols: 
                if c in df.columns:
                    df[f'next_{c}'] = df[c].shift(-1)
            
            if 'episode_id' in df.columns:
                df['done'] = (df['episode_id'] != df['episode_id'].shift(-1)).astype(int)
            else:
                df['done'] = 0
                
            df = df.dropna()
            
            data_dir = "data"
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)

            current_time = time.strftime("%Y%m%d_%H%M%S") 
            output_name = os.path.join(data_dir, f"offline_rl_dataset_{current_time}.pkl")
            
            df.to_pickle(output_name)
            self.log_signal.emit(f"전처리 완료: {output_name} 저장됨. (총 데이터: {len(df)}개)")
            
        except Exception as e:
            self.log_signal.emit(f"전처리 실패: {e}")
            import traceback
            traceback.print_exc()

    def augment_data(self):
        self.log_signal.emit(f"데이터 증강 시작: {self.input_path}")
        try:
            df = pd.read_pickle(self.input_path)
            states = ['plc_trolley_pos', 'plc_hoist_pos', 'plc_trolley_speed', 'plc_hoist_speed','grab_angle']
            
            dfs = [df]
            for _ in range(5): # 5배 증강
                temp = df.copy()
                for col in states:
                    if col in temp.columns:
                        noise = np.random.normal(0, temp[col].std() * 0.05, size=len(temp))
                        temp[col] += noise
                dfs.append(temp)
            
            final_df = pd.concat(dfs).sample(frac=1).reset_index(drop=True)
            
            data_dir = "data"
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)

            current_time = time.strftime("%Y%m%d_%H%M%S")
            output_name = os.path.join(data_dir, f"offline_rl_dataset_augmented_{current_time}.pkl")
            final_df.to_pickle(output_name)
            self.log_signal.emit(f"증강 완료: {len(final_df)}개 데이터 -> {output_name}")
        except Exception as e:
            self.log_signal.emit(f"증강 실패: {e}")

class DataMergeWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, file_list, output_path):
        super().__init__()
        self.file_list = file_list
        self.output_path = output_path

    def run(self):
        self.log_signal.emit(f"데이터 병합 시작 ({len(self.file_list)}개 파일)...")
        try:
            if not self.file_list:
                self.log_signal.emit("선택된 파일이 없습니다.")
                return

            dfs = []
            for f in self.file_list:
                try:
                    df = pd.read_pickle(f)
                    dfs.append(df)
                except Exception as e:
                    self.log_signal.emit(f"파일 로드 실패 ({os.path.basename(f)}): {e}")
            
            if not dfs:
                self.log_signal.emit("병합할 유효한 데이터가 없습니다.")
                return

            merged_df = pd.concat(dfs, ignore_index=True)
            
            # 셔플 (학습용)
            merged_df = merged_df.sample(frac=1).reset_index(drop=True)
            
            merged_df.to_pickle(self.output_path)
            self.log_signal.emit(f"병합 완료! 총 {len(merged_df)}개 데이터 -> {self.output_path}")
            
        except Exception as e:
            self.log_signal.emit(f"병합 중 오류 발생: {e}")
        
        self.finished_signal.emit()

class TrainingWorker(QThread):
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, model_type, data_path, model_name):
        super().__init__()
        self.model_type = model_type
        self.data_path = data_path   
        self.model_name = model_name 

    def run(self):
        self.log_signal.emit(f"학습 시작 ({self.model_type})...")
        self.log_signal.emit(f"데이터: {os.path.basename(self.data_path)}")
        
        import joblib
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.neural_network import MLPRegressor
        from sklearn.preprocessing import StandardScaler
        from sklearn.model_selection import train_test_split
        from sklearn.metrics import mean_squared_error

        try:
            df = pd.read_pickle(self.data_path)
            
            states = STATES
            actions = ACTIONS
            
            for col in states + actions:
                if col not in df.columns:
                    self.log_signal.emit(f"오류: 데이터셋에 '{col}' 컬럼이 없습니다.")
                    self.finished_signal.emit()
                    return

            X = df[states]
            y = df[actions]
            
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
            
            X_train, X_test, y_train, y_test = train_test_split(X_scaled, y, test_size=0.2)
            
            self.log_signal.emit(f"Train data : {len(X_train),} Test data : {len(X_test)}")

            model = None
            if self.model_type == "random_forest":
                model = RandomForestRegressor(n_estimators=50, n_jobs=-1, max_depth=10)
            else:
                model = MLPRegressor(hidden_layer_sizes=(64, 32), max_iter=500)
            
            model.fit(X_train, y_train)
            
            y_pred = model.predict(X_test)
            mse = mean_squared_error(y_test, y_pred)
            self.log_signal.emit(f"학습 완료. MSE: {mse:.4f}")
            
            os.makedirs("model", exist_ok=True)
            
            model_path = f"model/bc_model_{self.model_name}.joblib"
            joblib.dump(model, model_path)
            
            scaler_path = f"model/scaler_{self.model_name}.joblib"
            joblib.dump(scaler, scaler_path)
            
            self.log_signal.emit(f"저장 완료:\n - {model_path}\n - {scaler_path}")
            
        except Exception as e:
            self.log_signal.emit(f"학습 오류: {e}")
            import traceback
            traceback.print_exc()
        
        self.finished_signal.emit()

class LivePlotWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Real-time Status Monitor")
        self.resize(800, 800)
        
        # 레이아웃 설정
        layout = QVBoxLayout()
        self.canvas = FigureCanvas(Figure(figsize=(8, 8)))
        layout.addWidget(self.canvas)
        self.setLayout(layout)
        
        # 데이터 버퍼 초기화 (창이 열린 시점부터 저장)
        self.start_time = time.time()
        self.data = {
            'time': [],
            'trolley_pos': [], 'hoist_pos': [],
            'trolley_spd': [], 'hoist_spd': [],
            'trolley_tgt': [], 'hoist_tgt': [],
            'grab_angle': []
        }
        
        # 그래프 초기화
        self.init_charts()

    def init_charts(self):
        self.ax1, self.ax2, self.ax3 = self.canvas.figure.subplots(3, 1, sharex=True)
        self.canvas.figure.subplots_adjust(hspace=0.3)
        
        # 1. Position
        self.ax1.set_title("Position (Trolley/Hoist)")
        self.line_t_pos, = self.ax1.plot([], [], label='Trolley Pos', color='blue')
        self.line_h_pos, = self.ax1.plot([], [], label='Hoist Pos', color='orange')
        self.ax1.legend(loc='upper right')
        self.ax1.grid(True)

        # 2. Speed
        self.ax2.set_title("Speed (Actual vs Target)")
        self.line_t_spd, = self.ax2.plot([], [], label='Trolley Spd', color='blue', alpha=0.6)
        self.line_t_tgt, = self.ax2.plot([], [], label='Trolley Tgt', color='blue', linestyle='--')
        self.line_h_spd, = self.ax2.plot([], [], label='Hoist Spd', color='orange', alpha=0.6)
        self.line_h_tgt, = self.ax2.plot([], [], label='Hoist Tgt', color='orange', linestyle='--')
        self.ax2.legend(loc='upper right', ncol=2)
        self.ax2.grid(True)

        # 3. Angle
        self.ax3.set_title("Grab Angle (Deg)")
        self.line_angle, = self.ax3.plot([], [], label='Angle', color='green')
        self.ax3.legend(loc='upper right')
        self.ax3.grid(True)
        self.ax3.set_xlabel("Time (sec)")

    def update_data(self, packet):
        # MainHMI에서 받은 1개의 데이터 패킷을 추가
        t = time.time() - self.start_time
        self.data['time'].append(t)
        
        self.data['trolley_pos'].append(packet['trolley_pos'])
        self.data['hoist_pos'].append(packet['hoist_pos'])
        self.data['trolley_spd'].append(packet['trolley_spd'])
        self.data['hoist_spd'].append(packet['hoist_spd'])
        self.data['trolley_tgt'].append(packet['trolley_tgt'])
        self.data['hoist_tgt'].append(packet['hoist_tgt'])
        self.data['grab_angle'].append(packet['grab_angle'])

        # 성능을 위해 데이터가 너무 많으면 앞부분 삭제 (옵션: 1000개 유지)
        if len(self.data['time']) > 1000:
            for key in self.data:
                self.data[key].pop(0)

        # 그래프 그리기 (Set Data 방식이 빠름)
        x = self.data['time']
        
        self.line_t_pos.set_data(x, self.data['trolley_pos'])
        self.line_h_pos.set_data(x, self.data['hoist_pos'])
        self.ax1.relim(); self.ax1.autoscale_view()

        self.line_t_spd.set_data(x, self.data['trolley_spd'])
        self.line_t_tgt.set_data(x, self.data['trolley_tgt'])
        self.line_h_spd.set_data(x, self.data['hoist_spd'])
        self.line_h_tgt.set_data(x, self.data['hoist_tgt'])
        self.ax2.relim(); self.ax2.autoscale_view()

        self.line_angle.set_data(x, self.data['grab_angle'])
        self.ax3.relim(); self.ax3.autoscale_view()

        self.canvas.draw()

class MainHMI(QWidget):
    def __init__(self, agent_controller):
        super().__init__()
        
        self.cam_worker = CameraWorker()
        self.cam_window = CameraWindow()
        self.agent = agent_controller
        self.queue = self.agent.ui_queue

        self.timer = QTimer()
        self.timer.timeout.connect(self.poll_queue)
        self.timer.start(100)
        
        self.live_plot_window = None
        self.plot_data = {}
        self.init_plot_data()

        self.agent_running = False 

        self.init_ui()
        
        self.plot_timer = QTimer()
        self.plot_timer.timeout.connect(self.update_plots)
        self.plot_timer.start(250)

    def init_plot_data(self):
        self.plot_start_time = time.time()
        keys = ['time', 'trolleyPos', 'trolleySpeed', 'hoistPos', 'hoistSpeed', 
                'trolleySpeed_target', 'hoistSpeed_target' ,'grab_angle']
        from collections import deque 
        for k in keys:
            self.plot_data[k] = deque(maxlen=100)

    def init_ui(self):
        layout = QVBoxLayout()
        
        top_bar = QHBoxLayout()
        
        # 1. 수신 상태 (RX)
        self.lbl_rx = QLabel("● RX(수신): 끊어짐")
        self.lbl_rx.setStyleSheet("color: red; font-weight: bold; font-size: 12pt; margin-right: 20px;")
        
        # 2. 송신 상태 (TX)
        self.lbl_tx = QLabel("● TX(송신): 끊어짐")
        self.lbl_tx.setStyleSheet("color: red; font-weight: bold; font-size: 12pt;")
        
        top_bar.addWidget(self.lbl_rx)
        top_bar.addWidget(self.lbl_tx)
        top_bar.addStretch() 
        
        layout.addLayout(top_bar) 
        # ----------------------------------------------------

        self.tabs = QTabWidget()
        
        self.create_tab1_data()
        self.create_tab2_manual()
        self.create_tab3_train()
        self.create_tab4_auto()
        
        self.tabs.addTab(self.tab1, "1. 데이터 관리")
        self.tabs.addTab(self.tab2, "2. 수동 제어")
        self.tabs.addTab(self.tab3, "3. 모델 학습")
        self.tabs.addTab(self.tab4, "4. 자동 제어")
        
        layout.addWidget(self.tabs)
        self.setLayout(layout)

        self.init_watchdog()

    def init_watchdog(self):
        self.timer_rx = QTimer()
        self.timer_rx.setInterval(1000)
        self.timer_rx.timeout.connect(lambda: self.set_rx_status(False))
        self.timer_rx.start()

        self.timer_tx = QTimer()
        self.timer_tx.setInterval(1000)
        self.timer_tx.timeout.connect(lambda: self.set_tx_status(False))
        self.timer_tx.start()

    def set_rx_status(self, is_connected):
        if is_connected:
            self.lbl_rx.setText("● RX(수신): 정상")
            self.lbl_rx.setStyleSheet("color: green; font-weight: bold; font-size: 12pt; margin-right: 20px;")
            self.timer_rx.start(1000) # 타이머 리셋
        else:
            self.lbl_rx.setText("● RX(수신): 끊어짐")
            self.lbl_rx.setStyleSheet("color: red; font-weight: bold; font-size: 12pt; margin-right: 20px;")

    def set_tx_status(self, is_connected):
        if is_connected:
            self.lbl_tx.setText("● TX(송신): 정상")
            self.lbl_tx.setStyleSheet("color: green; font-weight: bold; font-size: 12pt;")
            self.timer_tx.start(1000) # 타이머 리셋
        else:
            self.lbl_tx.setText("● TX(송신): 끊어짐")
            self.lbl_tx.setStyleSheet("color: red; font-weight: bold; font-size: 12pt;")

    def poll_queue(self):
        while not self.queue.empty():
            msg = self.queue.get()
            self.handle_queue_msg(msg) # 메시지 처리 위임

    def handle_queue_msg(self, msg):
        mtype = msg.get("type")
        
        if mtype == "log":
            self.log_all(msg["data"])
        
        elif mtype == "comm_success":
            self.set_tx_status(True)
            
        elif mtype == "plc_status":
            self.set_rx_status(True)
            self.update_status_ui(msg["data"])
            self.add_plot_data(msg["data"], None)

        elif mtype == "ai_tick":
            self.set_tx_status(True)

            self.update_status_ui(msg["state"]) 
            self.add_plot_data(msg["state"], msg["command"])

    def log_all(self, msg):
        timestamp = time.strftime("%H:%M:%S")
        full_msg = f"[{timestamp}] {msg}"
        self.txt_log_t1.append(full_msg)
        self.txt_log_t2.append(full_msg)
        self.txt_log_t3.append(full_msg)
        self.txt_log_t4.append(full_msg)

    def update_status_ui(self, data):
        txt = ""
        for k, v in data.items():
            txt += f"{k}: {v:.2f}\n" if isinstance(v, float) else f"{k}: {v}\n"
        
        if hasattr(self, 'lbl_status_t2'):
            self.lbl_status_t2.setText(txt)
        if hasattr(self, 'lbl_status_t4'):
            self.lbl_status_t4.setText(txt)


# --- Tab 1: Data Collection (버튼 방식 수정) ---
    def create_tab1_data(self):
        self.tab1 = QWidget()
        layout = QVBoxLayout()
        
        # 1. 데이터 수집 (기존 동일)
        grp_col = QGroupBox("데이터 수집")
        l_col = QHBoxLayout()
        
        self.line_file = QLineEdit("plc_status_data.csv")
        
        self.btn_cam_on = QPushButton("카메라 켜기 (새창)")
        self.btn_cam_off = QPushButton("카메라 끄기")
        self.btn_cam_off.setEnabled(False)
        
        self.btn_start_col = QPushButton("수집 시작")
        self.btn_stop_col = QPushButton("수집 중지")
        self.btn_stop_col.setEnabled(False)
        
        self.btn_cam_on.clicked.connect(self.on_cam_start_clicked)
        self.btn_cam_off.clicked.connect(self.on_cam_stop_clicked)
        self.btn_start_col.clicked.connect(self.start_collection)
        self.btn_stop_col.clicked.connect(self.stop_collection)
        self.col_thread = None
        

        l_col.addWidget(QLabel("파일명:"))
        l_col.addWidget(self.line_file)
        l_col.addWidget(self.btn_cam_on)
        l_col.addWidget(self.btn_cam_off)
        l_col.addWidget(self.btn_start_col)
        l_col.addWidget(self.btn_stop_col)
  
        grp_col.setLayout(l_col)
        
        # [수정] 2. 카메라 라벨 제거, 그래프만 크게 표시
        self.fig_t1 = Figure(figsize=(5, 4), dpi=100)
        self.canvas_t1 = FigureCanvas(self.fig_t1)
        
        # 3. 전처리 메뉴 (기존 동일)
        grp_proc = QGroupBox("데이터 처리")
        l_proc = QHBoxLayout()
        btn_proc = QPushButton("1. 전처리")
        btn_aug = QPushButton("2. 증강")
        btn_plot = QPushButton("3. 시각화")
        l_proc.addWidget(btn_proc); l_proc.addWidget(btn_aug); l_proc.addWidget(btn_plot)
        grp_proc.setLayout(l_proc)
        
        btn_proc.clicked.connect(self.run_preprocess_dialog)
        btn_aug.clicked.connect(self.run_augment_dialog)
        btn_plot.clicked.connect(self.run_plot_dialog)

        # 4. 로그창
        self.txt_log_t1 = QTextEdit()
        self.txt_log_t1.setReadOnly(True)
        self.txt_log_t1.setMaximumHeight(100)
        
        layout.addWidget(grp_col)
        layout.addWidget(self.canvas_t1, 1) # 그래프 영역 확대
        layout.addWidget(grp_proc)
        layout.addWidget(self.txt_log_t1)
        
        self.tab1.setLayout(layout)
    def on_cam_start_clicked(self):
        if self.cam_worker.isRunning():
            # 이미 실행 중이면 창만 다시 띄움
            self.cam_window.show()
            self.cam_window.activateWindow()
            return
            
        self.log_all("카메라 켜기 요청...")
        
        # 시그널 연결
        try: self.cam_worker.frame_signal.disconnect()
        except: pass
        self.cam_worker.frame_signal.connect(self.update_camera_view)
        
        self.cam_worker.start()
        self.agent.set_camera_source(self.cam_worker)
        
        # [수정] 팝업 창 띄우기
        self.cam_window.show()
        
        self.btn_cam_on.setEnabled(False)
        self.btn_cam_off.setEnabled(True)

    def on_cam_stop_clicked(self):
        self.log_all("카메라 끄기 요청...")
        
        if self.cam_worker.isRunning():
            self.cam_worker.stop()
            
        try: self.cam_worker.frame_signal.disconnect()
        except: pass
        
        self.agent.set_camera_source(None)
        
        # [수정] 팝업 창 숨기기
        self.cam_window.hide()
        
        self.btn_cam_on.setEnabled(True)
        self.btn_cam_off.setEnabled(False)
         
    def run_preprocess_dialog(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "전처리할 CSV 파일 선택", "", "CSV Files (*.csv);;All Files (*)"
        )
        if files:
            self.log_all(f"전처리 대상: {len(files)}개 파일 선택됨")
            self.proc_thread = DataProcessingWorker("PROCESS", files)
            self.proc_thread.log_signal.connect(self.log_all)
            self.proc_thread.start()

    def run_augment_dialog(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "증강할 데이터셋(PKL) 선택", "", "Pickle Files (*.pkl);;All Files (*)"
        )
        if file:
            self.log_all(f"증강 대상: {os.path.basename(file)}")
            self.proc_thread = DataProcessingWorker("AUGMENT", file)
            self.proc_thread.log_signal.connect(self.log_all)
            self.proc_thread.start()

    def run_plot_dialog(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "시각화할 데이터셋(PKL) 선택", "", "Pickle Files (*.pkl);;All Files (*)"
        )
        if file:
            self.plot_dataset_file(file)

    def plot_dataset_file(self, filepath):
        try:
            self.log_all(f"시각화 로드 중: {filepath}")
            df = pd.read_pickle(filepath)
            
            self.fig_t1.clear()
            
            axes = self.fig_t1.subplots(5, 1, sharex=True)
            
            # --- 컬럼 그룹 정의 ---
            POS_COLS = ['plc_trolley_pos', 'plc_hoist_pos']
            SPEED_COLS = ['plc_trolley_speed', 'plc_hoist_speed']
            DIR_COLS = ['plc_trolley_dir', 'plc_hoist_dir']
            ANGLE_COS = ['grab_angle']
            ACTIONS = ['target_trolley_speed', 'target_hoist_speed']
            
            # 1. Positions (위치)
            for col in POS_COLS:
                if col in df.columns: axes[0].plot(df[col], label=col)
            axes[0].set_title("Positions")
            axes[0].legend(loc='upper right', fontsize='small')
            axes[0].grid(True, linestyle='--', alpha=0.5)
            
            # 2. Speeds (속도)
            for col in SPEED_COLS:
                if col in df.columns: axes[1].plot(df[col], label=col)
            axes[1].set_title("Speeds")
            axes[1].legend(loc='upper right', fontsize='small')
            axes[1].grid(True, linestyle='--', alpha=0.5)
            
            # 3. Directions (방향 - 계단식 그래프)
            for col in DIR_COLS:
                if col in df.columns: axes[2].plot(df[col], label=col, drawstyle='steps-post')
            axes[2].set_title("Directions")
            axes[2].set_ylabel("0/1/2")
            axes[2].legend(loc='upper right', fontsize='small')
            axes[2].grid(True, linestyle='--', alpha=0.5)

            for col in ANGLE_COS:
                if col in df.columns: axes[3].plot(df[col], label=col, drawstyle='steps-post')
            axes[3].set_title("Grap Angle")
            axes[3].legend(loc='upper right', fontsize='small')
            axes[3].grid(True, linestyle='--', alpha=0.5)

            
            # 4. Actions (AI/사람의 조작값 - 계단식 그래프)
            for col in ACTIONS:
                if col in df.columns: axes[4].plot(df[col], label=col, drawstyle='steps-post')
            axes[4].set_title("Actions (Target Speed)")
            axes[4].legend(loc='upper right', fontsize='small')
            axes[4].grid(True, linestyle='--', alpha=0.5)
            
            # # 5. Reward (보상)
            # if 'reward' in df.columns:
            #     axes[4].plot(df['reward'], label='reward', color='green')
            # axes[4].set_title("Reward")
            # axes[4].legend(loc='upper right', fontsize='small')
            # axes[4].grid(True, linestyle='--', alpha=0.5)
            # axes[4].set_xlabel("Time Step")

            # --- 에피소드 경계선 (빨간 점선) ---
            if 'done' in df.columns:
                done_indices = df[df['done'] == 1].index
                for ax in axes:
                    for idx in done_indices:
                        ax.axvline(x=idx, color='red', linestyle='--', linewidth=0.8, alpha=0.5)
            
            self.fig_t1.tight_layout()
            self.canvas_t1.draw()
            self.log_all(f"시각화 완료 (데이터: {len(df)} 행)")
            
        except Exception as e:
            self.log_all(f"시각화 오류: {e}")
            import traceback
            traceback.print_exc()
    
    
    def start_collection(self):
        fn = self.line_file.text()
        if not fn:
            self.log_all("파일명 입력 필요")
            return
        
        # 수집 시작 (카메라는 이미 켜져 있으면 Agent가 알아서 가져감)
        self.agent.start_logging(fn)
        
        self.btn_start_col.setEnabled(False)
        self.btn_stop_col.setEnabled(True)
        
        # 수집 중에는 카메라 끄기 금지 (안전장치)
        self.btn_cam_off.setEnabled(False) 
        
        self.log_all(f"수집 시작: {fn}")

    def stop_collection(self):
        self.agent.stop_logging()
        
        self.btn_start_col.setEnabled(True)
        self.btn_stop_col.setEnabled(False)
        
        # 카메라가 켜져 있었다면 끄기 버튼 다시 활성화
        if self.cam_worker.isRunning():
            self.btn_cam_off.setEnabled(True)
            
        self.log_all("수집 종료.")

    def update_camera_view(self, rgb_image):
        try:
            h, w, ch = rgb_image.shape
            bytes_per_line = ch * w
            qt_image = QImage(rgb_image.data, w, h, bytes_per_line, QImage.Format_RGB888)
            
            # [수정] 팝업 창으로 이미지 전달
            if self.cam_window:
                self.cam_window.update_image(qt_image)
                
        except Exception as e:
            print(f"VIEW ERROR: {e}")
    
    def close_application(self):
        """프로그램 종료 시 호출되어 스레드들을 정리함"""
        print("시스템 종료 중...")
        
        
        if hasattr(self, 'cam_window'):
            self.cam_window.close()
        # 1. 카메라 워커 정지
        if hasattr(self, 'cam_worker') and self.cam_worker.isRunning():
            self.cam_worker.stop()
            
        # 2. 에이전트 정지
        if hasattr(self, 'agent'):
            self.agent.stop()
            
        # 3. 기타 타이머 정지
        self.timer.stop()
        if hasattr(self, 'plot_timer'):
            self.plot_timer.stop()

    def run_processing(self, mode):
        self.proc_thread = DataProcessingWorker(mode)
        self.proc_thread.log_signal.connect(self.log_all)
        self.proc_thread.start()

    def plot_dataset_popup(self):
        try:
            df = pd.read_pickle("offline_rl_dataset.pkl")
            self.fig_t1.clear()
            ax = self.fig_t1.add_subplot(111)
            cols = ['plc_trolley_pos', 'plc_hoist_pos']
            for col in cols:
                if col in df.columns:
                    df[col].plot(ax=ax, label=col)
            ax.set_title("Dataset Preview")
            ax.legend()
            self.canvas_t1.draw()
            self.log_all("데이터셋 시각화 완료.")
        except Exception as e:
            self.log_all(f"시각화 오류: {e}")

    def create_tab2_manual(self):
        self.tab2 = QWidget()
        layout = QHBoxLayout()
        
        frame_ctrl = QGroupBox("수동 제어")
        l_ctrl = QVBoxLayout()
        
        self.sliders = {}
        for name, limit in [('trolley', 195), ('hoist', 39)]:
            gb = QGroupBox(name.upper())
            l_gb = QGridLayout()
            slider = QSlider(Qt.Horizontal)
            slider.setRange(-limit, limit)
            slider.setValue(0)
            slider.setTickInterval(int(limit / 5)) # 눈금 추가
            slider.setTickPosition(QSlider.TicksBelow)
            lbl = QLabel("0")
            slider.valueChanged.connect(lambda val, l=lbl, n=name: self.manual_slider_changed(val, l, n))
            
            l_gb.addWidget(QLabel("BWD/DOWN"), 0, 0)
            l_gb.addWidget(slider, 0, 1)
            l_gb.addWidget(QLabel("FWD/UP"), 0, 2)
            l_gb.addWidget(lbl, 1, 1, alignment=Qt.AlignCenter)
            gb.setLayout(l_gb)
            l_ctrl.addWidget(gb)
            self.sliders[name] = slider

        btn_estop = QPushButton("긴급 정지 (STOP)")
        btn_estop.setStyleSheet("background-color: red; color: white; font-weight: bold; font-size: 20px; padding: 20px;")
        btn_estop.clicked.connect(self.emergency_stop)
        l_ctrl.addWidget(btn_estop)
        
        self.btn_manual_mode = QPushButton("수동 모드 활성화")
        self.btn_manual_mode.setCheckable(True)
        self.btn_manual_mode.clicked.connect(self.toggle_manual_mode)
        l_ctrl.addWidget(self.btn_manual_mode)
        frame_ctrl.setLayout(l_ctrl)
        
        frame_info = QGroupBox("상태 모니터링")
        l_info = QVBoxLayout()
        
        self.btn_open_plot_manual = QPushButton("📈 실시간 모니터링 (새창)")
        self.btn_open_plot_manual.clicked.connect(self.open_live_plot_window)
        l_info.addWidget(self.btn_open_plot_manual)
        
        self.lbl_status_t2 = QLabel("대기 중...")
        self.lbl_status_t2.setStyleSheet("font-family: monospace;")
        self.txt_log_t2 = QTextEdit()
        self.txt_log_t2.setReadOnly(True)
        
        l_info.addWidget(self.lbl_status_t2)
        l_info.addWidget(self.txt_log_t2)
        frame_info.setLayout(l_info)
        
        layout.addWidget(frame_ctrl, 1)
        layout.addWidget(frame_info, 1)
        self.tab2.setLayout(layout)

    def manual_slider_changed(self, val, label, name):
        label.setText(str(val))
        if self.agent.mode == "MANUAL":
            cmd = {
                f"{name}Dir": 2 if val < 0 else 1,
                f"{name}Speed": abs(val)
            }
            current = self.agent.manual_cmd_buffer.copy()
            current.update(cmd)
            self.agent.set_manual_command(current)

    def emergency_stop(self):
        self.log_all("!!! 긴급 정지 !!!")
        for s in self.sliders.values(): s.setValue(0)
        self.agent.set_manual_command({'trolleySpeed':0, 'hoistSpeed':0})

    def toggle_manual_mode(self):
        if self.btn_manual_mode.isChecked():
            self.btn_manual_mode.setText("수동 모드 ON (클릭하여 해제)")
            self.btn_manual_mode.setStyleSheet("background-color: green; color: white;")
            self.agent.set_mode("MANUAL")
        else:
            self.btn_manual_mode.setText("수동 모드 활성화")
            self.btn_manual_mode.setStyleSheet("")
            
            self.agent.set_mode("IDLE")

    def create_tab3_train(self):
        self.tab3 = QWidget()
        layout = QVBoxLayout()
        
        # 1. 데이터 병합 구역 (Data Merging)
        grp_merge = QGroupBox("1. 데이터 병합 (여러 PKL -> 하나로)")
        l_merge = QHBoxLayout()
        
        self.btn_select_merge = QPushButton("PKL 파일들 선택")
        self.lbl_merge_count = QLabel("선택됨: 0개")
        self.btn_run_merge = QPushButton("병합 및 저장")
        self.btn_run_merge.setEnabled(False)
        
        l_merge.addWidget(self.btn_select_merge)
        l_merge.addWidget(self.lbl_merge_count)
        l_merge.addWidget(self.btn_run_merge)
        grp_merge.setLayout(l_merge)
        
        self.btn_select_merge.clicked.connect(self.select_merge_files)
        self.btn_run_merge.clicked.connect(self.run_merge_process)
        self.merge_files = [] # 선택된 파일 리스트 저장용

        # 2. 모델 학습 구역 (Training)
        grp_train = QGroupBox("2. 모델 학습")
        l_train = QGridLayout()
        
        # 학습 데이터 선택
        self.line_train_data = QLineEdit()
        self.line_train_data.setPlaceholderText("학습에 사용할 통합 데이터(.pkl)를 선택하세요")
        self.line_train_data.setReadOnly(True)
        btn_browse_data = QPushButton("파일 찾기...")
        btn_browse_data.clicked.connect(self.select_train_data_file)
        
        # 모델 설정
        self.cmb_model = QComboBox()
        self.cmb_model.addItems(["random_forest", "mlp"])
        
        self.txt_model_name = QLineEdit()
        self.txt_model_name.setPlaceholderText("예: my_best_model (확장자 제외)")
        
        self.btn_train = QPushButton("모델 학습 시작")
        self.btn_train.clicked.connect(self.start_training)
        
        # 레이아웃 배치
        l_train.addWidget(QLabel("학습 데이터:"), 0, 0)
        l_train.addWidget(self.line_train_data, 0, 1)
        l_train.addWidget(btn_browse_data, 0, 2)
        
        l_train.addWidget(QLabel("알고리즘:"), 1, 0)
        l_train.addWidget(self.cmb_model, 1, 1, 1, 2)
        
        l_train.addWidget(QLabel("모델 이름:"), 2, 0)
        l_train.addWidget(self.txt_model_name, 2, 1, 1, 2)
        
        l_train.addWidget(self.btn_train, 3, 0, 1, 3)
        
        grp_train.setLayout(l_train)
        
        self.txt_log_t3 = QTextEdit()
        self.txt_log_t3.setReadOnly(True)
        
        layout.addWidget(grp_merge)
        layout.addWidget(grp_train)
        layout.addWidget(self.txt_log_t3)
        self.tab3.setLayout(layout)

    def select_merge_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "병합할 PKL 파일들 선택", "", "Pickle Files (*.pkl);;All Files (*)"
        )
        if files:
            self.merge_files = files
            self.lbl_merge_count.setText(f"선택됨: {len(files)}개")
            self.btn_run_merge.setEnabled(True)
            self.log_all(f"병합 대상 {len(files)}개 파일 선택됨.")

    def run_merge_process(self):
        if not self.merge_files: return

        save_path, _ = QFileDialog.getSaveFileName(
            self, "병합된 파일 저장", "merged_dataset.pkl", "Pickle Files (*.pkl)"
        )
        
        if save_path:
            self.btn_run_merge.setEnabled(False)
            self.merge_worker = DataMergeWorker(self.merge_files, save_path)
            self.merge_worker.log_signal.connect(self.log_all)
            self.merge_worker.finished_signal.connect(lambda: self.btn_run_merge.setEnabled(True))
            self.merge_worker.start()

    def select_train_data_file(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "학습 데이터 선택", "", "Pickle Files (*.pkl);;All Files (*)"
        )
        if file:
            self.line_train_data.setText(file)

    def start_training(self):
        data_path = self.line_train_data.text()
        model_name = self.txt_model_name.text()
        model_type = self.cmb_model.currentText()
        
        if not data_path:
            QMessageBox.warning(self, "경고", "학습할 데이터 파일을 선택해주세요.")
            return
        if not os.path.exists(data_path):
            QMessageBox.warning(self, "경고", "선택한 데이터 파일이 존재하지 않습니다.")
            return
        if not model_name:
            QMessageBox.warning(self, "경고", "저장할 모델 이름을 입력해주세요.")
            return
            
        self.btn_train.setEnabled(False)
        self.train_thread = TrainingWorker(model_type, data_path, model_name)
        self.train_thread.log_signal.connect(self.log_all)
        self.train_thread.finished_signal.connect(lambda: self.btn_train.setEnabled(True))
        self.train_thread.start()

    def create_tab4_auto(self):
        self.tab4 = QWidget()
        layout = QHBoxLayout()
        
        frame_set = QGroupBox("자동 제어 (AI)")
        l_set = QVBoxLayout()
        
        # 1. 모델 파일
        self.line_model_path = QLineEdit()
        self.line_model_path.setPlaceholderText("학습된 모델 파일 (.joblib) 경로")
        self.line_model_path.setReadOnly(True)
        btn_browse_model = QPushButton("모델 파일 찾기...")
        btn_browse_model.clicked.connect(self.select_model_file)
        
        # 2. 스케일러 파일
        self.line_scaler_path = QLineEdit()
        self.line_scaler_path.setPlaceholderText("스케일러 파일 (.joblib) 경로")
        self.line_scaler_path.setReadOnly(True)
        btn_browse_scaler = QPushButton("스케일러 파일 찾기...")
        btn_browse_scaler.clicked.connect(self.select_scaler_file)
        
        # 3. 모델 로드 버튼
        self.btn_load_model = QPushButton("모델 및 스케일러 로드")
        self.btn_load_model.clicked.connect(self.load_ai_model)
        
        self.btn_open_plot = QPushButton("📈 실시간 모니터링 (새창)")
        self.btn_open_plot.clicked.connect(self.open_live_plot_window)


        l_set.addWidget(self.btn_open_plot) # [추가] 레이아웃에 버튼 추가

        # 4. AI 제어 시작 버튼
        self.btn_auto_start = QPushButton("AI 제어 시작")
        self.btn_auto_start.setCheckable(True)
        self.btn_auto_start.clicked.connect(self.toggle_auto_mode)
        self.btn_auto_start.setEnabled(False)
        
        # UI 배치
        l_set.addWidget(QLabel("모델 파일:"))
        l_set.addWidget(self.line_model_path)
        l_set.addWidget(btn_browse_model)
        
        l_set.addWidget(QLabel("스케일러 파일:"))
        l_set.addWidget(self.line_scaler_path)
        l_set.addWidget(btn_browse_scaler)

        l_set.addWidget(self.btn_load_model)
        l_set.addStretch()
        l_set.addWidget(self.btn_auto_start)
        frame_set.setLayout(l_set)
        # ---------------------------------
        


        frame_mon = QGroupBox("실시간 모니터링")
        l_mon = QVBoxLayout()
        self.lbl_status_t4 = QLabel("대기 중...")
        self.lbl_status_t4.setStyleSheet("font-family: monospace; font-size: 14px;")
        self.txt_log_t4 = QTextEdit()
        l_mon.addWidget(self.lbl_status_t4)
        l_mon.addWidget(self.txt_log_t4)
        frame_mon.setLayout(l_mon)
        
        layout.addWidget(frame_set, 1)
        layout.addWidget(frame_mon, 2)
        self.tab4.setLayout(layout)

    def add_plot_data(self, state, command):
        t_pos = state.get('plc_trolley_pos', 0)
        t_spd = state.get('plc_trolley_speed', 0)
        
        # TODO : check dir
        if state.get('plc_trolley_dir', 1) == 1: 
            t_spd = -t_spd
        
        h_pos = state.get('plc_hoist_pos', 0)
        h_spd = state.get('plc_hoist_speed', 0)
        if state.get('plc_hoist_dir', 1) == 2: 
            h_spd = -h_spd
        
        grab_angle = state.get('grab_angle', 0.0) # [추가] 그랩 각도

        t_tgt = 0.0
        h_tgt = 0.0
        
        if command:
            t_tgt = command.get('trolleySpeed', 0)
            if command.get('trolleyDir', 1) == 2: t_tgt = -t_tgt
            h_tgt = command.get('hoistSpeed', 0)
            if command.get('hoistDir', 1) == 2: h_tgt = -h_tgt
            
        self.plot_data['time'].append(time.time() - self.plot_start_time)

        if self.live_plot_window is not None and self.live_plot_window.isVisible():
            packet = {
                'trolley_pos': t_pos,
                'hoist_pos': h_pos,
                'trolley_spd': t_spd,
                'hoist_spd': h_spd,
                'trolley_tgt': t_tgt,
                'hoist_tgt': h_tgt,
                'grab_angle': grab_angle
            }
            self.live_plot_window.update_data(packet)

    def open_live_plot_window(self):
        if self.live_plot_window is None:
            self.live_plot_window = LivePlotWindow()
        
        self.live_plot_window = LivePlotWindow() 
        self.live_plot_window.show()

    def select_model_file(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "AI 모델 파일 선택", "model/", "Joblib Files (*.joblib);;All Files (*)"
        )
        if file:
            self.line_model_path.setText(file)
            self.log_all(f"모델 파일 선택: {os.path.basename(file)}")

    def select_scaler_file(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "스케일러 파일 선택", "model/", "Joblib Files (*.joblib);;All Files (*)"
        )
        if file:
            self.line_scaler_path.setText(file)
            self.log_all(f"스케일러 파일 선택: {os.path.basename(file)}")
            

    def load_ai_model(self):
        model_path = self.line_model_path.text()
        scaler_path = self.line_scaler_path.text()
        
        if not model_path or not scaler_path:
            QMessageBox.warning(self, "경고", "모델 파일과 스케일러 파일을 모두 선택해주세요.")
            return

        if not os.path.exists(model_path) or not os.path.exists(scaler_path):
            QMessageBox.warning(self, "경고", "선택한 파일 경로가 유효하지 않습니다.")
            return

        success = self.agent.load_model(model_path, scaler_path) 
        
        if success:
            self.log_all(f"✅ 모델 및 스케일러 로드 완료. AI 제어 가능.")
            self.btn_auto_start.setEnabled(True)
        else:
            self.log_all("❌ 모델 로드 실패. 파일 형식 또는 호환성을 확인하세요.")

    def toggle_auto_mode(self):
        if self.btn_auto_start.isChecked():
            self.btn_auto_start.setText("AI 제어 중지")
            self.btn_auto_start.setStyleSheet("background-color: blue; color: white;")
            
            self.agent.set_mode("AUTO") 
            
            if self.btn_manual_mode.isChecked():
                self.btn_manual_mode.setChecked(False)
                self.btn_manual_mode.setText("수동 모드 활성화")
                self.btn_manual_mode.setStyleSheet("")

        else:
            self.btn_auto_start.setText("AI 제어 시작")
            self.btn_auto_start.setStyleSheet("")
            self.agent.set_mode("IDLE")

    def update_plots(self):
        pass

class MasterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PLC Control System Installer")
        self.resize(1200, 800)
        
        self.agent = None
        
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        
        self.login_widget = LoginWidget(connect_callback=self.go_to_tags) 
        self.login_widget.connect_callback = self.go_to_tags
        
        self.tag_widget = None
        
        self.hmi_widget = None
        
        self.stack.addWidget(self.login_widget)
        self.stack.setCurrentIndex(0)

    def closeEvent(self, event):
        if self.hmi_widget:
            self.hmi_widget.close_application()
            
        time.sleep(0.5)

        event.accept()

    def go_to_tags(self, ip_config):
        self.tag_widget = TagEditorWidget(ip_config, start_callback=self.go_to_main)
        self.stack.addWidget(self.tag_widget)
        self.stack.setCurrentIndex(1)
        self.setWindowTitle("PLC Control System - Tag Editor")

    def go_to_main(self, full_config):
        self.queue = queue.Queue()
        self.agent = AgentController(full_config, self.queue)
        
        self.hmi_widget = MainHMI(self.agent)
        self.stack.addWidget(self.hmi_widget)
        self.stack.setCurrentIndex(2)
        
        self.setWindowTitle("PLC AI Control System (Main)")
        
        self.agent.start()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MasterWindow()
    window.show()
    sys.exit(app.exec_())