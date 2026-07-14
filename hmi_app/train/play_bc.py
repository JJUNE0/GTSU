import pandas as pd
import numpy as np
import sys
import joblib # 모델 로드
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import argparse # [추가] 인자 파싱을 위함
import os # [추가] results 폴더 생성을 위함

# --- 1. (필수) 상수 정의 (훈련 스크립트와 동일해야 함) ---
STATES = [
   # 'plc_trolley_dir', #'plc_hoist_dir', 
    'plc_trolley_pos', #'plc_hoist_pos', 
    'plc_trolley_speed',# 'plc_hoist_speed', 
    'grab_angle'
]
# ACTIONS = [
#     'joistick_trolley', 'joistick_hoist'
# ]

ACTIONS = ['target_trolley_speed', 'target_hoist_speed']
PRED_ACTIONS = ['pred_target_trolley_speed', 'pred_target_hoist_speed']
# (검증) 원본 데이터셋을 사용하여 비교
DATA_FILE = "train/offline_rl_dataset.pkl" 

# (모델/스케일러 경로) 훈련 스크립트와 동일하게
MODEL_PREFIX = "model_random_forest"
SCALER_PREFIX = "scaler_random_forest"

FORMAT = ".joblib"

SAVE_DIR = "results" # [신규] 플롯을 저장할 폴더

# --- [수정] 2. 시각화 함수 (파일 저장 기능 추가) ---
def plot_action_comparison(df_compare, done_indices, title, save_filename):
    """
    실제 Action과 예측된 Action을 비교하여 시각화하고,
    plt.show() 대신 save_filename으로 저장합니다.
    """
    print(f"시각화 생성 중... -> {save_filename}")
    
    num_episodes = len(done_indices)

    fig, axes = plt.subplots(2, 1, figsize=(16, 10), sharex=True)
    # [수정] 인자로 받은 title 사용
    fig.suptitle(f"{title}\n(Total {num_episodes} Episodes)", fontsize=16, y=1.02)

    # --- 플롯 1: Trolley Action 비교 ---
    ax = axes[0]
    df_compare[ACTIONS[0]].plot(
        ax=ax, label='Actual (Expert)', drawstyle='steps-post', 
        linewidth=1.5, color='blue'
    )
    df_compare[PRED_ACTIONS[0]].plot(
        ax=ax, label='Predicted (BC Model)', 
        linewidth=1.0, color='red', alpha=0.8
    )
    ax.set_title("Trolley Action Comparison")
    ax.set_ylabel("Joistick Value")
    
    # --- 플롯 2: Hoist Action 비교 ---
    ax = axes[1]
    df_compare[ACTIONS[1]].plot(
        ax=ax, label='Actual (Expert)', drawstyle='steps-post', 
        linewidth=1.5, color='blue'
    )
    df_compare[PRED_ACTIONS[1]].plot(
        ax=ax, label='Predicted (BC Model)', 
        linewidth=1.0, color='red', alpha=0.8
    )
    ax.set_title("Hoist Action Comparison")
    ax.set_ylabel("Joistick Value")
    ax.set_xlabel("Time Step (Index)")

    # --- 범례 및 'done' 경계선 ---
    red_line = mlines.Line2D([], [], color='gray', linestyle='--', label='Episode End (done=1)')
    for ax in axes:
        for idx in done_indices:
            ax.axvline(x=idx, color='gray', linestyle='--', linewidth=0.7, alpha=0.7)
        
        handles, labels = ax.get_legend_handles_labels()
        handles.append(red_line) 
        ax.legend(handles=handles, loc='upper left', bbox_to_anchor=(1, 1))

    plt.tight_layout(rect=[0, 0, 1, 1]) 
    
    # --- [수정] plt.show() 대신 plt.savefig() ---
    # plt.show()
    plt.savefig(save_filename, bbox_inches='tight') # Figure를 파일로 저장
    print(f"플롯이 '{save_filename}'에 저장되었습니다.")
    plt.close(fig) # 메모리 해제를 위해 Figure 닫기


# --- 메인 실행 ---
if __name__ == "__main__":

    print(f"--- 테스트 시작 ---")

    model_path = MODEL_PREFIX + FORMAT
    scaler_path = SCALER_PREFIX  + FORMAT

    # [신규] 저장할 플롯 파일 이름 및 폴더 생성
    os.makedirs(SAVE_DIR, exist_ok=True) # 'results/' 폴더가 없으면 생성
    save_plot_file = os.path.join(SAVE_DIR, f"eval.png")


    # --- 3. 데이터 및 모델 로드 ---
    print("\n--- 3. 데이터 및 모델 로드 ---")
    try:
        # (검증 데이터는 항상 원본 .pkl 사용)
        df_rl = pd.read_pickle(DATA_FILE) 
        model = joblib.load(model_path)
        scaler = joblib.load(scaler_path)
    except FileNotFoundError as e:
        print(f"오류: 필수 파일({e.filename})을 찾을 수 없습니다.")
        print(f"  - 시도한 모델 경로: {model_path}")
        print(f"  - 시도한 스케일러 경로: {scaler_path}")
        print("train_bc.py를 먼저 실행하여 해당 인자로 모델을 생성해야 합니다.")
        sys.exit(1)
    
    # (중요) 플롯을 위해 인덱스를 0부터 재설정
    df_rl = df_rl.reset_index(drop=True)
    print(f"'{DATA_FILE}', '{model_path}', '{scaler_path}' 로드 성공.")
    # --- 4. (핵심) 전체 데이터에 대한 예측 수행 ---
    print("\n--- 4. 전체 State 시퀀스에 대한 Action 예측 중 ---")
    
    X_real = df_rl[STATES]
    print(f"input data : {X_real}")
    # X_real["plc_trolley_dir"] = 0
    # X_real["plc_trolley_speed"] = 0
    
    X_real_scaled = scaler.transform(X_real)
    y_pred_array = model.predict(X_real_scaled)
    
    df_pred = pd.DataFrame(
        y_pred_array, 
        columns=[f"pred_{col}" for col in ACTIONS], 
        index=df_rl.index
    )
    df_compare = pd.concat([df_rl[ACTIONS], df_pred], axis=1)
    print("예측 완료.")

    # --- 5. 시각화 (저장) ---
    done_indices = df_rl[df_rl['done'] == 1].index
    
    plot_action_comparison(
        df_compare, 
        done_indices,
        title=f"BC Model Prediction vs. Actual ",
        save_filename=save_plot_file
    )