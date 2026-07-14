import pandas as pd
import numpy as np
from pathlib import Path
import os

# --- 설정 ---
FILE_PATH = Path(__file__).resolve().parent
INPUT_PATH = FILE_PATH / "data/gtsu_dataset.csv"
OUTPUT_PATH = FILE_PATH / "data/gtsu_augmented_dataset.csv"

# [수정] 증강 대상에 'target' 추가
AUGMENT_TARGETS = [
    'recv_plc_trolley_speed', 'recv_plc_trolley_pos',
    'recv_plc_hoist_speed', 'recv_plc_hoist_pos',
    'target_trolley_pos', 'target_hoist_pos'
]

def jittering(data, sigma=0.01):
    """센서 노이즈 추가"""
    noise = np.random.normal(loc=0., scale=sigma, size=data.shape)
    return data + noise

def scaling(data, sigma=0.1):
    """센서 게인(Gain) 변화 모사"""
    # 주의: 물리적 일관성을 위해 한 에피소드 내에서는 같은 스케일을 적용하는 것이 좋으나,
    # 지금은 각 컬럼별로 독립적인 게인을 적용함 (Domain Randomization 효과)
    factor = np.random.normal(loc=1.0, scale=sigma, size=(1, data.shape[1]))
    return data * factor

def recalculate_physics_and_error(df):
    """
    [핵심 수정] 
    1. 증강된 속도(Speed) -> 가속도(Acc) 재계산 (가변 dt 사용!)
    2. 증강된 위치(Pos) & 타겟(Target) -> 오차(Error) 재계산
    """
    # dt = 0.01  <-- [삭제] 더 이상 고정값을 쓰지 않습니다.
    window_size = 3
    
    for axis in ['trolley', 'hoist']:
        # 1. 가속도(Acc) 재계산
        col_speed = f'recv_plc_{axis}_speed'
        col_acc = f'acc_{axis}'
        
        if col_speed in df.columns:
            augmented_speed = df[col_speed]
            smooth_speed = augmented_speed.rolling(window=window_size, min_periods=1).mean()
            
            # [수정됨] 스칼라 dt가 아니라, 데이터프레임의 'dt' 컬럼으로 나눕니다.
            # fillna(0.01)은 혹시 모를 0 나누기 방지용 안전장치입니다.
            safe_dt = df['dt'].replace(0, 0.01) 
            new_acc = smooth_speed.diff() / safe_dt
            
            df[col_acc] = new_acc.fillna(0).replace([np.inf, -np.inf], 0)

        # 2. 오차(Error) 재계산 (필수!)
        col_pos = f'recv_plc_{axis}_pos'
        col_target = f'target_{axis}_pos'
        col_error = f'error_{axis}'
        
        if col_pos in df.columns and col_target in df.columns:
            df[col_error] = df[col_target] - df[col_pos]
            
    return df

def augment_dataset(df, n_copies=2):
    print(f"--- 데이터 증강 시작 (원본 에피소드 수: {df['episode_id'].nunique()}) ---")
    
    # 원본 데이터에도 'episode_time'과 'dt'가 잘 있는지 확인
    req_cols = ['dt', 'episode_time']
    if not set(req_cols).issubset(df.columns):
        print(f"❌ 필수 컬럼 누락: {req_cols}. 이전 단계(data_processing.py)를 다시 실행하세요.")
        return df

    augmented_dfs = [df.copy()]
    
    last_ep_id = df['episode_id'].max()
    if np.isnan(last_ep_id): last_ep_id = 0

    for i in range(n_copies):
        print(f"🔄 증강 복사본 생성 중... ({i+1}/{n_copies})")
        new_df = df.copy()
        
        # 1. 에피소드 ID 변경
        new_df['episode_id'] = new_df['episode_id'] + (last_ep_id + 1) * (i + 1)
        
        # 2. 벡터화 연산 (Jittering & Scaling)
        values = new_df[AUGMENT_TARGETS].values
        
        # Scaling (크기 변화): 5% 내외
        values = scaling(values, sigma=0.05)
        # Jittering (노이즈): 위치/속도에 미세한 떨림 추가
        values = jittering(values, sigma=0.05) # 0.5는 너무 클 수 있어 0.05로 조정 추천 (단위 확인 필요)
        
        new_df[AUGMENT_TARGETS] = values
        
        # 3. [중요] 물리량(Acc) 및 관계식(Error) 재계산 (가변 dt 반영)
        new_df = recalculate_physics_and_error(new_df)
        
        # 에피소드 경계(첫 행)의 가속도 튀는 것 방지
        mask_new_ep = new_df['episode_id'] != new_df['episode_id'].shift(1)
        new_df.loc[mask_new_ep, ['acc_trolley', 'acc_hoist']] = 0
        
        augmented_dfs.append(new_df)

    final_df = pd.concat(augmented_dfs, ignore_index=True)
    return final_df

if __name__ == "__main__":
    if not INPUT_PATH.exists():
        print(f"❌ 원본 데이터가 없습니다: {INPUT_PATH}")
        print("👉 data_processing.py를 먼저 실행해주세요.")
    else:
        df_raw = pd.read_csv(INPUT_PATH)
        
        # 증강 수행
        df_aug = augment_dataset(df_raw, n_copies=100) 
        
        os.makedirs(OUTPUT_PATH.parent, exist_ok=True)
        df_aug.to_csv(OUTPUT_PATH, index=False)
        
        print("-" * 50)
        print(f"✅ 증강 완료: {OUTPUT_PATH}")
        print(f"📊 원본 크기: {df_raw.shape} -> 최종 크기: {df_aug.shape}")
        print(f"📁 총 에피소드 수: {df_aug['episode_id'].nunique()}")
        print("-" * 50)