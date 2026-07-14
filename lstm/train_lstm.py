import os
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset, DataLoader
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, MinMaxScaler
from sklearn.model_selection import train_test_split
import joblib

# --- 설정 (ResNet 코드와 동일하게 맞춤) ---
csv_path = "data/gtsu_augmented_dataset.csv"
MODEL_SAVE_PATH = "model/best_lstm_model.pth"
SCALER_SAVE_PATH = "model/lstm_scaler.pkl"

SEQ_LENGTH = 5      # ResNet과 동일하게 30으로 변경
BATCH_SIZE = 128     # ResNet과 동일하게 128로 변경
LR = 0.001
EPOCHS = 100

# [중요] ResNet과 동일한 입력 피처 구성
STATES = [
    # 1. 시간 정보 (Time Embedding) - LSTM에도 시간 흐름 정보는 중요함
    'episode_time', # 'dt',
    
    # 2. 센서 데이터
    'recv_plc_trolley_dir', 'recv_plc_hoist_dir',
    'recv_plc_trolley_pos', 'recv_plc_hoist_pos',
    'recv_plc_trolley_speed', 'recv_plc_hoist_speed',
    # 'acc_trolley', 'acc_hoist',

    # 3. 목표 및 오차
    'error_trolley', 'error_hoist'
]

ACTIONS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

# --- 1. LSTM 모델 정의 ---
class RobotLSTM(nn.Module):
    def __init__(self, input_dim, output_dim, hidden_dim=128, num_layers=2):
        super(RobotLSTM, self).__init__()
        # batch_first=True: 입력 텐서가 (Batch, Seq, Feature) 형태임
        self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers, batch_first=True, dropout=0.1)
        self.fc = nn.Linear(hidden_dim, output_dim)
        
    def forward(self, x):
        # x shape: (Batch, Seq, Feature)
        # LSTM 출력: out, (hn, cn)
        # out shape: (Batch, Seq, Hidden_dim)
        self.lstm.flatten_parameters() # GPU 메모리 최적화 및 경고 방지
        out, _ = self.lstm(x)
        
        # Many-to-One: 마지막 타임스텝의 결과만 사용하여 예측
        last_out = out[:, -1, :] 
        return self.fc(last_out)

# --- 2. 데이터셋 (ResNet 코드의 '안전한' 버전 사용) ---
class RobotDataset(Dataset):
    def __init__(self, df, seq_length, x_scaler=None, y_scaler=None, is_train=True):
        self.seq_length = seq_length
        
        # [핵심] 에피소드별 그룹핑 (ResNet 코드와 동일 로직)
        grouped = df.groupby('episode_id')
        
        self.X_list = []
        self.y_list = []
        
        # 스케일러 학습용 데이터 수집
        all_features = df[STATES].values
        all_targets = df[ACTIONS].values
        
        if is_train:
            self.x_scaler = StandardScaler()
            self.y_scaler = MinMaxScaler()
            self.x_scaler.fit(all_features)
            self.y_scaler.fit(all_targets)
        else:
            self.x_scaler = x_scaler
            self.y_scaler = y_scaler

        # 에피소드 경계 섞임 방지 로직
        print(f"🔄 LSTM 데이터셋 구축 중... (총 {len(grouped)} 에피소드)")
        for _, group in grouped:
            feats = group[STATES].values.astype(np.float32)
            targs = group[ACTIONS].values.astype(np.float32)
            
            feats = self.x_scaler.transform(feats)
            targs = self.y_scaler.transform(targs)
            
            if len(feats) <= seq_length:
                continue
                
            for i in range(len(feats) - seq_length):
                self.X_list.append(feats[i : i+seq_length])
                self.y_list.append(targs[i+seq_length])
            
        self.X = torch.as_tensor(np.array(self.X_list))
        self.y = torch.as_tensor(np.array(self.y_list))
        
        print(f"✅ 데이터셋 준비 완료: {self.X.shape}")
        
    def __len__(self): return len(self.X)
    def __getitem__(self, idx): return self.X[idx], self.y[idx]

def train_lstm_model():
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"🔥 LSTM Training Mode: {device}")
    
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
    
    # 모델 초기화
    model = RobotLSTM(len(STATES), len(ACTIONS)).to(device)
    
    optimizer = optim.Adam(model.parameters(), lr=LR) # LSTM은 Adam이 일반적으로 무난함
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
            
            # 스케일러 저장 (ResNet과 덮어쓰기 방지를 위해 이름 구분)
            joblib.dump(train_ds.x_scaler, SCALER_SAVE_PATH.replace(".pkl", "_x.pkl"))
            joblib.dump(train_ds.y_scaler, SCALER_SAVE_PATH.replace(".pkl", "_y.pkl"))

    print(f"\n✅ LSTM 학습 완료. Best Val Loss: {best_val_loss:.6f}")

    # 배포용 Tracing (ResNet 코드와 동일하게 추가)
    model.load_state_dict(torch.load(MODEL_SAVE_PATH))
    model.eval()
    # LSTM은 transpose가 없으므로 (1, SEQ_LENGTH, Feature) 형태 그대로 입력
    dummy_input = torch.randn(1, SEQ_LENGTH, len(STATES)).to(device)
    traced_model = torch.jit.trace(model, dummy_input)
    traced_model.save("model/lstm_robot_deploy.pt")
    print("🚀 배포용 모델(LSTM) 저장 완료")

if __name__ == "__main__":
    train_lstm_model()