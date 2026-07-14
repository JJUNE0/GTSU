import pandas as pd
import numpy as np
import sys

# --- 1. (필수) 상수 정의 ---
STATES = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed',
    'grab_angle'
]
ACTIONS = [
    'joistick_trolley', 'joistick_hoist' # 컬럼명이 joistick_... 맞는지 확인 필요 (target_... 인지)
]

# --- 2. 설정 ---
INPUT_FILE = "train/offline_rl_dataset.pkl"
OUTPUT_FILE = "train/offline_rl_dataset_augmented.pkl"

# (중요) 증강 설정
AUGMENTATION_FACTOR = 20  
NOISE_FRACTION = 0.05     

# =========================================================
# [⭐️ 핵심 수정] 노이즈를 주입할 컬럼을 직접 지정 (원하는 것만 남기세요)
# 팁: "움직이지 않는 문제" 해결을 위해 'speed'에도 노이즈를 주는 것을 추천합니다.
# =========================================================
TARGET_NOISE_COLS = [
    'plc_trolley_pos',   # 위치 흔들기
    'plc_hoist_pos',     # 위치 흔들기
    'plc_trolley_speed', # 속도 흔들기 (중요: 정지 상태 탈출 도움)
    'plc_hoist_speed',    # 속도 흔들기
    'grab_angle'
]

# --- 메인 실행 ---
if __name__ == "__main__":
    
    # --- 1. 원본 데이터 로드 ---
    try:
        df_original = pd.read_pickle(INPUT_FILE)
        # [안전장치] ACTIONS 컬럼이 실제로 있는지 확인 (가끔 target_... 과 헷갈림)
        # 만약 CSV 로드라면 object 타입 변환 등이 필요할 수 있음
    except FileNotFoundError:
        print(f"오류: '{INPUT_FILE}' 파일을 찾을 수 없습니다.")
        sys.exit(1)

    print(f"원본 데이터 로드 성공. (크기: {len(df_original)})")

    # --- 2. 노이즈 설정 계산 ---
    state_std = df_original[STATES].std()
    noise_config = {}
    
    print("\n--- [설정] 노이즈 주입 대상 및 크기 ---")
    for col in STATES:
        # [⭐️ 수정된 로직] 내가 리스트에 적은 컬럼만 노이즈 설정
        if col in TARGET_NOISE_COLS and state_std[col] > 0:
            noise_config[col] = state_std[col] * NOISE_FRACTION
            print(f"  ✅ {col}: {noise_config[col]:.4f} (표준편차의 {NOISE_FRACTION*100}%)")
        else:
            noise_config[col] = 0.0
            # print(f"  🚫 {col}: 노이즈 없음") # 너무 길어지면 주석 처리

    # --- 3. 데이터 증강 (Jitter) ---
    print(f"\n데이터 증강 시작 (원본의 {AUGMENTATION_FACTOR}배)...")
    augmented_dfs = []
    
    # (원본 데이터도 리스트에 먼저 포함시킬지 여부는 선택, 보통 합칠 때 처리함)
    
    for i in range(AUGMENTATION_FACTOR):
        if (i+1) % 5 == 0:
            print(f"  증강 중... ({i+1}/{AUGMENTATION_FACTOR})")
            
        df_new = df_original.copy()
        
        # --- (X) State 노이즈 추가 ---
        for col in STATES:
            noise_std = noise_config[col]
            if noise_std > 0:
                noise = np.random.normal(0.0, noise_std, size=len(df_new))
                df_new[col] = df_new[col] + noise
        
        # --- (Optional) Next State 노이즈 추가 ---
        # RL 학습용이면 next_state도 해줘야 하지만, 단순 BC면 필요 없을 수 있음.
        # 일단 안전하게 해둠.
        for col in STATES:
            next_col = f"next_{col}"
            if next_col in df_new.columns:
                noise_std = noise_config[col]
                if noise_std > 0:
                    noise = np.random.normal(0.0, noise_std, size=len(df_new))
                    df_new[next_col] = df_new[next_col] + noise
        
        augmented_dfs.append(df_new)

    # --- 4. 데이터 결합 및 저장 ---
    # 원본 + 증강 데이터
    df_combined = pd.concat([df_original] + augmented_dfs, ignore_index=True)
    
    # (중요) 셔플링: 학습 시 배치가 섞이도록 함
    #df_shuffled = df_combined.sample(frac=1).reset_index(drop=True)
    
    print("\n--- 증강 완료 ---")
    #print(f"원본: {len(df_original)} -> 최종: {len(df_shuffled)}")
    
    # 저장
    df_combined.to_pickle(OUTPUT_FILE)
    print(f"\n성공: '{OUTPUT_FILE}' 저장 완료.")