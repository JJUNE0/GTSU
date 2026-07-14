import os
import torch
import torch.nn as nn
import joblib
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from collections import deque
from pathlib import Path

# ==============================================================================
# 🎛️ [사용자 설정] ResNet 모델 테스트
# ==============================================================================
TARGET_EPISODE_ID = 5       # 플레이할 에피소드 번호
CUSTOM_TARGET_TROLLEY = 1000.0  # (mm) 트롤리 새로운 목표 위치
CUSTOM_TARGET_HOIST = 515.0     # (mm) 호이스트 새로운 목표 위치

# [중요] 학습 코드와 동일하게 설정
SEQ_LENGTH = 5      # 학습 코드의 SEQ_LENGTH와 일치
# ==============================================================================

# --- 1. 설정 및 경로 ---
BASE_DIR = Path(".").resolve() # 현재 실행 경로 기준

# [경로 수정] 학습 코드의 저장 경로와 일치시킴
MODEL_PATH = BASE_DIR / "model/best_resnet_model.pth"
SCALER_BASE_PATH = "model/resnet_scaler.pkl" # _x.pkl, _y.pkl로 변환됨
# [데이터 수정] 시간 정보('episode_time')가 포함된 데이터셋 사용 필수
DATA_PATH = BASE_DIR / "data/gtsu_augmented_dataset.csv" 

X_SCALER_PATH = BASE_DIR / SCALER_BASE_PATH.replace(".pkl", "_x.pkl")
Y_SCALER_PATH = BASE_DIR / SCALER_BASE_PATH.replace(".pkl", "_y.pkl")

# [핵심] 입력 컬럼 순서 (학습 코드와 100% 일치해야 함 - 총 12개)
STATES = [
    # 1. 시간 정보
    'episode_time', #'dt',
    # 2. 센서 데이터
    'recv_plc_trolley_dir', 'recv_plc_hoist_dir',
    'recv_plc_trolley_pos', 'recv_plc_hoist_pos',
    'recv_plc_trolley_speed', 'recv_plc_hoist_speed',
    #'acc_trolley', 'acc_hoist', # 학습 코드에서 활성화됨
    # 3. 목표 및 오차
    'error_trolley', 'error_hoist' 
]

ACTIONS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

# --- 2. 모델 아키텍처 (FastResNet1D - 학습 코드 복사) ---
class ResBlock(nn.Module):
    def __init__(self, in_channels, out_channels, kernel_size=3, stride=1):
        super(ResBlock, self).__init__()
        padding = kernel_size // 2
        
        self.conv1 = nn.Conv1d(in_channels, out_channels, kernel_size, stride=stride, padding=padding)
        self.bn1 = nn.BatchNorm1d(out_channels)
        self.relu = nn.ReLU()
        
        self.conv2 = nn.Conv1d(out_channels, out_channels, kernel_size, stride=1, padding=padding)
        self.bn2 = nn.BatchNorm1d(out_channels)
        
        self.shortcut = nn.Sequential()
        if stride != 1 or in_channels != out_channels:
            self.shortcut = nn.Sequential(
                nn.Conv1d(in_channels, out_channels, kernel_size=1, stride=stride),
                nn.BatchNorm1d(out_channels)
            )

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
        
        # 학습 코드와 구조 완벽 일치
        self.initial_conv = nn.Sequential(
            nn.Conv1d(input_dim, 64, kernel_size=7, stride=2, padding=3),
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        )
        
        self.layer1 = ResBlock(64, 64, kernel_size=3)
        self.layer2 = ResBlock(64, 128, kernel_size=3, stride=2)
        self.layer3 = ResBlock(128, 256, kernel_size=3, stride=2)
        
        self.gap = nn.AdaptiveAvgPool1d(1) 
        self.fc = nn.Linear(256, output_dim)
        
    def forward(self, x):
        # x shape: (Batch, Seq, Dim) -> (Batch, Dim, Seq)로 변환
        x = x.transpose(1, 2)
        
        out = self.initial_conv(x)
        out = self.layer1(out)
        out = self.layer2(out)
        out = self.layer3(out)
        
        out = self.gap(out) 
        out = out.squeeze(-1) 
        return self.fc(out)

# --- 3. 시뮬레이션 함수 ---
def play_episode():
    print(f"🎬 [ResNet] Episode {TARGET_EPISODE_ID} 재생 시작...")
    
    device = torch.device("cpu")
    
    # 1. 리소스 확인
    check_paths = [MODEL_PATH, X_SCALER_PATH, Y_SCALER_PATH, DATA_PATH]
    if not all(p.exists() for p in check_paths):
        print("❌ 필수 파일이 없습니다. 경로를 확인해주세요.")
        for p in check_paths:
            print(f"   - {p}: {'✅' if p.exists() else '❌'}")
        return

    # 2. 로드
    try:
        x_scaler = joblib.load(X_SCALER_PATH)
        y_scaler = joblib.load(Y_SCALER_PATH)
        
        # 모델 초기화 (입력 차원: len(STATES) = 12)
        model = FastResNet1D(len(STATES), len(ACTIONS)).to(device)
        model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        model.eval()
        print("✅ ResNet 모델 및 스케일러 로드 완료")
    except Exception as e:
        print(f"❌ 로딩 실패: {e}")
        return
    
    # 3. 데이터 준비
    df = pd.read_csv(DATA_PATH)
    
    # 시간 정보('episode_time')가 있는지 확인 (필수)
    if 'episode_time' not in df.columns:
        print("❌ 데이터셋에 'episode_time' 컬럼이 없습니다. 학습 데이터(lstm_augmented_dataset.csv)를 사용하세요.")
        return

    # Timestamp 정렬
    if 'timestamp' in df.columns:
        df = df.sort_values(['episode_id', 'timestamp']).reset_index(drop=True)
        
    ep_data = df[df['episode_id'] == TARGET_EPISODE_ID].copy().reset_index(drop=True)
    
    if len(ep_data) == 0:
        print(f"❌ 에피소드 {TARGET_EPISODE_ID} 데이터 없음"); return

    print(f"📊 데이터 길이: {len(ep_data)} steps | ResNet 입력 차원: {len(STATES)}")

    # [핵심] What-if 시뮬레이션: 목표 변경
    ep_data['error_trolley'] = CUSTOM_TARGET_TROLLEY - ep_data['recv_plc_trolley_pos']
    ep_data['error_hoist'] = CUSTOM_TARGET_HOIST - ep_data['recv_plc_hoist_pos']

    buffer = deque(maxlen=SEQ_LENGTH)
    ai_commands = [] 

    # 초기 패딩 (첫 프레임 복제)
    first_frame = ep_data.iloc[0][STATES].values.astype(np.float32)
    for _ in range(SEQ_LENGTH):
        buffer.append(first_frame)

    print("🤖 AI(ResNet) 주행 시뮬레이션 중...")
    
    with torch.no_grad():
        for i in range(len(ep_data)):
            current_state = ep_data.iloc[i][STATES].values.astype(np.float32)
            buffer.append(current_state)
            
            # 입력 데이터 구성
            input_seq = np.array(buffer) # (30, 12)
            input_scaled = x_scaler.transform(input_seq)
            
            # (Batch, Seq, Dim) 형태로 변환 -> 모델 내부에서 Transpose 됨
            input_tensor = torch.FloatTensor(input_scaled).unsqueeze(0).to(device) # (1, 30, 12)
            
            output_scaled = model(input_tensor).cpu().numpy()
            output_real = y_scaler.inverse_transform(output_scaled)[0]

            # [추가] AI의 우유부단함 해결 (Hard Limit 적용)
            # 속도가 50 이상이면 그냥 맥스(400)로 밟아라! 라고 강제
            trolley_spd_idx = 1 # ACTIONS 리스트 순서 확인 필요
            hoist_spd_idx = 3

            if abs(output_real[trolley_spd_idx]) > 50: 
                output_real[trolley_spd_idx] = 400 * np.sign(output_real[trolley_spd_idx])
            else:
                output_real[trolley_spd_idx] = 0 # 애매하면 멈춰
            
            ai_commands.append(output_real)

    ai_df = pd.DataFrame(ai_commands, columns=ACTIONS)
    plot_simulation_result(ep_data, ai_df)

def plot_simulation_result(original_df, ai_df):
    t = np.arange(len(original_df))
    
    fig, axes = plt.subplots(3, 2, figsize=(16, 12), sharex=True)
    plt.rcParams['font.size'] = 10
    
    # --- Trolley ---
    # 1. 위치
    axes[0, 0].plot(t, original_df['recv_plc_trolley_pos'], label='Pos', color='blue')
    axes[0, 0].axhline(CUSTOM_TARGET_TROLLEY, color='green', linestyle='--', label='Target')
    axes[0, 0].set_title(f"Trolley Position (Ep {TARGET_EPISODE_ID})")
    axes[0, 0].legend()
    axes[0, 0].grid(True, alpha=0.3)
    
    # 2. 오차
    axes[1, 0].plot(t, original_df['error_trolley'], label='Error', color='orange')
    axes[1, 0].axhline(0, color='black', alpha=0.5)
    axes[1, 0].set_title("Trolley Error")
    axes[1, 0].grid(True, alpha=0.3)
    
    # 3. 속도 비교
    human_spd = original_df['sent_trolleySpeed'] * original_df['sent_trolleyDir']
    ai_spd = ai_df['sent_trolleySpeed'] * ai_df['sent_trolleyDir']
    axes[2, 0].plot(t, human_spd, label='Human', color='grey', alpha=0.5, linestyle='--')
    axes[2, 0].plot(t, ai_spd, label='AI (ResNet)', color='red', linewidth=2)
    axes[2, 0].set_title("Trolley Speed Command")
    axes[2, 0].legend()
    axes[2, 0].grid(True, alpha=0.3)

    # --- Hoist ---
    # 1. 위치
    axes[0, 1].plot(t, original_df['recv_plc_hoist_pos'], label='Pos', color='blue')
    axes[0, 1].axhline(CUSTOM_TARGET_HOIST, color='green', linestyle='--', label='Target')
    axes[0, 1].set_title(f"Hoist Position (Ep {TARGET_EPISODE_ID})")
    axes[0, 1].grid(True, alpha=0.3)
    
    # 2. 오차
    axes[1, 1].plot(t, original_df['error_hoist'], label='Error', color='orange')
    axes[1, 1].axhline(0, color='black', alpha=0.5)
    axes[1, 1].set_title("Hoist Error")
    axes[1, 1].grid(True, alpha=0.3)
    
    # 3. 속도 비교
    human_h_spd = original_df['sent_hoistSpeed'] * original_df['sent_hoistDir']
    ai_h_spd = ai_df['sent_hoistSpeed'] * ai_df['sent_hoistDir']
    axes[2, 1].plot(t, human_h_spd, label='Human', color='grey', alpha=0.5, linestyle='--')
    axes[2, 1].plot(t, ai_h_spd, label='AI (ResNet)', color='red', linewidth=2)
    axes[2, 1].set_title("Hoist Speed Command")
    axes[2, 1].legend()
    axes[2, 1].grid(True, alpha=0.3)
    axes[2, 1].set_xlabel("Time Step")

    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    play_episode()