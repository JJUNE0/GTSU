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
# 🎛️ [사용자 설정] LSTM 모델 테스트
# ==============================================================================
TARGET_EPISODE_ID = 5           # 플레이할 에피소드 번호
CUSTOM_TARGET_TROLLEY = 1000.0  # (mm) 트롤리 새로운 목표 위치
CUSTOM_TARGET_HOIST = 515.0     # (mm) 호이스트 새로운 목표 위치

# [중요] 학습 코드와 동일해야 함
SEQ_LENGTH = 5      # 학습 코드와 동일하게 30으로 변경
HIDDEN_DIM = 128
NUM_LAYERS = 2
# ==============================================================================

# --- 1. 설정 및 경로 ---
BASE_DIR = Path(".").resolve()

MODEL_PATH = BASE_DIR / "model/best_lstm_model.pth"
# 학습 코드에서 저장할 때 _x, _y 접미사를 붙였으므로 이를 반영
X_SCALER_PATH = BASE_DIR / "model/lstm_scaler_x.pkl"
Y_SCALER_PATH = BASE_DIR / "model/lstm_scaler_y.pkl"
DATA_PATH = BASE_DIR / "data/gtsu_augmented_dataset.csv" 

# [중요] 학습 코드와 완전히 동일한 State 순서여야 합니다. (총 12개)
STATES = [
    # 1. 시간 정보
    'episode_time',#  'dt',
    
    # 2. 센서 데이터
    'recv_plc_trolley_dir', 'recv_plc_hoist_dir',
    'recv_plc_trolley_pos', 'recv_plc_hoist_pos',
    'recv_plc_trolley_speed', 'recv_plc_hoist_speed',
    # 'acc_trolley', 'acc_hoist', # 학습 때 포함했으므로 주석 해제
    
    # 3. 목표 및 오차
    'error_trolley', 'error_hoist' 
]

ACTIONS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

# --- 2. LSTM 모델 아키텍처 (학습 코드와 동일) ---
class RobotLSTM(nn.Module):
    def __init__(self, input_dim, output_dim, hidden_dim=128, num_layers=2):
        super(RobotLSTM, self).__init__()
        self.lstm = nn.LSTM(
            input_size=input_dim, 
            hidden_size=hidden_dim, 
            num_layers=num_layers, 
            batch_first=True, 
            dropout=0.1 
        )
        self.fc = nn.Linear(hidden_dim, output_dim)
        
    def forward(self, x):
        # x shape: (Batch, Seq, Feature)
        out, _ = self.lstm(x)
        return self.fc(out[:, -1, :])

# --- 3. 시뮬레이션 함수 ---
def play_episode():
    print(f"🎬 [LSTM] Episode {TARGET_EPISODE_ID} 재생 시작 (Seq={SEQ_LENGTH})...")
    
    device = torch.device("cpu")
    
    # 1. 파일 존재 확인
    check_paths = [MODEL_PATH, X_SCALER_PATH, Y_SCALER_PATH, DATA_PATH]
    if not all(p.exists() for p in check_paths):
        print("❌ 필수 파일이 없습니다. 경로를 확인해주세요.")
        for p in check_paths:
            print(f"   - {p}: {'✅' if p.exists() else '❌'}")
        return

    # 2. 모델 및 스케일러 로드
    try:
        x_scaler = joblib.load(X_SCALER_PATH)
        y_scaler = joblib.load(Y_SCALER_PATH)
        
        # 입력 차원 계산 (STATES 리스트 길이)
        input_dim = len(STATES)
        output_dim = len(ACTIONS)
        
        model = RobotLSTM(input_dim, output_dim, HIDDEN_DIM, NUM_LAYERS).to(device)
        model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        model.eval()
        print(f"✅ 모델 로드 완료: Input Dim={input_dim}, Output Dim={output_dim}")
    except Exception as e:
        print(f"❌ 모델 로딩 중 에러 발생: {e}")
        return
    
    # 3. 데이터 로드
    df = pd.read_csv(DATA_PATH)
    if 'timestamp' in df.columns:
        df = df.sort_values(['episode_id', 'timestamp']).reset_index(drop=True)
        
    ep_data = df[df['episode_id'] == TARGET_EPISODE_ID].copy().reset_index(drop=True)
    
    if len(ep_data) == 0:
        print(f"❌ Episode {TARGET_EPISODE_ID} 데이터가 없습니다."); return

    # [What-if 시뮬레이션] 사용자가 설정한 목표 위치 기준으로 Error 재계산
    # 주의: 실제 센서값(pos)은 과거 데이터이지만, "만약 목표가 이거였다면 에러가 이렇게 보였을 것"이라고 가정
    ep_data['error_trolley'] = CUSTOM_TARGET_TROLLEY - ep_data['recv_plc_trolley_pos']
    ep_data['error_hoist'] = CUSTOM_TARGET_HOIST - ep_data['recv_plc_hoist_pos']

    # 4. 추론 루프 (Sliding Window)
    buffer = deque(maxlen=SEQ_LENGTH)
    ai_commands = [] 

    # 초기 패딩: 첫 번째 프레임으로 꽉 채움 (Cold Start 방지)
    first_frame = ep_data.iloc[0][STATES].values.astype(np.float32)
    for _ in range(SEQ_LENGTH):
        buffer.append(first_frame)

    print("🤖 AI 추론 중...")
    
    with torch.no_grad():
        for i in range(len(ep_data)):
            # 현재 스텝의 State 가져오기
            current_state = ep_data.iloc[i][STATES].values.astype(np.float32)
            buffer.append(current_state)
            
            # (Seq, Feature) -> (1, Seq, Feature)
            input_seq = np.array(buffer)
            input_scaled = x_scaler.transform(input_seq)
            input_tensor = torch.FloatTensor(input_scaled).unsqueeze(0).to(device)
            
            # 모델 예측
            output_scaled = model(input_tensor).cpu().numpy()
            
            # 스케일 복원
            output_real = y_scaler.inverse_transform(output_scaled)[0]
            ai_commands.append(output_real)

    # 결과 시각화
    ai_df = pd.DataFrame(ai_commands, columns=ACTIONS)
    plot_simulation_result(ep_data, ai_df)

def plot_simulation_result(original_df, ai_df):
    t = np.arange(len(original_df))
    fig, axes = plt.subplots(4, 2, figsize=(16, 16), sharex=True)
    plt.rcParams['font.size'] = 10
    
    # AI 속도
    ai_speed_t = ai_df['sent_trolleySpeed'] * ai_df['sent_trolleyDir']
    ai_speed_h = ai_df['sent_hoistSpeed'] * ai_df['sent_hoistDir']
    
    # AI 가속도 유도 (dt=0.1s 가정, 실제 dt 컬럼을 쓰면 더 좋음)
    dt_mean = original_df['dt'].mean() if 'dt' in original_df.columns else 0.1
    derived_ai_acc_t = np.gradient(ai_speed_t, dt_mean)
    derived_ai_acc_h = np.gradient(ai_speed_h, dt_mean)

    # --- Trolley (Left) ---
    # Pos
    axes[0, 0].plot(t, original_df['recv_plc_trolley_pos'], label='Current Pos', color='blue')
    axes[0, 0].axhline(CUSTOM_TARGET_TROLLEY, color='green', linestyle='--', label='Target')
    axes[0, 0].set_title(f"Trolley Position (Ep {TARGET_EPISODE_ID})")
    axes[0, 0].legend(loc='upper right')
    axes[0, 0].grid(True, alpha=0.3)
    
    # Error
    axes[1, 0].plot(t, original_df['error_trolley'], label='Simulated Error', color='orange')
    axes[1, 0].axhline(0, color='black', alpha=0.5)
    axes[1, 0].set_title("Trolley Error")
    axes[1, 0].grid(True, alpha=0.3)
    
    # Speed
    human_spd = original_df['sent_trolleySpeed'] * original_df['sent_trolleyDir']
    axes[2, 0].plot(t, human_spd, label='Human', color='grey', alpha=0.3, linestyle='--')
    axes[2, 0].plot(t, ai_speed_t, label='AI (LSTM)', color='purple', linewidth=2)
    axes[2, 0].set_title("Trolley Speed Command")
    axes[2, 0].legend()
    axes[2, 0].grid(True, alpha=0.3)

    # Acc
    if 'acc_trolley' in original_df.columns:
        axes[3, 0].plot(t, original_df['acc_trolley'], label='Sensor Acc', color='grey', alpha=0.3)
    axes[3, 0].plot(t, derived_ai_acc_t, label='AI Derived Acc', color='crimson')
    axes[3, 0].set_title("Trolley Acceleration")
    axes[3, 0].legend()
    axes[3, 0].grid(True, alpha=0.3)
    
    # --- Hoist (Right) ---
    # Pos
    axes[0, 1].plot(t, original_df['recv_plc_hoist_pos'], label='Current Pos', color='blue')
    axes[0, 1].axhline(CUSTOM_TARGET_HOIST, color='green', linestyle='--', label='Target')
    axes[0, 1].set_title("Hoist Position")
    axes[0, 1].grid(True, alpha=0.3)
    
    # Error
    axes[1, 1].plot(t, original_df['error_hoist'], label='Simulated Error', color='orange')
    axes[1, 1].axhline(0, color='black', alpha=0.5)
    axes[1, 1].set_title("Hoist Error")
    axes[1, 1].grid(True, alpha=0.3)
    
    # Speed
    human_h_spd = original_df['sent_hoistSpeed'] * original_df['sent_hoistDir']
    axes[2, 1].plot(t, human_h_spd, label='Human', color='grey', alpha=0.3, linestyle='--')
    axes[2, 1].plot(t, ai_speed_h, label='AI (LSTM)', color='purple', linewidth=2)
    axes[2, 1].set_title("Hoist Speed Command")
    axes[2, 1].legend()
    axes[2, 1].grid(True, alpha=0.3)

    # Acc
    if 'acc_hoist' in original_df.columns:
        axes[3, 1].plot(t, original_df['acc_hoist'], label='Sensor Acc', color='grey', alpha=0.3)
    axes[3, 1].plot(t, derived_ai_acc_h, label='AI Derived Acc', color='crimson')
    axes[3, 1].set_title("Hoist Acceleration")
    axes[3, 1].legend()
    axes[3, 1].grid(True, alpha=0.3)
    axes[3, 1].set_xlabel("Time Step")

    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    play_episode()