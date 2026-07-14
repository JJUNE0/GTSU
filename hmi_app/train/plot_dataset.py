import pandas as pd
import matplotlib.pyplot as plt
import sys 
import matplotlib.lines as mlines # [추가] 범례에 수동으로 라인을 추가하기 위함

# --- 1. (필수) 상수 정의 ---
# (시각화를 위해 STATES를 그룹별로 분리)
POS_COLS = ['plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos']
SPEED_COLS = ['plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed']
DIR_COLS = ['plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir']
ANGLE_COLS = ['grab_angle']

# ACTIONS = [
#     'joistick_trolley', 'joistick_hoist'
# ]

ACTIONS = ['target_trolley_speed', 'target_hoist_speed']

DATA_FILE = "train/offline_rl_dataset.pkl" # 불러올 파일 이름


def plot_rl_dataset_with_episodes(df): # [수정] 함수 이름 변경
    """
    로드된 RL 데이터셋을 시각화하고,
    'done=1'인 지점에 에피소드 경계선(수직 점선)을 그립니다.
    """
    print(f"총 {len(df)}개의 타임스텝에 대한 시각화 생성 중...")

    # --- [추가] 'done=1'인 지점의 인덱스를 찾습니다. ---
    # 이 인덱스 위치에 수직선을 그릴 것입니다.
    done_indices = df[df['done'] == 1].index
    num_episodes = len(done_indices)
    print(f"총 {num_episodes}개의 에피소드 경계선(done=1)을 감지했습니다.")

    # --- 5개의 서브플롯 생성 ---
    fig, axes = plt.subplots(5, 1, figsize=(15, 15), sharex=True)

    # --- 플롯 1: Positions ---
    ax = axes[0]
    for col in POS_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col)
    ax.set_title("States - Positions (s_t)")
    ax.set_ylabel("Position (mm)")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 플롯 2: Speeds ---
    ax = axes[1]
    for col in SPEED_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col)
    ax.set_title("States - Speeds (s_t)")
    ax.set_ylabel("Speed")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 플롯 3: Directions ---
    ax = axes[2]
    for col in DIR_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col, drawstyle='steps-post')
    ax.set_title("States - Directions (s_t)")
    ax.set_ylabel("Direction (-1, 0, 1)")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 플롯 4: Actions ---
    ax = axes[3]
    for col in ACTIONS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col, drawstyle='steps-post')
    ax.set_title("Actions (a_t)")
    ax.set_ylabel("Joistick Input")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))
    
        # --- 플롯 4: Actions ---
    ax = axes[4]
    for col in ANGLE_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col, drawstyle='steps-post')
    ax.set_title("Grap Angle")
    ax.set_ylabel("Grap Angle")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    

    # # --- 플롯 5: Reward ---
    # ax = axes[4]
    # if 'reward' in df.columns:
    #     df['reward'].plot(ax=ax, label='reward', color='green') # [수정] reward 색상 변경
    # ax.set_title("Reward (r_t)")
    # ax.set_ylabel("Reward Value")
    # ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- [추가] 모든 서브플롯에 경계선(수직선) 그리기 ---
    for ax in axes.flat: # .flat으로 5개 축 모두 순회
        for idx in done_indices:
            # axvline: 수직선(Vertical Line)을 그립니다.
            ax.axvline(x=idx, color='red', linestyle='--', linewidth=0.8, alpha=0.7)
    
    # [추가] 범례에 'Episode End' 라인 수동 추가 (마지막 플롯)
    red_line = mlines.Line2D([], [], color='red', linestyle='--', 
                             linewidth=0.8, label='Episode End (done=1)')
    # 기존 범례 핸들 가져오기
    handles, labels = axes[4].get_legend_handles_labels() 
    handles.append(red_line) # 새 핸들 추가
    axes[4].legend(handles=handles, loc='upper left', bbox_to_anchor=(1, 1))


    # --- 마무리 ---
    axes[-1].set_xlabel("Time Step (Index)") 
    plt.suptitle(f"Offline RL Dataset Overview (Total {num_episodes+1} Episodes)", 
                 fontsize=16, y=1.02) # [수정] 에피소드 개수 표시
    plt.tight_layout() 
    
    print("시각화 창을 닫으면 스크립트가 종료됩니다.")
    plt.show()


# --- 메인 실행 ---
if __name__ == "__main__":
    
    # 1. 데이터 로드
    try:
        print(f"'{DATA_FILE}' 파일 로드 중...")
        df_rl = pd.read_pickle(DATA_FILE)
    except FileNotFoundError:
        print(f"오류: '{DATA_FILE}' 파일을 찾을 수 없습니다.")
        print("데이터 전처리 스크립트를 먼저 실행하여 .pkl 파일을 생성해야 합니다.")
        sys.exit(1) 
    except Exception as e:
        print(f"파일 로드 중 알 수 없는 오류 발생: {e}")
        sys.exit(1)
        
    print("데이터 로드 성공.")
    
    # 2. 시각화 함수 호출
    plot_rl_dataset_with_episodes(df_rl) # [수정] 변경된 함수 호출