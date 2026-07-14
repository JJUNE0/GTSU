import pandas as pd
import numpy as np
import glob 
import argparse 
import sys # [추가] 오류 시 종료를 위함

# (상수 정의: STATES, ACTIONS ... )
STATES = [
    'plc_trolley_dir',   'plc_hoist_dir',   'plc_gantry_dir',
    'plc_trolley_pos',   'plc_hoist_pos',   'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed'
]

# ACTIONS = [
#     'joistick_trolley', 'joistick_hoist'
# ]

ACTIONS = ['target_trolley_speed', 'target_hoist_speed']


def load_and_combine_data(file_pattern="plc_status_*.csv"):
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
    df_raw = pd.concat(df_list, ignore_index=True)
    df_raw = df_raw.sort_values(by='timestamp').reset_index(drop=True)
    print(f"총 {len(df_raw)}개의 데이터 포인트가 로드되었습니다.")
    return df_raw

def preprocess_joystick_to_speed(df_raw, trolley_speed_constant=13.0, hoist_speed_constant=13.0):
    print("조이스틱 코드를 실제 속도(mm/s)로 선변환 중...")
    
    # 1. Trolley 변환
    if 'joistick_trolley' in df_raw.columns:
        # 10의 자리 (방향)와 1의 자리 (속도) 분리
        direction = (df_raw['joistick_trolley'] // 10).astype(int)
        speed_step = (df_raw['joistick_trolley'] % 10).astype(int)
        
        # 1 (전진) -> +1
        # 2 (후진) -> -1
        # 0 (정지) -> 0
        dir_multiplier = np.where(direction == 1, 1, np.where(direction == 2, -1, 0))
        
        # 새로운 'target_trolley_speed' 컬럼 생성
        df_raw['target_trolley_speed'] = (speed_step * trolley_speed_constant) * dir_multiplier
    
    # 2. Hoist 변환
    if 'joistick_hoist' in df_raw.columns:
        direction = (df_raw['joistick_hoist'] // 10).astype(int)
        speed_step = (df_raw['joistick_hoist'] % 10).astype(int)
        dir_multiplier = np.where(direction == 1, 1, np.where(direction == 2, -1, 0))
        
        # (가정: Hoist도 동일한 상수를 사용)
        df_raw['target_hoist_speed'] = (speed_step * hoist_speed_constant) * dir_multiplier

    print("선변환 완료.")
    return df_raw

def fix_joystick_bug(df):
    df = df.copy()

    # 두 조이스틱 값이 같고, 실제 속도가 다른 경우만 버그 후보
    same_joy_diff_speed = (
        (df["joistick_trolley"] == df["joistick_hoist"]) &
        (df["plc_trolley_speed"] != df["plc_hoist_speed"])
    )

    # 1) hoist만 움직인 상황: trolley 속도 0, hoist 속도 != 0
    mask_hoist_only = (
        same_joy_diff_speed &
        (df["plc_trolley_speed"] == 0) &
        (df["plc_hoist_speed"] != 0) &
        (df["joistick_trolley"] != 0)
    )
    df.loc[mask_hoist_only, "joistick_trolley"] = 0

    # 2) trolley만 움직인 상황(반대 케이스도 일반화하고 싶으면)
    mask_trolley_only = (
        same_joy_diff_speed &
        (df["plc_trolley_speed"] != 0) &
        (df["plc_hoist_speed"] == 0) &
        (df["joistick_hoist"] != 0)
    )
    df.loc[mask_trolley_only, "joistick_hoist"] = 0

    return df
# --- 3. [핵심 수정] "상태 머신" 기반 에피소드 필터링 ---

def identify_episodes(df, episode_end_condition, window_size = 8):

    print("'ACTIVE' (활성) / 'IDLE' (휴지) 상태 머신 기반 에피소드 분리 중...")

    zero_mask = (df[episode_end_condition] == 0).all(axis=1)
    
    group_id = (zero_mask != zero_mask.shift()).cumsum()

    df["zero_run_len"] = zero_mask.groupby(group_id).cumsum()

    df["episode_end"] = ((zero_mask) & (df["zero_run_len"] == window_size)).astype(int)
    df["episode_id"] = df["episode_end"].cumsum()
    
    return df

def trim_idle_after_window(df, episode_end_condition, window_size=15):
    """
    identify_episodes 결과(상태/액션 시퀀스)를 기준으로,
    - 초기 IDLE 구간은 그대로 두고,
    - 이후 IDLE 구간에서는 앞의 window_size개만 남기고
      나머지 0 상태 행들을 삭제한다.
    """
    df = df.copy()

    # 두 액션 모두 0인 지점
    zero_mask = (df[episode_end_condition] == 0).all(axis=1)

    # True/False 패턴이 바뀔 때마다 group_id 증가
    group_id = (zero_mask != zero_mask.shift()).cumsum()
    df["_zero_group_id"] = group_id

    to_drop = np.zeros(len(df), dtype=bool)

    # zero_mask == True 인 그룹들만 본다
    zero_group_ids = df.loc[zero_mask, "_zero_group_id"].unique()

    for gid in zero_group_ids:
        idxs = np.where(group_id == gid)[0]  # 이 그룹에 속한 인덱스들
        if len(idxs) <= window_size:
            # 전체 길이가 window_size 이하인 IDLE 구간은 손대지 않음
            continue

        start = idxs[0]
        # 앞쪽에 한 번이라도 ACTIVE(= zero_mask False)가 있었는지 확인
        has_active_before = (~zero_mask).iloc[:start].any()

        if not has_active_before:
            # 데이터 맨 앞의 초기 IDLE 구간이면, 길어도 건드리지 않음
            continue

        # 여기까지 왔으면: "에피소드 사이"의 긴 IDLE 구간
        # -> 앞의 window_size개는 두고, 그 이후는 삭제
        extra_idxs = idxs[window_size:]
        to_drop[extra_idxs] = True

    df_trimmed = df.loc[~to_drop].drop(columns=["_zero_group_id"]).reset_index(drop=True)
    return df_trimmed
# --- 4. 보상 함수 정의 ---
# (변경 없음)
def calculate_rewards(df):
    print("사용자 정의 보상 함수(calculate_rewards) 실행 중...")
    r_t = pd.Series(0.0, index=df.index)
    r_t.name = 'reward'
    return r_t

def create_rl_dataset(df, state_cols, action_cols, reward_series):
    print("RL 튜플 (s_t, a_t, r_t, s_t+1, d_t) 생성 중...")
    
    s_t = df[state_cols]
    a_t = df[action_cols]
    r_t = reward_series
    
    next_state_cols = [f"next_{col}" for col in state_cols]
    s_t_plus_1 = s_t.shift(-1)
    s_t_plus_1.columns = next_state_cols
    
    # (핵심) episode_id가 다음 행과 달라지면 'done=1'
    d_t = (df['episode_id'] != df['episode_id'].shift(-1)).astype(bool)
    d_t.name = 'done'

    df_final = pd.concat([s_t, a_t, r_t, s_t_plus_1, d_t], axis=1)
    df_final[next_state_cols] = df_final[next_state_cols].fillna(0.0)
    df_final['done'] = df_final['done'].astype(int)
    
    return df_final

if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="오프라인 RL 데이터셋 전처리 스크립트")
    parser.add_argument(
        '-f', '--file_path', 
        type=str, 
        default="data/*.csv",
        help="로드할 CSV 파일 패턴. (예: 'data/*.csv')"
    )
    args = parser.parse_args()

    print(f"'{args.file_path}' 패턴으로 데이터 로드를 시작합니다...")
    df_raw = load_and_combine_data(args.file_path) 
    
    if df_raw is None:
        sys.exit(1) # 데이터 로드 실패 시 종료
    
    df_raw = fix_joystick_bug(df_raw)
    df_raw = preprocess_joystick_to_speed(df_raw)
    
    
    EPISODE_END_CONDITION_COLS = [
        'target_trolley_speed', 'target_hoist_speed',
        'plc_trolley_dir', 'plc_hoist_dir'
    ]
    
    # 1차: 원본 전체에 대해 에피소드 종료 기준 계산 (필요하다면)
    df_with_eps = identify_episodes(
        df_raw,
        EPISODE_END_CONDITION_COLS,
        window_size=8,
    )

    # 2) episode 정보 기준으로, 0이 길게 이어지는 구간에서
    #    window_size 이후의 0들만 trim
    df_trimmed = trim_idle_after_window(
        df_with_eps,
        EPISODE_END_CONDITION_COLS,
        window_size=8,
    )

    df_active_episodes = df_trimmed

    reward_series = calculate_rewards(df_active_episodes)
    df_rl_dataset = create_rl_dataset(
        df_active_episodes,
        STATES,
        ACTIONS,
        reward_series
    )
    
    if df_rl_dataset.empty:
        print("오류: 최종 RL 데이터셋이 비어있습니다. (에피소드 길이가 너무 짧을 수 있습니다)")
    else:
        # 6단계: 결과 확인 및 저장
        print("\n--- 최종 가공 데이터 (처음 5줄) ---")
        print(df_rl_dataset.head())
        print("\n--- 최종 가공 데이터 (정보) ---")
        df_rl_dataset.info()
        
        # 7단계: 파일로 저장
        output_filename = "offline_rl_dataset.pkl"
        df_rl_dataset.to_pickle(output_filename)
        print(f"\n성공: 최종 데이터셋이 '{output_filename}' 파일로 저장되었습니다.")