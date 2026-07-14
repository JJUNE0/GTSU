import socket
import struct
import time
import json
import os
import sys
import threading
import joblib 
import numpy as np
from collections import deque 
import torch
import torch.nn as nn
import matplotlib.pyplot as plt
from pathlib import Path

# --- 1. 설정 및 하이퍼파라미터 ---
FILE_PATH = Path(__file__).resolve().parent
# [수정] LSTM 모델 및 스케일러 경로 반영
MODEL_FILE = FILE_PATH / 'model/best_lstm_model.pth' 
X_SCALER_FILE = FILE_PATH / 'model/lstm_scaler_x.pkl' 
Y_SCALER_FILE = FILE_PATH / 'model/lstm_scaler_y.pkl'
CONFIG_FILE = FILE_PATH / 'config.json'

PLC_IP = '192.168.1.101'
PC_IP = '0.0.0.0'   
STATUS_PORT = 2450
COMMAND_PORT = 2452
PLC_TO_PC_PACKET_SIZE = 100 
PC_TO_PLC_PACKET_SIZE = 100 

# [중요] 사용자가 제공한 학습 코드의 STATES 순서와 100% 일치해야 함
# 주석된 dt, acc 제외 -> 총 9개 피처
STATES = [
    # 1. 시간 정보
    'episode_time', 
    # 'dt', (학습에서 제외됨)
    
    # 2. 센서 데이터
    'recv_plc_trolley_dir', 'recv_plc_hoist_dir',
    'recv_plc_trolley_pos', 'recv_plc_hoist_pos',
    'recv_plc_trolley_speed', 'recv_plc_hoist_speed',
    # 'acc_trolley', 'acc_hoist', (학습에서 제외됨)

    # 3. 목표 및 오차
    'error_trolley', 'error_hoist'
]

ACTIONS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

# [수정] 학습 코드와 동일하게 5로 변경
SEQ_LENGTH = 5 
HIDDEN_DIM = 128
NUM_LAYERS = 2

# [추가] Error 계산을 위한 목표 위치 (사용자 환경에 맞게 수정 필요)
TARGET_TROLLEY_POS = 1000.0  # 목표 위치 예시 (mm)
TARGET_HOIST_POS = 500.0     # 목표 위치 예시 (mm)

# --- 2. 모델 아키텍처 (LSTM) ---
# [수정] 학습 코드의 RobotLSTM 클래스 그대로 적용
class RobotLSTM(nn.Module):
    def __init__(self, input_dim, output_dim, hidden_dim=128, num_layers=2):
        super(RobotLSTM, self).__init__()
        # batch_first=True: 입력 텐서가 (Batch, Seq, Feature) 형태임
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True, dropout=0.1)
        self.fc = nn.Linear(hidden_dim, output_dim)
        
    def forward(self, x):
        # x shape: (Batch, Seq, Feature)
        self.lstm.flatten_parameters() 
        out, _ = self.lstm(x)
        # Many-to-One: 마지막 타임스텝의 결과만 사용하여 예측
        last_out = out[:, -1, :] 
        return self.fc(last_out)

# --- 3. 전역 변수 ---
g_running = True 
g_new_state_event = threading.Event() 
g_data_lock = threading.Lock() 

g_state_buffer = deque(maxlen=SEQ_LENGTH) 
g_model = None                             
g_x_scaler = None
g_y_scaler = None

# 시간 관리를 위한 변수
g_episode_start_time = time.time()

# 시각화용 데이터
g_plot_data = {
    't': deque(maxlen=200),
    'spd_actual_t': deque(maxlen=200),
    'spd_target_t': deque(maxlen=200),
    'error_t': deque(maxlen=200)
}

# --- 4. 헬퍼 함수 ---
def load_config():
    if not os.path.exists(CONFIG_FILE): return [], []
    with open(CONFIG_FILE, 'r') as f: config = json.load(f)
    return config.get('pc_to_plc_tags', []), config.get('plc_to_pc_tags', [])

def load_resources():
    global g_model, g_x_scaler, g_y_scaler
    device = torch.device("cpu") # 추론 속도 최적화
    print(f"\n--- [LSTM] 모델 로딩 중 ---")
    try:
        g_x_scaler = joblib.load(X_SCALER_FILE)
        g_y_scaler = joblib.load(Y_SCALER_FILE)
        
        # LSTM 모델 초기화 (Input Dim은 STATES 길이인 9)
        g_model = RobotLSTM(len(STATES), len(ACTIONS), HIDDEN_DIM, NUM_LAYERS).to(device)
        g_model.load_state_dict(torch.load(MODEL_FILE, map_location=device))
        g_model.eval()
        
        print(f"✅ 모델 로드 성공: {MODEL_FILE.name}")
        print(f"   Input Dim: {len(STATES)}, Seq Length: {SEQ_LENGTH}")
        return True
    except Exception as e:
        print(f"❌ 로드 에러: {e}")
        return False

def get_ai_command():
    # 버퍼가 SEQ_LENGTH(5)만큼 찰 때까지 대기
    if g_model is None or len(g_state_buffer) < SEQ_LENGTH:
        return None

    try:
        # 1. 입력 데이터 준비
        with g_data_lock:
            input_raw = np.array(g_state_buffer) # (Seq, Dim)
        
        # 2. 정규화
        input_scaled = g_x_scaler.transform(input_raw)
        
        # 3. Tensor 변환 (Batch 차원 추가: 1, Seq, Dim)
        input_tensor = torch.FloatTensor(input_scaled).unsqueeze(0)
        
        # 4. 추론
        with torch.no_grad():
            output = g_model(input_tensor)
            pred_scaled = output.cpu().numpy()
            
        # 5. 역정규화
        pred_original = g_y_scaler.inverse_transform(pred_scaled)[0]
        
        # 결과 매핑
        cmd = dict(zip(ACTIONS, pred_original))
        
        # --- 시각화 데이터 업데이트 ---
        curr_t = time.time() - g_episode_start_time
        g_plot_data['t'].append(curr_t)
        g_plot_data['spd_target_t'].append(cmd.get('sent_trolleySpeed', 0))
        # Trolley Actual Speed (STATES 리스트의 5번째: 인덱스 4)
        g_plot_data['spd_actual_t'].append(input_raw[-1][4]) 
        # Trolley Error (STATES 리스트의 7번째: 인덱스 6) -> No, Wait. Let's count indices below.
        g_plot_data['error_t'].append(input_raw[-1][7])
        
        # 6. PLC 명령 변환 (Deadzone 처리)
        plc_cmd = {'gantryDir': 0, 'gantrySpeed': 0}
        
        # Trolley Logic
        v_t = abs(cmd.get('sent_trolleySpeed', 0))
        dir_t = cmd.get('sent_trolleyDir', 0) 
        if v_t < 5.0 or abs(dir_t) < 0.3: 
            plc_cmd['trolleyDir'] = 0; plc_cmd['trolleySpeed'] = 0
        else:
            plc_cmd['trolleyDir'] = 1 if dir_t > 0 else 2
            plc_cmd['trolleySpeed'] = int(round(v_t))
            
        # Hoist Logic
        v_h = abs(cmd.get('sent_hoistSpeed', 0))
        dir_h = cmd.get('sent_hoistDir', 0)
        if v_h < 5.0 or abs(dir_h) < 0.3:
            plc_cmd['hoistDir'] = 0; plc_cmd['hoistSpeed'] = 0
        else:
            plc_cmd['hoistDir'] = 1 if dir_h > 0 else 2
            plc_cmd['hoistSpeed'] = int(round(v_h))
            
        return plc_cmd

    except Exception as e:
        print(f"⚠️ 추론 오류: {e}")
        return None

# --- 5. 통신 스레드 ---
def thread_status_receiver(plc_to_pc_tags):
    global g_running, g_episode_start_time
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    # 에피소드 시간 초기화 (연결 시점 기준)
    g_episode_start_time = time.time()
    
    try:
        s.bind((PC_IP, STATUS_PORT)); s.listen(1)
        print(f"[*] 수신 서버 대기중 ({STATUS_PORT})")
    except Exception as e:
        print(f"❌ Bind Error: {e}"); return

    while g_running:
        try:
            conn, addr = s.accept()
            print(f"🔗 PLC 연결됨: {addr}")
            g_episode_start_time = time.time() # 재연결 시 시간 리셋
            
            with conn:
                while g_running:
                    # 패킷 수신
                    raw = conn.recv(PLC_TO_PC_PACKET_SIZE)
                    if not raw or len(raw) < PLC_TO_PC_PACKET_SIZE: break
                    
                    # 파싱
                    parsed = {}
                    for tag in plc_to_pc_tags:
                        val = struct.unpack_from(tag['format'], raw, tag['offset'])[0]
                        parsed[tag['name']] = val
                    
                    # --- [핵심] 입력 벡터 구성 (STATES 순서 준수) ---
                    
                    # 1. 시간 계산
                    ep_time = time.time() - g_episode_start_time
                    
                    # 2. 센서 데이터 정제 (방향 고려 속도 변환)
                    v_t = parsed.get('recv_plc_trolley_speed', 0)
                    if parsed.get('recv_plc_trolley_dir') == 2: v_t = -abs(v_t)
                    else: v_t = abs(v_t)
                    
                    v_h = parsed.get('recv_plc_hoist_speed', 0)
                    if parsed.get('recv_plc_hoist_dir') == 2: v_h = -abs(v_h)
                    else: v_h = abs(v_h)
                    
                    # 방향 정규화 (-1, 0, 1)
                    d_t = 1.0 if parsed.get('recv_plc_trolley_dir') == 1 else (-1.0 if parsed.get('recv_plc_trolley_dir')==2 else 0.0)
                    d_h = 1.0 if parsed.get('recv_plc_hoist_dir') == 1 else (-1.0 if parsed.get('recv_plc_hoist_dir')==2 else 0.0)
                    
                    pos_t = parsed.get('recv_plc_trolley_pos', 0)
                    pos_h = parsed.get('recv_plc_hoist_pos', 0)
                    
                    # 3. Error 계산 (Target - Current)
                    err_t = TARGET_TROLLEY_POS - pos_t
                    err_h = TARGET_HOIST_POS - pos_h

                    # 4. 벡터 생성 (학습 코드 STATES 리스트 순서와 동일해야 함)
                    # STATES = [time, dir_t, dir_h, pos_t, pos_h, spd_t, spd_h, err_t, err_h]
                    current_state_vector = [
                        ep_time,    # 1. episode_time
                        d_t,        # 2. trolley_dir
                        d_h,        # 3. hoist_dir
                        pos_t,      # 4. trolley_pos
                        pos_h,      # 5. hoist_pos
                        v_t,        # 6. trolley_speed
                        v_h,        # 7. hoist_speed
                        err_t,      # 8. error_trolley
                        err_h       # 9. error_hoist
                    ]
                    
                    with g_data_lock:
                        g_state_buffer.append(current_state_vector)
                        
                    g_new_state_event.set()
                    
        except Exception as e:
            print(f"⚠️ 연결 끊김: {e}")
            time.sleep(1)
    s.close()

def thread_command_sender(pc_to_plc_tags):
    global g_running
    print(f"[*] 송신 클라이언트 준비")
    
    while g_running:
        if not g_new_state_event.wait(timeout=0.1): continue
        g_new_state_event.clear()
        
        cmd = get_ai_command()
        if not cmd: continue
        
        pkt = bytearray(PC_TO_PLC_PACKET_SIZE)
        for tag in pc_to_plc_tags:
            val = cmd.get(tag['name'], tag.get('default', 0))
            struct.pack_into(tag['format'], pkt, tag['offset'], val)
            
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            # 빠른 연결/해제 반복 시 포트 고갈 방지
            s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
            s.settimeout(0.05)
            
            s.connect((PLC_IP, COMMAND_PORT))
            s.sendall(pkt)
            s.close()
        except: pass

# --- 6. 메인 실행 ---
if __name__ == "__main__":
    pc_tags, plc_tags = load_config()
    if not load_resources(): sys.exit(1)

    t_recv = threading.Thread(target=thread_status_receiver, args=(plc_tags,), daemon=True)
    t_send = threading.Thread(target=thread_command_sender, args=(pc_tags,), daemon=True)
    t_recv.start(); t_send.start()

    # 실시간 그래프 설정
    plt.ion()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 8))
    
    line_act, = ax1.plot([], [], 'b-', label='Actual Spd')
    line_tgt, = ax1.plot([], [], 'r--', label='AI Target')
    line_err, = ax2.plot([], [], 'g-', label='Trolley Error')
    
    ax1.set_title("Trolley Velocity Tracking"); ax1.legend(); ax1.grid()
    ax1.set_ylim(-450, 450)
    
    ax2.set_title("Position Error"); ax2.legend(); ax2.grid()
    
    print("\n🚀 LSTM AI 제어 시작... (Target: T=%.1f, H=%.1f)" % (TARGET_TROLLEY_POS, TARGET_HOIST_POS))
    
    try:
        while g_running:
            if len(g_plot_data['t']) > 10:
                t = list(g_plot_data['t'])
                line_act.set_data(t, list(g_plot_data['spd_actual_t']))
                line_tgt.set_data(t, list(g_plot_data['spd_target_t']))
                line_err.set_data(t, list(g_plot_data['error_t']))
                
                # X축 이동 (최근 10초)
                if t[-1] > 10:
                    ax1.set_xlim(t[-1]-10, t[-1]+1)
                    ax2.set_xlim(t[-1]-10, t[-1]+1)
                else:
                    ax1.set_xlim(0, 10)
                    ax2.set_xlim(0, 10)
                    
                # Y축 자동 조정
                if len(g_plot_data['error_t']) > 0:
                    min_err = min(g_plot_data['error_t'])
                    max_err = max(g_plot_data['error_t'])
                    ax2.set_ylim(min_err - 50, max_err + 50)
                    
                plt.pause(0.1)
            else:
                time.sleep(0.1)
    except KeyboardInterrupt:
        g_running = False
        print("종료 중...")
