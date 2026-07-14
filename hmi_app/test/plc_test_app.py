# fake_plc_simulator_sequential.py
# (파일 이름을 다르게 저장하는 것을 권장합니다)

import socket
import struct
import threading
import time
import json
import os
import pandas as pd # [신규] pandas 임포트
import numpy as np  # [신규]

STATES = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed'
]


# --- 설정 ---
CONFIG_FILE = 'config.json'
DATA_FILE = "test/offline_rl_dataset.pkl" # [신규] 불러올 전문가 데이터

g_data_lock = threading.Lock()

# --- [신규] 전역 변수: 전문가 데이터 ---
g_expert_df = None
g_data_index = 0

# --- 헬퍼 함수 ---
def recv_all(sock, n):
    """정확히 n 바이트를 수신 보장"""
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data

def load_config():
    """config.json 파일 로드"""
    if not os.path.exists(CONFIG_FILE):
        print(f"오류: {CONFIG_FILE}을 찾을 수 없습니다. HMI와 동일한 폴더에 있어야 합니다.")
        exit()
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"오류: {CONFIG_FILE} 파일 읽기 실패: {e}")
        exit()

# --- [⭐️ 핵심 수정 ⭐️] 스레드 1: 순차 데이터 전송 ---
def thread_status_sender(host_ip, host_port, plc_to_pc_tags):
    """
    (스레드 1) 0.1초(10Hz)마다 g_expert_df의 데이터를 순차적으로
    HMI(Agent)의 2450 포트로 전송합니다.
    """
    print(f"[PLC 시뮬레이터 @ {host_port}] HMI 서버에 연결 시도...")
    
    packet_buffer = bytearray(100)
    
    while True:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.connect((host_ip, host_port))
            print(f"[PLC 시뮬레이터 @ {host_port}] HMI 연결 성공.")
            
            with s:
                while True:
                    global g_data_index # [신규] 전역 인덱스 사용
                    
                    # --- [⭐️ 핵심 로직 ⭐️] ---
                    # 1. 보낼 데이터 (historical state) 가져오기
                    data_to_send = {}
                    with g_data_lock:
                        # 현재 인덱스에서 데이터 행(Series)을 가져옴
                        current_row = g_expert_df.iloc[g_data_index]
                        
                        # (중요) Series를 딕셔너리로 변환
                        # 이 딕셔너리는 'plc_trolley_pos', 'plc_hoist_speed' 등을 키로 가짐
                        data_to_send = current_row.to_dict() 
                        
                        # 2. 인덱스 증가 (및 순환)
                        g_data_index += 1
                        if g_data_index >= len(g_expert_df):
                            g_data_index = 0 # 처음으로 돌아가기
                            print("[PLC 시뮬레이터] 데이터셋 1바퀴 순회 완료. 처음으로 돌아갑니다.")
                    # --- Lock 해제 ---
                    
                    # 3. [핵심] 동적 패킹 (Lock 밖에서)
                    packet_buffer = bytearray(100)
                    sent_values_dict = {}
                    try:
                        for tag in plc_to_pc_tags:
                            tag_name = tag['name']
                            
                            # (중요) data_to_send 딕셔너리에서 값을 가져옴
                            # .pkl 파일에 해당 태그가 없으면 0을 사용
                            value = data_to_send.get(tag_name, tag.get('default', 0))
                            
                            # (중요) NaN 값 방지. NaN이면 0으로 변경
                            if isinstance(value, float) and np.isnan(value):
                                value = 0.0
                                
                            tag_format = tag['format']
                            
                            # format이 <h, <i, <b, <q (정수형)일 경우
                            if any(c in tag_format for c in 'hibq'):
                                value = int(round(value)) # float를 int로 변환 (예: 390.0 -> 390)
                            # format이 <f, <d (실수형)일 경우
                            elif any(c in tag_format for c in 'fd'):
                                value = float(value) # int를 float로 변환
                            
                            sent_values_dict[tag_name] = value
                            
                            struct.pack_into(tag['format'], packet_buffer, tag['offset'], value)
                    except struct.error as e:
                        print(f"[PLC 시뮬레이터] 패킹 오류: {e}. (데이터: {value}, 태그: {tag_name})")
                        time.sleep(1)
                        continue

                    # 4. HMI(Agent)로 전송
                    s.sendall(packet_buffer)
                    
                    #print(f"[PLC 시뮬레이터 @ {host_port}] -> 상태 전송: {sent_values_dict}")
                    
                    # [수정] 로그에 현재 전송 중인 인덱스 표시
                    #print(f"[PLC 시뮬레이터 @ {host_port}] -> {g_data_index-1}번째 상태 전송 완료.")
                    
                    # 5. 주기 (10Hz)
                    time.sleep(0.25) # 0.1초마다 전송

        except socket.error as e:
            print(f"[PLC 시뮬레이터 @ {host_port}] HMI 연결 실패 또는 끊어짐: {e}. 5초 후 재시도...")
            time.sleep(5)

# --- 스레드 2: 지령 수신 (수정 없음) ---
# 이 스레드는 agent.py가 보낸 AI 예측값을 수신하고 출력하는 역할만 합니다.
def thread_command_receiver(host_ip, host_port, pc_to_plc_tags):
    """(스레드 2: 가짜 PLC 지령 수신) HMI 2452 포트에서 대기 (수정 없음)"""
    
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # --- [⭐️ 핵심 수정 ⭐️] ---
    # "Address already in use" 오류를 방지하기 위해 소켓 옵션 설정
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # --- [⭐️ 수정 끝 ⭐️] ---

    try:
        s.bind((host_ip, host_port)) # <-- 오류가 발생했던 지점
    except socket.error as e:
        print(f"[시뮬레이터 @ {host_port}] 바인드 실패! 오류: {e}")
        return # 스레드 종료

    s.listen(1)
    print(f"[PLC 시뮬레이터 @ {host_port}] HMI 지령 접속 대기 중...")

    while True:
        try:
            conn, addr = s.accept()
            print(f"[PLC 시뮬레이터 @ {host_port}] HMI({addr}) 연결됨.")
            
            with conn:
                while True:
                    data = recv_all(conn, 100)
                    if not data:
                        print(f"[PLC 시뮬레이터 @ {host_port}] HMI 연결 끊어짐.")
                        break
                    
                    parsed_command = {}
                    try:
                        for tag in pc_to_plc_tags:
                            value = struct.unpack_from(tag['format'], data, tag['offset'])[0]
                            parsed_command[tag['name']] = value
                    except struct.error as e:
                         print(f"[PLC 시뮬레이터] 파싱 오류: {e}. 태그 맵 확인 필요.")
                         continue
                    
                    # (중요) 수신한 지령(AI 예측값)을 콘솔에 출력
                    print(f"[PLC 시뮬레이터] HMI 지령 수신: {parsed_command}")
                        
        except socket.error as e:
            print(f"[PLC 시뮬레이터 @ {host_port}] 소켓 오류: {e}")
            time.sleep(1)

if __name__ == "__main__":
    
    print("--- (동적 태그 매핑) [순차 데이터] 가짜 PLC 시뮬레이터를 시작합니다. ---")
    
    # 1. 설정 파일 로드
    config = load_config()
    plc_to_pc_tags = config.get('plc_to_pc_tags', [])
    pc_to_plc_tags = config.get('pc_to_plc_tags', [])
    
    print(f"PLC->PC 태그 {len(plc_to_pc_tags)}개 로드됨.")
    print(f"PC->PLC 태그 {len(pc_to_plc_tags)}개 로드됨.")

    # [⭐️ 핵심 수정 ⭐️]
    try:
        # .pkl 파일 전체 로드
        data = pd.read_pickle(DATA_FILE)
        print(f"'{DATA_FILE}'에서 전문가 데이터 {len(data)}개 로드 완료.")
        
        # (중요) .pkl 파일에서 모델 입력(STATES) 9개 컬럼만 정확히 선택합니다.
        # 이렇게 하면 'joistick_...', 'reward', 'done'은 자동으로 제외됩니다.
        g_expert_df = data[STATES] 
        
        print(f"-> 모델 입력(STATES) 9개 컬럼만 성공적으로 추출함. (총 {len(g_expert_df)}개)")
        print(g_expert_df.info()) # (디버깅) 9개 컬럼만 있는지 확인

    except KeyError as e:
        print(f"오류: '{DATA_FILE}'에 '{e}' 컬럼이 없습니다.")
        print("data_processing.py의 STATES와 .pkl 파일의 컬럼이 일치하는지 확인하세요.")
        exit()
    except Exception as e:
        print(f"오류: '{DATA_FILE}' 로드 실패: {e}")
        exit()
    # [⭐️ 핵심 수정 끝 ⭐️]

    
    TEST_IP = '127.0.0.1'
    STATUS_PORT = 2450
    COMMAND_PORT = 2452
    
    # 스레드 1: HMI (127.0.0.1:2450)에 순차 상태 전송
    t_sender = threading.Thread(target=thread_status_sender, args=(TEST_IP, STATUS_PORT, plc_to_pc_tags), daemon=True)
    
    # 스레드 2: HMI (127.0.0.1:2452)로부터 지령 수신
    t_receiver = threading.Thread(target=thread_command_receiver, args=(TEST_IP, COMMAND_PORT, pc_to_plc_tags), daemon=True)
    
    t_sender.start()
    t_receiver.start()
    
    print("시뮬레이터 실행 중... (Ctrl+C로 종료)")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("시뮬레이터를 종료합니다.")