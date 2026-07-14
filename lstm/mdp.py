# mdp.py

# 모델의 입력 (PLC로부터 받은 실제 데이터)
# 반드시 학습 시 사용한 컬럼명과 일치해야 합니다.
STATES = [
    'recv_plc_trolley_pos', 
    'recv_plc_hoist_pos', 
    'recv_plc_trolley_speed', 
    'recv_plc_hoist_speed',
    'recv_plc_trolley_dir', 
    'recv_plc_hoist_dir'
]

# 모델의 출력 (PLC로 보낼 제어 지령)
# 아까 발생한 mismatch 에러(output size 4)를 해결하기 위해 4개로 맞춥니다.
ACTIONS = [
    'sent_trolleyDir', 
    'sent_trolleySpeed', 
    'sent_hoistDir', 
    'sent_hoistSpeed'
]