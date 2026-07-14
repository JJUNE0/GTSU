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
MODEL_FILE = FILE_PATH / 'model/best_resnet_model.pth' # Best Model 경로 확인
X_SCALER_FILE = FILE_PATH / 'model/resnet_scaler_x.pkl' # 스케일러 이름 확인
Y_SCALER_FILE = FILE_PATH / 'model/resnet_scaler_y.pkl'
CONFIG_FILE = FILE_PATH / 'config.json'

PLC_IP = '192.168.1.101'
PC_IP = '0.0.0.0'   
STATUS_PORT = 2450
COMMAND_PORT = 2452
PLC_TO_PC_PACKET_SIZE = 100 
PC_TO_PLC_PACKET_SIZE = 100 

# [중요] 학습 코드와 순서가 100% 일치해야 함
STATES = [
    'recv_plc_trolley_dir', 'recv_plc_hoist_dir',
    'recv_plc_trolley_pos', 'recv_plc_hoist_pos',
    'recv_plc_trolley_speed', 'recv_plc_hoist_speed',
    'acc_trolley', 'acc_hoist' 
]

ACTIONS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

SEQ_LENGTH = 20
HIDDEN_DIM = 128  # ResNet 채널 수

# --- 2. 모델 아키텍처 (ResNet) ---
# 학습 때 사용한 클래스를 그대로 가져와야 로드 가능
class ResBlock(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size=3):
        super(ResBlock, self).__init__()
        padding = kernel_size // 2
        self.conv1 = nn.Conv1d(in_channels, out_channels, kernel_size, padding=padding)
        self.bn1 = nn.BatchNorm1d(out_channels)
        self.relu = nn.ReLU()
        self.conv2 = nn.Conv1d(out_channels, out_channels, kernel_size, padding=padding)
        self.bn2 = nn.BatchNorm1d(out_channels)
        self.shortcut = nn.Sequential()
        if in_channels != out_channels:
            self.shortcut = nn.Conv1d(in_channels, out_channels, kernel_size=1)

    def forward(self, x):
        residual = self.shortcut(x)
        out = self.conv1(x)
        out = self.bn1(out)
        out = self.relu(out)
        out = self.conv2(out)
        out = self.bn2(out)
        out += residual
        out = self.relu(out)
        return out

class FastResNet1D(nn.Module):
    def __init__(self, input_dim, output_dim):
        super(FastResNet1D, self).__init__()
        self.initial_conv = nn.Sequential(
            nn.Conv1d(input_dim, 64, kernel_size=5, padding=2),
            nn.BatchNorm1d(64),
            nn.ReLU()
        )
        self.layer1 = ResBlock(64, 64, kernel_size=3)
        self.layer2 = ResBlock(64, 128, kernel_size=3)
        self.layer3 = ResBlock(128, 128, kernel_size=3)
        self.gap = nn.AdaptiveAvgPool1d(1) 
        self.fc = nn.Linear(128, output_dim)
        
    def forward(self, x):
        x = x.transpose(1, 2)
        out = self.initial_conv(x)
        out = self.layer1(out)
        out = self.layer2(out)
        out = self.layer3(out)
        out = self.gap(out)
        out = out.squeeze(-1)
        return self.fc(out)

# --- 3. [핵심] 실시간 물리량 계산기 ---
class RealTimePhysics:
    def __init__(self, window_size=3):
        self.window_size = window_size
        self.last_time = time.time()
        
        # 스무딩을 위한 버퍼
        self.buff_v_trolley = deque(maxlen=window_size)
        self.buff_v_hoist = deque(maxlen=window_size)
        
        # 이전 스무딩된 속도 (가속도 계산용)
        self.last_smooth_v_t = 0.0
        self.last_smooth_v_h = 0.0

    def update(self, raw_v_t, raw_v_h):
        curr_time = time.time()
        dt = curr_time - self.last_time
        if dt <= 0: dt = 0.001 # 0으로 나누기 방지
        
        # 1. 버퍼에 추가
        self.buff_v_trolley.append(raw_v_t)
        self.buff_v_hoist.append(raw_v_h)
        
        # 2. 이동 평균 (Smoothing)
        smooth_v_t = sum(self.buff_v_trolley) / len(self.buff_v_trolley)
        smooth_v_h = sum(self.buff_v_hoist) / len(self.buff_v_hoist)
        
        # 3. 가속도 계산 (dv / dt)
        acc_t = (smooth_v_t - self.last_smooth_v_t) / dt
        acc_h = (smooth_v_h - self.last_smooth_v_h) / dt
        
        # 상태 업데이트
        self.last_time = curr_time
        self.last_smooth_v_t = smooth_v_t
        self.last_smooth_v_h = smooth_v_h
        
        return acc_t, acc_h

# --- 4. 전역 변수 ---
g_running = True 
g_new_state_event = threading.Event() 
g_data_lock = threading.Lock() 

g_state_buffer = deque(maxlen=SEQ_LENGTH) 
g_model = None                             
g_x_scaler = None
g_y_scaler = None
g_physics = RealTimePhysics(window_size=3) # 물리 엔진 인스턴스

# 시각화용 데이터
g_plot_data = {
    't': deque(maxlen=200),
    'spd_actual': deque(maxlen=200),
    'spd_target': deque(maxlen=200),
    'acc_calc': deque(maxlen=200) # 가속도 확인용
}
g_start_time = time.time()

# --- 5. 헬퍼 함수 ---
def load_config():
    if not os.path.exists(CONFIG_FILE): return [], []
    with open(CONFIG_FILE, 'r') as f: config = json.load(f)
    return config.get('pc_to_plc_tags', []), config.get('plc_to_pc_tags', [])

def load_resources():
    global g_model, g_x_scaler, g_y_scaler
    device = torch.device("cpu") # 추론은 CPU로도 충분히 빠름 (지연시간 최소화)
    print(f"\n--- [ResNet] 모델 로딩 중 ---")
    try:
        g_x_scaler = joblib.load(X_SCALER_FILE)
        g_y_scaler = joblib.load(Y_SCALER_FILE)
        
        # ResNet 모델 초기화
        g_model = FastResNet1D(len(STATES), len(ACTIONS)).to(device)
        g_model.load_state_dict(torch.load(MODEL_FILE, map_location=device))
        g_model.eval()
        
        print(f"✅ 모델 로드 성공: {MODEL_FILE.name}")
        return True
    except Exception as e:
        print(f"❌ 로드 에러: {e}")
        return False

def get_ai_command():
    if g_model is None or len(g_state_buffer) < SEQ_LENGTH:
        return None

    try:
        # 1. 입력 데이터 준비
        with g_data_lock:
            # (SEQ_LENGTH, Feature_Dim)
            input_raw = np.array(g_state_buffer)
        
        # 2. 정규화
        input_scaled = g_x_scaler.transform(input_raw)
        input_tensor = torch.FloatTensor(input_scaled).unsqueeze(0) # (1, Seq, Dim)
        
        # 3. 추론
        with torch.no_grad():
            output = g_model(input_tensor)
            pred_scaled = output.cpu().numpy()
            
        # 4. 역정규화
        pred_original = g_y_scaler.inverse_transform(pred_scaled)[0]
        
        # 결과 매핑
        cmd = dict(zip(ACTIONS, pred_original))
        
        # --- 시각화 데이터 업데이트 ---
        curr_t = time.time() - g_start_time
        g_plot_data['t'].append(curr_t)
        # 트롤리 속도만 예시로 플롯
        g_plot_data['spd_target'].append(cmd.get('sent_trolleySpeed', 0))
        # 실제 속도 (버퍼의 마지막 값, 인덱스는 STATES 리스트 참고)
        # Trolley speed index = 4 (recv_plc_trolley_speed)
        g_plot_data['spd_actual'].append(input_raw[-1][4]) 
        # 계산된 가속도 (index 6)
        g_plot_data['acc_calc'].append(input_raw[-1][6]) 
        
        # 5. PLC 명령 변환 (Thresholding)
        plc_cmd = {'gantryDir': 0, 'gantrySpeed': 0}
        
        # Trolley
        v_t = abs(cmd.get('sent_trolleySpeed', 0))
        dir_t = cmd.get('sent_trolleyDir', 0) # -1, 0, 1 예측
        if v_t < 5.0 or abs(dir_t) < 0.3: # 정지 조건
            plc_cmd['trolleyDir'] = 0; plc_cmd['trolleySpeed'] = 0
        else:
            plc_cmd['trolleyDir'] = 1 if dir_t > 0 else 2
            plc_cmd['trolleySpeed'] = int(round(v_t))
            
        # Hoist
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

# --- 6. 통신 스레드 ---
def thread_status_receiver(plc_to_pc_tags):
    global g_running
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        s.bind((PC_IP, STATUS_PORT)); s.listen(1)
        print(f"[*] 수신 서버 대기중 ({STATUS_PORT})")
    except Exception as e:
        print(f"❌ Bind Error: {e}"); return

    while g_running:
        try:
            conn, addr = s.accept()
            print(f"🔗 PLC 연결됨: {addr}")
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
                    
                    # [핵심] 물리량 변환 및 가속도 계산
                    # 1. 방향 정보를 이용해 Signed Speed로 변환 (-400 ~ 400)
                    v_t = parsed.get('recv_plc_trolley_speed', 0)
                    if parsed.get('recv_plc_trolley_dir') == 2: v_t = -abs(v_t)
                    else: v_t = abs(v_t) # dir=1 or 0
                    
                    v_h = parsed.get('recv_plc_hoist_speed', 0)
                    if parsed.get('recv_plc_hoist_dir') == 2: v_h = -abs(v_h)
                    else: v_h = abs(v_h)

                    # 2. 실시간 가속도 계산 (물리 엔진 호출)
                    acc_t, acc_h = g_physics.update(v_t, v_h)
                    
                    # 3. 방향 정규화 (-1, 0, 1)
                    d_t = 1.0 if parsed.get('recv_plc_trolley_dir') == 1 else (-1.0 if parsed.get('recv_plc_trolley_dir')==2 else 0.0)
                    d_h = 1.0 if parsed.get('recv_plc_hoist_dir') == 1 else (-1.0 if parsed.get('recv_plc_hoist_dir')==2 else 0.0)

                    # 4. 상태 벡터 생성 (학습된 STATES 순서와 정확히 일치해야 함!)
                    # STATES = [Dir_T, Dir_H, Pos_T, Pos_H, Spd_T, Spd_H, Acc_T, Acc_H]
                    current_state_vector = [
                        d_t, 
                        d_h,
                        parsed.get('recv_plc_trolley_pos', 0),
                        parsed.get('recv_plc_hoist_pos', 0),
                        v_t, 
                        v_h,
                        acc_t,  # 계산된 가속도 추가
                        acc_h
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
            s.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('ii', 1, 0))
            s.settimeout(0.05) # 타임아웃 단축
            
            s.connect((PLC_IP, COMMAND_PORT))
            s.sendall(pkt)
            s.close()
        except: pass

# --- 7. 메인 실행 ---
if __name__ == "__main__":
    pc_tags, plc_tags = load_config()
    if not load_resources(): sys.exit(1)

    t_recv = threading.Thread(target=thread_status_receiver, args=(plc_tags,), daemon=True)
    t_send = threading.Thread(target=thread_command_sender, args=(pc_tags,), daemon=True)
    t_recv.start(); t_send.start()

    # 실시간 그래프
    plt.ion()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 8))
    
    line_act, = ax1.plot([], [], 'b-', label='Actual Spd')
    line_tgt, = ax1.plot([], [], 'r--', label='AI Target')
    line_acc, = ax2.plot([], [], 'g-', label='Calc Acc')
    
    ax1.set_title("Velocity Tracking"); ax1.legend(); ax1.grid()
    ax1.set_ylim(-450, 450)
    ax2.set_title("Real-time Acceleration"); ax2.legend(); ax2.grid()
    ax2.set_ylim(-1000, 1000)

    print("\n🚀 AI 제어 시작... (Ctrl+C로 종료)")
    
    try:
        while g_running:
            if len(g_plot_data['t']) > 10:
                t = list(g_plot_data['t'])
                line_act.set_data(t, list(g_plot_data['spd_actual']))
                line_tgt.set_data(t, list(g_plot_data['spd_target']))
                line_acc.set_data(t, list(g_plot_data['acc_calc']))
                
                ax1.set_xlim(t[-1]-10, t[-1]+1)
                ax2.set_xlim(t[-1]-10, t[-1]+1)
                plt.pause(0.1)
            else:
                time.sleep(0.1)
    except KeyboardInterrupt:
        g_running = False
        print("종료 중...")