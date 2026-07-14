import os
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, MinMaxScaler
import joblib
from sklearn.model_selection import train_test_split

# --- 설정 ---
csv_path = "data/gtsu_augmented_dataset.csv"
MODEL_SAVE_PATH = "model/best_resnet_model.pth"
SCALER_SAVE_PATH = "model/resnet_scaler.pkl"

SEQ_LENGTH = 5      # 30 ticks (약 0.3~1.0초, dt에 따라 다름)
BATCH_SIZE = 128     
LR = 0.001
EPOCHS = 100

# [핵심 수정] 입력 피처에 시간 정보('episode_time', 'dt') 추가
# ResNet은 이 시간 정보를 통해 "지금이 시작인지 끝인지" 파악합니다.
STATES = [
    # 1. 시간 정보 (Time Embedding)
    'episode_time', # 'dt',
    
    # 2. 센서 데이터
    'recv_plc_trolley_dir', 'recv_plc_hoist_dir',
    'recv_plc_trolley_pos', 'recv_plc_hoist_pos',
    'recv_plc_trolley_speed', 'recv_plc_hoist_speed',
#    'acc_trolley', 'acc_hoist',
    
    # 3. 목표 및 오차 (Target & Error)
    'error_trolley', 'error_hoist'
]

ACTIONS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

# --- 1. ResNet Block 정의 ---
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

# --- 2. 1D-ResNet 모델 ---
class FastResNet1D(nn.Module):
    def __init__(self, input_dim, output_dim):
        super(FastResNet1D, self).__init__()
        
        # [구조 개선] 채널 수를 점진적으로 늘려서 정보 표현력 강화
        self.initial_conv = nn.Sequential(
            nn.Conv1d(input_dim, 64, kernel_size=7, stride=2, padding=3), # stride=2로 초반에 길이 압축
            nn.BatchNorm1d(64),
            nn.ReLU(),
            nn.MaxPool1d(kernel_size=3, stride=2, padding=1)
        )
        
        self.layer1 = ResBlock(64, 64, kernel_size=3)
        self.layer2 = ResBlock(64, 128, kernel_size=3, stride=2) # Downsampling
        self.layer3 = ResBlock(128, 256, kernel_size=3, stride=2) # Downsampling
        
        self.gap = nn.AdaptiveAvgPool1d(1) 
        self.fc = nn.Linear(256, output_dim)
        
    def forward(self, x):
        # x shape: (Batch, Seq, Dim) -> Conv1d needs (Batch, Dim, Seq)
        x = x.transpose(1, 2)
        
        out = self.initial_conv(x)
        out = self.layer1(out)
        out = self.layer2(out)
        out = self.layer3(out)
        
        out = self.gap(out) 
        out = out.squeeze(-1) 
        return self.fc(out)

# --- 3. 데이터셋 (에피소드 분리 로직 적용) ---
class RobotDataset(Dataset):
    def __init__(self, df, seq_length, x_scaler=None, y_scaler=None, is_train=True):
        self.seq_length = seq_length
        
        # 그룹핑하여 에피소드별로 데이터 분리
        grouped = df.groupby('episode_id')
        
        self.X_list = []
        self.y_list = []
        
        # 스케일러 학습을 위해 임시로 전체 데이터 수집 (Train only)
        all_features = df[STATES].values
        all_targets = df[ACTIONS].values
        
        if is_train:
            self.x_scaler = StandardScaler()
            self.y_scaler = MinMaxScaler() # 제어 신호는 보통 0~1 또는 -1~1 범위이므로 MinMax 추천
            self.x_scaler.fit(all_features)
            self.y_scaler.fit(all_targets)
        else:
            self.x_scaler = x_scaler
            self.y_scaler = y_scaler

        # 에피소드별로 슬라이딩 윈도우 생성 (중요: 에피소드 경계 섞임 방지)
        print(f"🔄 데이터셋 구축 중... (총 {len(grouped)} 에피소드)")
        for _, group in grouped:
            # 해당 에피소드의 데이터만 가져옴
            feats = group[STATES].values.astype(np.float32)
            targs = group[ACTIONS].values.astype(np.float32)
            
            # 정규화 적용
            feats = self.x_scaler.transform(feats)
            targs = self.y_scaler.transform(targs)
            
            # Sliding Window
            # (길이가 seq_length보다 짧은 에피소드는 건너뜀)
            if len(feats) <= seq_length:
                continue
                
            for i in range(len(feats) - seq_length):
                self.X_list.append(feats[i : i+seq_length])
                self.y_list.append(targs[i+seq_length]) # 다음 스텝의 행동 예측 (또는 현재 스텝, 목적에 따라 다름)
            
        self.X = torch.as_tensor(np.array(self.X_list))
        self.y = torch.as_tensor(np.array(self.y_list))
        
        print(f"✅ 데이터셋 준비 완료: {self.X.shape}")
        
    def __len__(self): return len(self.X)
    def __getitem__(self, idx): return self.X[idx], self.y[idx]

def train_real_model():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"🔥 Device: {device}")
    
    if not os.path.exists(csv_path):
        print(f"❌ 데이터 파일 없음: {csv_path}"); return
    
    df = pd.read_csv(csv_path)
    if 'timestamp' in df.columns:
        df = df.sort_values(['episode_id', 'timestamp']).reset_index(drop=True)

    # Train / Val 분할
    episode_ids = df['episode_id'].unique()
    train_eps, val_eps = train_test_split(episode_ids, test_size=0.1, random_state=42)
    
    train_df = df[df['episode_id'].isin(train_eps)].copy()
    val_df = df[df['episode_id'].isin(val_eps)].copy()
    
    # 데이터셋 생성
    train_ds = RobotDataset(train_df, SEQ_LENGTH, is_train=True)
    val_ds = RobotDataset(val_df, SEQ_LENGTH, x_scaler=train_ds.x_scaler, y_scaler=train_ds.y_scaler, is_train=False)
    
    nw = 4 if os.name != 'nt' else 0
    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True, drop_last=True, num_workers=nw, pin_memory=True)
    val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False, num_workers=nw, pin_memory=True)
    
    # 모델 & 옵티마이저
    model = FastResNet1D(len(STATES), len(ACTIONS)).to(device)
    optimizer = optim.AdamW(model.parameters(), lr=LR, weight_decay=1e-4) # AdamW가 일반화에 더 좋음
    criterion = nn.MSELoss()
    scheduler = optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=5)
    
    os.makedirs(os.path.dirname(MODEL_SAVE_PATH), exist_ok=True)
    
    print(f"🚀 학습 시작 (Epochs: {EPOCHS})")
    best_val_loss = float('inf')
    
    for epoch in range(EPOCHS):
        model.train()
        train_loss = 0.0
        
        for bx, by in train_loader:
            bx, by = bx.to(device), by.to(device)
            
            optimizer.zero_grad()
            pred = model(bx)
            loss = criterion(pred, by)
            loss.backward()
            optimizer.step()
            train_loss += loss.item()
            
        avg_train_loss = train_loss / len(train_loader)
        
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for bx, by in val_loader:
                bx, by = bx.to(device), by.to(device)
                pred = model(bx)
                val_loss += criterion(pred, by).item()
        
        avg_val_loss = val_loss / len(val_loader)
        scheduler.step(avg_val_loss)
        
        if (epoch + 1) % 5 == 0 or epoch == 0:
            current_lr = optimizer.param_groups[0]['lr']
            print(f"Epoch [{epoch+1:03d}] Train: {avg_train_loss:.6f} | Val: {avg_val_loss:.6f} | LR: {current_lr:.6f}")
            
        if avg_val_loss < best_val_loss:
            best_val_loss = avg_val_loss
            torch.save(model.state_dict(), MODEL_SAVE_PATH)
            # 스케일러도 꼭 같이 저장해야 나중에 추론 가능
            joblib.dump(train_ds.x_scaler, SCALER_SAVE_PATH.replace(".pkl", "_x.pkl"))
            joblib.dump(train_ds.y_scaler, SCALER_SAVE_PATH.replace(".pkl", "_y.pkl"))

    print(f"\n✅ 학습 완료. Best Val Loss: {best_val_loss:.6f}")

    # 배포용 Tracing
    model.load_state_dict(torch.load(MODEL_SAVE_PATH))
    model.eval()
    dummy_input = torch.randn(1, SEQ_LENGTH, len(STATES)).to(device)
    traced_model = torch.jit.trace(model, dummy_input)
    traced_model.save("model/fast_resnet_robot_deploy.pt")
    print("🚀 배포용 모델 저장 완료")

if __name__ == "__main__":
    train_real_model()