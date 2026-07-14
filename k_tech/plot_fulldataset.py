import pandas as pd
import numpy as np
import glob 
import argparse 
import sys 
import matplotlib.pyplot as plt

# --- 1. (필수) 상수 정의 ---

# (시각화를 위해 STATES를 그룹별로 분리)
POS_COLS = ['plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos']
SPEED_COLS = ['plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed']
DIR_COLS = ['plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir']

# (Action 컬럼 정의)
ACTIONS = [
    'joistick_trolley', 'joistick_hoist'
]


# --- 2. 데이터 로드 및 통합 ---
def load_and_combine_data(file_pattern="plc_status_*.csv"):
    """
    폴더 내의 지정된 file_pattern과 일치하는 모든 CSV 파일을 불러와
    하나의 데이터프E레임으로 합치고 시간순으로 정렬합니다.
    (사용자님이 제공한 함수와 동일)
    """
    csv_files = glob.glob(file_pattern) 
    if not csv_files:
        print(f"오류: '{file_pattern}' 패턴의 CSV 파일을 찾을 수 없습니다.")
        return None
        
    print(f"총 {len(csv_files)}개의 파일 로드 중: {csv_files}")
    
    df_list = []
    for f in csv_files:
        try:
            df = pd.read_csv(f)
            df_list.append(df)
        except Exception as e:
            print(f"경고: {f} 파일 로드 실패: {e}")
            
    if not df_list:
        print("오류: 유효한 데이터 파일이 없습니다.")
        return None

    # 하나의 데이터프레임으로 연결
    df_raw = pd.concat(df_list, ignore_index=True)
    
    # (중요) timestamp를 기준으로 오름차순 정렬
    df_raw = df_raw.sort_values(by='timestamp').reset_index(drop=True)
    
    print(f"총 {len(df_raw)}개의 원본 데이터 포인트가 로드되었습니다.")
    return df_raw


# --- 3. [신규] 원본 데이터 시각화 함수 ---
def plot_raw_data(df):
    """
    로드된 원본 데이터(df_raw)를 사용하여
    State와 Action을 시각화합니다. (Reward, Done 없음)
    """
    print(f"총 {len(df)}개의 타임스텝에 대한 시각화 생성 중...")

    # --- 4개의 서브플롯 생성 ---
    # (Positions, Speeds, Directions, Actions)
    # (Reward는 원본 데이터에 없으므로 제외)
    fig, axes = plt.subplots(4, 1, figsize=(15, 12), sharex=True)

    # --- 플롯 1: Positions ---
    ax = axes[0]
    for col in POS_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col)
    ax.set_title("Raw States - Positions")
    ax.set_ylabel("Position (mm)")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 플롯 2: Speeds ---
    ax = axes[1]
    for col in SPEED_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col)
    ax.set_title("Raw States - Speeds")
    ax.set_ylabel("Speed")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 플롯 3: Directions ---
    ax = axes[2]
    for col in DIR_COLS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col, drawstyle='steps-post')
    ax.set_title("Raw States - Directions")
    ax.set_ylabel("Direction (-1, 0, 1)")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 플롯 4: Actions ---
    ax = axes[3]
    for col in ACTIONS:
        if col in df.columns:
            df[col].plot(ax=ax, label=col, drawstyle='steps-post')
    ax.set_title("Raw Actions")
    ax.set_ylabel("Joistick Input")
    ax.legend(loc='upper left', bbox_to_anchor=(1, 1))

    # --- 마무리 ---
    axes[-1].set_xlabel("Time Step (Raw Data Index)") # 마지막 플롯에만 x축 라벨 표시
    plt.suptitle("Raw Dataset Overview", fontsize=16, y=1.02)
    plt.tight_layout() # 플롯 간격 자동 조절
    
    print("시각화 창을 닫으면 스크립트가 종료됩니다.")
    plt.show()


# --- 메인 실행 ---
if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="전체 원본 CSV 데이터 시각화 스크립트")
    parser.add_argument(
        '-f', '--file_path', 
        type=str, 
        default="data/*.csv", # (주의) 실제 파일 경로에 맞게 수정 필요
        help="로드할 CSV 파일 패턴. (예: 'data/*.csv')"
    )
    args = parser.parse_args()

    # 1. 데이터 로드
    print(f"'{args.file_path}' 패턴으로 데이터 로드를 시작합니다...")
    df_raw = load_and_combine_data(args.file_path) 
    
    if df_raw is not None:
        # 2. (전처리 없이) 바로 시각화 함수 호출
        plot_raw_data(df_raw)
    else:
        print("데이터 로드에 실패하여 시각화를 진행할 수 없습니다.")
        sys.exit(1)