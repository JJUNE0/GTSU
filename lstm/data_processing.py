import sys
import os
from pathlib import Path
import pandas as pd
import numpy as np

# --- 경로 설정 ---
FILE_PATH = Path(__file__).resolve().parent
DATA_DIR = FILE_PATH / "data/test_results" 
OUTPUT_PATH = FILE_PATH / "data/gtsu_dataset.csv" 

# 기본 입력 컬럼
INPUT_FEATURES = [
    'recv_plc_trolley_dir', 'recv_plc_trolley_speed', 'recv_plc_trolley_pos',
    'recv_plc_hoist_dir', 'recv_plc_hoist_speed', 'recv_plc_hoist_pos'
]

# 출력(정답) 컬럼
OUTPUT_LABELS = [
    'sent_trolleyDir', 'sent_trolleySpeed',
    'sent_hoistDir', 'sent_hoistSpeed'
]

def map_direction(val):
    if val == 1: return 1.0
    if val == 2: return -1.0
    return 0.0

def preprocess_lstm_data():
    print("--- [전처리] 마지막 위치를 목표로 설정 (Hindsight Labeling) ---")
    
    csv_files = list(DATA_DIR.glob("*.csv"))
    if not csv_files:
        print("❌ CSV 파일이 없습니다.")
        return

    df_list = []
    for f in csv_files:
        try:
            _df = pd.read_csv(f)
            if _df.empty or not set(INPUT_FEATURES).issubset(_df.columns):
                continue
            df_list.append(_df)
        except Exception as e:
            print(f"⚠️ 파일 로드 에러 ({f.name}): {e}")

    if not df_list:
        print("❌ 유효한 데이터가 없습니다.")
        return

    # 1. 데이터 병합
    df = pd.concat(df_list, ignore_index=True)
    
    # 2. 데이터 타입 강제 변환 (String -> Float) 및 정제
    print("🔧 데이터 타입 정리 중...")
    cols_to_convert = ['timestamp'] + INPUT_FEATURES + OUTPUT_LABELS
    for col in cols_to_convert:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
            
    df = df.dropna().reset_index(drop=True)

    # 3. 타임스탬프 정렬 및 에피소드 분리
    if 'timestamp' in df.columns:
        df = df.sort_values('timestamp').reset_index(drop=True)
        
        # 실제 시간 차이 계산 (평균 내지 않음!)
        df['dt_raw'] = df['timestamp'].diff().fillna(0.0)
        
        # 튀는 값(Outlier)이나 첫 데이터 처리
        # PLC 특성상 dt가 음수거나 너무 크면(패킷 로스) 0.01 등 기본값으로 클리핑하는 것은 허용됨
        df['dt'] = df['dt_raw'].apply(lambda x: 0.0 if x <= 0 else x) 
        
        # 에피소드 분리 (1초 이상 끊기면 새 에피소드)
        df['episode_id'] = (df['dt'] > 1.0).cumsum()
        
        # [중요] 에피소드별 시작 시간(t=0)으로 초기화한 '경과 시간' 생성
        # 이렇게 하면 각 에피소드는 0.0초부터 시작해서 실제 흐른 시간만큼 증가함
        df['episode_time'] = df.groupby('episode_id')['dt'].cumsum() - df.groupby('episode_id')['dt'].transform('first')
        
        df['done'] = (df['episode_id'] != df['episode_id'].shift(-1)).astype(int)
    else:
        df['episode_id'] = 0
        df['dt'] = 0.1
        df['episode_time'] = df.index * 0.1 # 타임스탬프 없으면 인덱스 기준 생성

    # ==============================================================================
    # [핵심] 목표(Target) 및 거리 오차(Error) 생성
    # ==============================================================================
    print("🎯 목표(Target) 설정 중...")

    # Trolley
    df['target_trolley_pos'] = df.groupby('episode_id')['recv_plc_trolley_pos'].transform('last')
    df['error_trolley'] = df['target_trolley_pos'] - df['recv_plc_trolley_pos']

    # Hoist
    df['target_hoist_pos'] = df.groupby('episode_id')['recv_plc_hoist_pos'].transform('last')
    df['error_hoist'] = df['target_hoist_pos'] - df['recv_plc_hoist_pos']
    
    # 4. 방향 데이터 정규화
    dir_cols = [c for c in df.columns if 'Dir' in c or 'dir' in c]
    for col in dir_cols:
        df[col] = df[col].apply(map_direction)

    # 5. 가속도(Acc) 계산
    print("⚙️ 가속도(Acceleration) 계산 중...")
    window_size = 3
    for axis in ['trolley', 'hoist']:
        col_speed = f'recv_plc_{axis}_speed'
        if col_speed in df.columns:
            smooth_speed = df[col_speed].rolling(window=window_size, min_periods=1).mean()
            df[f'acc_{axis}'] = smooth_speed.diff() / df['dt']
            
            mask_new_ep = df['episode_id'] != df['episode_id'].shift(1)
            df.loc[mask_new_ep, f'acc_{axis}'] = 0
            df[f'acc_{axis}'] = df[f'acc_{axis}'].fillna(0).replace([np.inf, -np.inf], 0)

    # 6. 결측치 제거
    df = df.dropna().reset_index(drop=True)

    # 7. 저장 (수정됨: target 컬럼 추가)
    cols_to_save = [
        'timestamp', 'episode_id', 'done', 'dt', 'episode_time',
        # 입력용
        'recv_plc_trolley_dir', 'recv_plc_trolley_speed', 'recv_plc_trolley_pos',
        'recv_plc_hoist_dir', 'recv_plc_hoist_speed', 'recv_plc_hoist_pos',
        'acc_trolley', 'acc_hoist',
        # 오차 및 타겟 (시각화를 위해 target도 저장 필수!)
        'error_trolley', 'error_hoist', 
        'target_trolley_pos', 'target_hoist_pos', # <--- [추가됨]
        # 출력(정답)용
        'sent_trolleyDir', 'sent_trolleySpeed', 'sent_hoistDir', 'sent_hoistSpeed'
    ]
    
    final_cols = [c for c in cols_to_save if c in df.columns]
    df_final = df[final_cols]
    
    os.makedirs(OUTPUT_PATH.parent, exist_ok=True)
    df_final.to_csv(OUTPUT_PATH, index=False)
    
    print("-" * 50)
    print(f"✅ 전처리 완료")
    print(f"📄 저장 경로: {OUTPUT_PATH}")
    print(f"📊 데이터 크기: {df_final.shape}")
    print(f"🎯 저장된 컬럼 확인: target_trolley_pos, target_hoist_pos 포함됨")
    print("-" * 50)

if __name__ == "__main__":
    preprocess_lstm_data()