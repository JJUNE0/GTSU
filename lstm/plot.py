import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path

# 파일 경로
FILE_PATH = Path(__file__).resolve().parent / "data/gtsu_augmented_dataset.csv"

def plot_episode_analysis(episode_idx=0):
    if not FILE_PATH.exists():
        print(f"❌ 파일을 찾을 수 없습니다: {FILE_PATH}")
        return

    df = pd.read_csv(FILE_PATH)
    
    # 에피소드 필터링
    ep_ids = df['episode_id'].unique()
    if episode_idx >= len(ep_ids):
        print(f"❌ 해당 에피소드 인덱스({episode_idx})가 없습니다.")
        return
    
    target_id = ep_ids[episode_idx]
    ep_data = df[df['episode_id'] == target_id].copy().reset_index(drop=True)
    
    # [핵심 수정 1] X축을 단순 인덱스가 아닌 '실제 경과 시간'으로 설정
    if 'episode_time' in ep_data.columns:
        t = ep_data['episode_time']
        time_label = "Time (sec)"
    else:
        print("⚠️ 'episode_time' 컬럼이 없어 dt 누적합으로 대체합니다.")
        t = ep_data['dt'].cumsum()
        time_label = "Calculated Time (sec)"

    # [핵심 수정 2] 데이터 통계 출력 (dt 검증용)
    dt_stats = ep_data['dt'].describe()
    print(f"\n📊 [에피소드 {target_id} 분석]")
    print(f" - 데이터 길이: {len(ep_data)} steps")
    print(f" - 총 소요 시간: {t.iloc[-1]:.2f} sec")
    print(f" - DT(시간간격) 통계:\n   최소={dt_stats['min']:.4f}, 최대={dt_stats['max']:.4f}, 평균={dt_stats['mean']:.4f}")
    
    if dt_stats['min'] == dt_stats['max']:
        print("⚠️ 경고: dt가 고정되어 있습니다. 가변 시간 처리가 안 된 것일 수 있습니다.")
    else:
        print("✅ 확인: dt가 가변적입니다 (PLC Jitter 반영됨).")

    # 그래프 그리기 (3행 2열)
    fig, axes = plt.subplots(3, 2, figsize=(16, 12), sharex=True)
    plt.rcParams['font.size'] = 10
    
    axes_list = [('trolley', axes[:, 0]), ('hoist', axes[:, 1])]

    for axis_name, ax_col in axes_list:
        # 컬럼명
        col_pos     = f'recv_plc_{axis_name}_pos'
        col_target  = f'target_{axis_name}_pos'
        col_error   = f'error_{axis_name}'
        col_speed   = f'recv_plc_{axis_name}_speed'
        col_sent    = f'sent_{axis_name}Speed'
        col_acc     = f'acc_{axis_name}'
        
        # 방향 반영된 속도 계산
        # (주의: dir값이 1, -1이 아니라 1, 2인 경우 매핑 함수 필요하지만, 
        #  전처리된 데이터라면 이미 float 방향일 수 있음. 확인 필요)
        #  만약 전처리된 데이터에 map_direction이 적용 안됐다면 여기서 해야 함.
        #  하지만 data_processing.py에서 이미 -1.0, 1.0으로 변환했다고 가정.
        dir_val = ep_data[f'recv_plc_{axis_name}_dir']
        real_speed = ep_data[col_speed] * dir_val
        
        sent_dir = ep_data[f'sent_{axis_name}Dir']
        # sent_dir도 전처리 때 매핑했는지 확인 필요. 보통 원본은 1,2일 수 있음.
        # 시각화용 단순 처리:
        sent_speed = ep_data[col_sent] * sent_dir

        # --- [Row 1] 위치(Pos) + 목표(Target) + 오차(Error) ---
        ax = ax_col[0]
        
        ln1 = ax.plot(t, ep_data[col_pos], label='Current Pos', color='blue', linewidth=2)
        ln2 = ax.plot(t, ep_data[col_target], label='Target', color='green', linestyle='--', linewidth=2)
        ax.set_ylabel('Position (mm)', color='blue')
        ax.tick_params(axis='y', labelcolor='blue')
        ax.grid(True, alpha=0.3)
        
        ax_err = ax.twinx()
        ln3 = ax_err.plot(t, ep_data[col_error], label='Error', color='orange', linestyle=':', linewidth=2)
        ax_err.set_ylabel('Error (mm)', color='orange')
        ax_err.tick_params(axis='y', labelcolor='orange')
        ax_err.axhline(0, color='black', linewidth=0.5, alpha=0.3)

        lns = ln1 + ln2 + ln3
        labs = [l.get_label() for l in lns]
        ax.legend(lns, labs, loc='upper left')
        ax.set_title(f'{axis_name.upper()} - Position & Error')

        # --- [Row 2] 속도 (Speed) ---
        ax = ax_col[1]
        ax.plot(t, real_speed, label='Actual Speed', color='purple')
        # 명령 속도는 참고용으로만
        ax.plot(t, sent_speed, label='Cmd Speed', color='grey', linestyle='--', alpha=0.5)
        ax.set_ylabel('Speed (mm/s)')
        ax.legend(loc='upper right')
        ax.grid(True, alpha=0.3)
        ax.set_title(f'{axis_name.upper()} - Speed Profile')

        # --- [Row 3] 가속도 (Acc) ---
        ax = ax_col[2]
        if col_acc in ep_data.columns:
            ax.plot(t, ep_data[col_acc], label='Acceleration', color='crimson')
            ax.set_ylabel('Acc (mm/s²)')
            ax.axhline(0, color='black', linewidth=0.5)
            
            # [검증 포인트] 가속도가 너무 튀는지 확인하기 위해 y축 제한을 둬볼 수 있음
            # ax.set_ylim(-500, 500) 
        else:
            ax.text(0.5, 0.5, "No Acc Data", ha='center')
            
        ax.set_xlabel(time_label) # 수정된 시간 라벨 사용
        ax.legend()
        ax.grid(True, alpha=0.3)
        ax.set_title(f'{axis_name.upper()} - Acceleration')

    plt.tight_layout()
    plt.show()

if __name__ == "__main__":
    # 0번: 원본 에피소드일 확률 높음
    # 1번 이상: 증강된(Augmented) 에피소드일 확률 높음 (노이즈 확인)
    plot_episode_analysis(episode_idx=10)