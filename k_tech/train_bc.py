import argparse

import pandas as pd
import numpy as np
import sys
import joblib # [신규] 모델 저장을 위한 라이브러리
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.neural_network import MLPRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error

# --- 1. (필수) 상수 정의 (전처리 스크립트와 동일해야 함) ---
STATES = [
    'plc_trolley_dir',   'plc_hoist_dir',   
    'plc_trolley_pos',   'plc_hoist_pos',   
    'plc_trolley_speed', 'plc_hoist_speed', 
]

# ACTIONS = [
#     'joistick_trolley', 'joistick_hoist'
# ]

ACTIONS = ['target_trolley_speed', 'target_hoist_speed']

DATA_FILE = "offline_rl_dataset.pkl" # 불러올 학습 데이터
MODEL_FILE = "model/bc_model_"       # 저장할 모델 이름
SCALER_FILE = "model/scaler_"      # (중요) 저장할 스케일러 이름

AUGMENTED_DATA_FILE = "offline_rl_dataset_augmented.pkl" # 불러올 학습 데이터
AUGMENTED_MODEL_FILE = "model/bc_model_aug_"       # 저장할 모델 이름
AUGMENTED_SCALER_FILE = "model/scaler_aug_"      # (중요) 저장할 스케일러 이름

FORMAT = ".joblib"

# --- 메인 실행 ---
if __name__ == "__main__":

    parser = argparse.ArgumentParser(description="오프라인 RL 데이터셋 전처리 스크립트")
    parser.add_argument(
        '-m', '--model', 
        type=str, 
        default="random_forest",
        help="mlp, random_forest ..."
    )
    parser.add_argument(
        '-d', '--data_augmentation', 
        action='store_true', # [수정] type=bool 대신 action='store_true' 사용
        help="모델이 증강 데이터로 학습되었는지 여부 (플래그 사용 시 True)"
    )
    args = parser.parse_args()

    if args.data_augmentation:
        DATA_FILE = AUGMENTED_DATA_FILE

    # --- 1. 데이터 로드 ---
    try:
        print(f"'{DATA_FILE}' 파일 로드 중...")
        df_rl = pd.read_pickle(DATA_FILE)
    except FileNotFoundError:
        print(f"오류: '{DATA_FILE}' 파일을 찾을 수 없습니다.")
        print("데이터 전처리 스크립트(process_data.py)를 먼저 실행해야 합니다.")
        sys.exit(1)

    print(f"총 {len(df_rl)}개의 데이터로 BC 모델 훈련 시작...")

    # --- 2. 입력(X)과 정답(y) 분리 ---
    X = df_rl[STATES]
    y = df_rl[ACTIONS]

    print("State 데이터 스케일링 중 (StandardScaler)...")
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # --- 4. 훈련 / 테스트 데이터 분리 ---
    X_train, X_test, y_train, y_test = train_test_split(
        X_scaled, y, test_size=0.2, random_state=42
    )
    print(f"훈련 데이터 {len(X_train)}개, 테스트 데이터 {len(X_test)}개로 분리됨.")

    if args.model == 'mlp':
        print("MLP 모델 훈련 시작...")
        model = MLPRegressor(
            hidden_layer_sizes=(64, 32), # (간단한 2중 레이어)
            activation='relu',
            solver='adam',
            max_iter=500,
            early_stopping=True, # 과적합 방지
            random_state=42,
            verbose=True
        )
    elif args.model == 'random_forest':
        print("RandomForest 모델 훈련 시작...")
        # n_estimators: 나무(결정 트리)의 개수. 데이터가 적으니 너무 많을 필요 없음.
        model = RandomForestRegressor(
            n_estimators=100,       # 나무 100그루
            random_state=42,
            max_depth=10,           # 너무 깊게 학습하지 않도록 (과적합 방지)
            n_jobs=-1               # CPU 코어 모두 사용
        )

    # --- 6. 모델 훈련 ---
    model.fit(X_train, y_train)

    # --- 7. 모델 평가 (MSE) ---
    print("\n--- 훈련 완료 ---")
    y_pred = model.predict(X_test)
    
    # Mean Squared Error (평균 제곱 오차)
    # (이 값이 0에 가까울수록 전문가의 행동을 잘 모방하는 것입니다)
    mse = mean_squared_error(y_test, y_pred)
    print(f"모델 평가 (전체 MSE): {mse:.4f}")
    
    # Action별 MSE
    mse_trolley = mean_squared_error(y_test[ACTIONS[0]], y_pred[:, 0])
    mse_hoist = mean_squared_error(y_test[ACTIONS[1]], y_pred[:, 1])
    
    print(f" - Trolley MSE: {mse_trolley:.4f}")
    print(f" - Hoist MSE:   {mse_hoist:.4f}")

    if args.data_augmentation:
        MODEL_FILE = AUGMENTED_MODEL_FILE
        SCALER_FILE = AUGMENTED_SCALER_FILE
    
    joblib.dump(model, MODEL_FILE + args.model + FORMAT)
    joblib.dump(scaler, SCALER_FILE + args.model + FORMAT)
    
    print(f"\n성공: 모델이 '{MODEL_FILE + args.model + FORMAT}'로 저장되었습니다.")
    print(f"성공: 스케일러가 '{SCALER_FILE + args.model + FORMAT}'로 저장되었습니다.")