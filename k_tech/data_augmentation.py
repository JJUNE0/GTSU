import pandas as pd
import numpy as np
import sys

# --- 1. (필수) 상수 정의 (전처리 스크립트와 동일해야 함) ---
STATES = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed'
]
ACTIONS = [
    'joistick_trolley', 'joistick_hoist'
]

# --- 2. 설정 ---
INPUT_FILE = "offline_rl_dataset.pkl"
OUTPUT_FILE = "offline_rl_dataset_augmented.pkl" # [신규] 저장할 증강 데이터 파일

# (중요) 증강 설정
AUGMENTATION_FACTOR = 20  # 원본 데이터 1개당 몇 개의 "가짜" 데이터를 만들 것인가? (20배)
NOISE_FRACTION = 0.05     # State 표준편차의 몇 %를 노이즈 크기로 사용할 것인가? (5%)


# --- 메인 실행 ---
if __name__ == "__main__":
    
    # --- 1. 원본 데이터 로드 ---
    try:
        df_original = pd.read_pickle(INPUT_FILE)
    except FileNotFoundError:
        print(f"오류: '{INPUT_FILE}' 파일을 찾을 수 없습니다.")
        print("데이터 전처리 스크립트(process_data.py)를 먼저 실행해야 합니다.")
        sys.exit(1)

    print(f"원본 데이터 로드 성공. (크기: {len(df_original)})")

    # --- 2. (핵심) 노이즈 수준(Standard Deviation) 계산 ---
    # 각 State 컬럼의 표준편차를 계산
    state_std = df_original[STATES].std()
    noise_config = {}
    
    print("--- 적용될 노이즈 수준 (표준편차 * 5%) ---")
    for col in STATES:
        # 'dir' 같은 범주형 컬럼이나 'gantry'처럼 안 움직이는 컬럼엔 노이즈 X
        if 'dir' in col or 'gantry' in col or state_std[col] == 0:
            noise_config[col] = 0.0
        else:
            # (예: Trolley Pos의 표준편차가 100이면, 노이즈 표준편차는 5 (100*0.05))
            noise_config[col] = state_std[col] * NOISE_FRACTION
        
        if noise_config[col] > 0:
            print(f"  [{col}]: {noise_config[col]:.4f}")

    # --- 3. 데이터 증강 (Jitter) ---
    print(f"\n데이터 증강 시작 (원본의 {AUGMENTATION_FACTOR}배)...")
    augmented_dfs = []
    for i in range(AUGMENTATION_FACTOR):
        # (진행률 표시)
        if (i+1) % 5 == 0:
            print(f"  증강 중... ({i+1}/{AUGMENTATION_FACTOR})")
            
        # 원본 복사
        df_new = df_original.copy()
        
        # --- (X) State에 노이즈 추가 ---
        for col in STATES:
            noise_std = noise_config[col]
            if noise_std > 0:
                # 정규분포(가우시안) 노이즈 생성
                noise = np.random.normal(0.0, noise_std, size=len(df_new))
                df_new[col] = df_new[col] + noise
        
        # --- (y) Action은 그대로 둠 ---
        # (중요) s_{t+1} (next_state)에도 노이즈를 추가해야 함
        next_state_cols = [f"next_{col}" for col in STATES]
        for col in STATES:
            next_col = f"next_{col}"
            noise_std = noise_config[col]
            
            if noise_std > 0 and next_col in df_new.columns:
                noise = np.random.normal(0.0, noise_std, size=len(df_new))
                df_new[next_col] = df_new[next_col] + noise
        
        augmented_dfs.append(df_new)

    # --- 4. 데이터 결합 및 저장 ---
    # (원본 데이터 1개 + 증강된 데이터 20개)
    df_combined = pd.concat([df_original] + augmented_dfs, ignore_index=True)
    
    # (매우 중요) 데이터를 무작위로 섞어줌
    df_shuffled = df_combined.sample(frac=1).reset_index(drop=True)
    
    print("\n--- 증강 완료 ---")
    print(f"원본 데이터 크기: {len(df_original)}")
    print(f"최종 증강 데이터 크기: {len(df_shuffled)}")
    
    # 새 파일로 저장
    df_shuffled.to_pickle(OUTPUT_FILE)
    print(f"\n성공: 증강된 데이터가 '{OUTPUT_FILE}' 파일로 저장되었습니다.")