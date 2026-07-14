# closed_loop_agent.py
import socket
import struct
import time
import json
import os
import sys
import argparse
import joblib
import numpy as np
import pandas as pd
import time

# --- 1. 설정 및 상수 ---
CONFIG_FILE = 'config.json'
PACKET_SIZE = 100
ACK_PACKET_SIZE = 100 

PLC_IP = '127.0.0.1'   # PLC/시뮬레이터의 IP
PC_IP = '127.0.0.1'    # 이 스크립트가 실행되는 PC의 IP

COMMAND_PORT = 2452  # PC -> PLC (지령 송신 포트)
ACK_PORT = 2451      # PLC -> PC (상태/ACK 수신 포트)

# (agent.py와 동일한 AI 상수)
STATES = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir',
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos',
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed'
]

ACTIONS = ['target_trolley_speed', 'target_hoist_speed']

MODEL_PREFIX = "model/bc_model_"
SCALER_PREFIX = "model/scaler_"
AUG_MODEL_PREFIX = "model/bc_model_aug_"
AUG_SCALER_PREFIX = "model/scaler_aug_"
FORMAT = ".joblib"

# --- 2. 헬퍼 함수 ---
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
    """[수정] config.json에서 pc_to_plc와 plc_to_pc 태그를 모두 로드"""
    if not os.path.exists(CONFIG_FILE):
        print(f"오류: {CONFIG_FILE} 파일을 찾을 수 없습니다.")
        sys.exit(1)
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = json.load(f)
        if 'pc_to_plc_tags' not in config or 'plc_to_pc_tags' not in config:
            print(f"오류: {CONFIG_FILE}에 'pc_to_plc_tags' 또는 'plc_to_pc_tags'가 없습니다.")
            sys.exit(1)
        return config['pc_to_plc_tags'], config['plc_to_pc_tags']
    except Exception as e:
        print(f"오류: {CONFIG_FILE} 파일 로드 실패: {e}")
        sys.exit(1)

def pack_command(command_dict, pc_to_plc_tags):
    """지령 딕셔너리를 100바이트 패킷으로 패킹"""
    packet_buffer = bytearray(PACKET_SIZE) 
    try:
        for tag in pc_to_plc_tags:
            tag_name = tag['name']
            value = command_dict.get(tag_name, tag.get('default', 0))
            tag_format = tag['format']
            if any(c in tag_format for c in 'hibq'):
                value = int(round(value))
            elif any(c in tag_format for c in 'fd'):
                value = float(value)
            struct.pack_into(tag_format, packet_buffer, tag['offset'], value)
        return packet_buffer
    except struct.error as e:
        print(f"[패킹 오류] {e}. (태그: {tag_name}, 값: {value}, 포맷: {tag_format})")
        return None
    except Exception as e:
        print(f"[알 수 없는 패킹 오류] {e}")
        return None

def parse_state(data, plc_to_pc_tags):
    """(agent.py의 _parse_state) 100바이트 상태 데이터를 딕셔너리로 파싱"""
    parsed_data = {}
    try:
        for tag in plc_to_pc_tags:
            value = struct.unpack_from(tag['format'], data, tag['offset'])[0]
            parsed_data[tag['name']] = value
        return parsed_data
    except struct.error as e:
        print(f"[파싱 오류] PLC->PC 태그 맵 불일치: {e}")
        return None

# --- 3. [신규] AI 추론 함수 ---
def load_model_and_scaler(model_name, use_augmentation):
    """(agent.py의 load_model_and_scaler) 모델/스케일러 로드"""
    print(f"\n--- 2. 모델 및 스케일러 로드 ---")
    print(f"모델 타입: {model_name}")
    print(f"증강 데이터 모델 사용: {use_augmentation}")
    
    if use_augmentation:
        model_path = AUG_MODEL_PREFIX + model_name + FORMAT
        scaler_path = AUG_SCALER_PREFIX + model_name + FORMAT
    else:
        model_path = MODEL_PREFIX + model_name + FORMAT
        scaler_path = SCALER_PREFIX + model_name + FORMAT
    
    try:
        model = joblib.load(model_path)
        scaler = joblib.load(scaler_path)
        print(f"모델 로드 성공: '{model_path}'")
        print(f"스케일러 로드 성공: '{scaler_path}'")
        return model, scaler
    except FileNotFoundError as e:
        print(f"오류: 필수 파일({e.filename})을 찾을 수 없습니다.")
        return None, None
    except Exception as e:
        print(f"오류: 모델/스케일러 로드 중 알 수 없는 오류: {e}")
        return None, None

def get_ai_command(parsed_data, model, scaler):
    """(agent.py의 추론 로직) 상태(s_t)를 받아 지령(a_t)을 반환"""
    try:
        # 1. AI 모델 추론 (joistick)
        input_data_dict = {
            state_name: [parsed_data.get(state_name, 0)] 
            for state_name in STATES
        }
        X_input_df = pd.DataFrame(input_data_dict)
        X_scaled = scaler.transform(X_input_df)
        y_pred = model.predict(X_scaled)[0]
        joystick_dict = dict(zip(ACTIONS, y_pred))
        
        # 2. PLC 지령 변환 (Dir/Speed)
        plc_command_dict = {}
        joystick_trolley = joystick_dict.get('joistick_trolley', 0.0)
        joystick_hoist = joystick_dict.get('joistick_hoist', 0.0)

        plc_command_dict['gantryDir'] = 0
        plc_command_dict['gantrySpeed'] = 0

        speed_trolley = int(round(abs(joystick_trolley)))
        if speed_trolley == 0:
            plc_command_dict['trolleyDir'] = 0
            plc_command_dict['trolleySpeed'] = 0
        elif joystick_trolley > 0:
            plc_command_dict['trolleyDir'] = 1
            plc_command_dict['trolleySpeed'] = speed_trolley
        else:
            plc_command_dict['trolleyDir'] = 2
            plc_command_dict['trolleySpeed'] = speed_trolley

        speed_hoist = int(round(abs(joystick_hoist)))
        if speed_hoist == 0:
            plc_command_dict['hoistDir'] = 0
            plc_command_dict['hoistSpeed'] = 0
        elif joystick_hoist > 0:
            plc_command_dict['hoistDir'] = 1
            plc_command_dict['hoistSpeed'] = speed_hoist
        else:
            plc_command_dict['hoistDir'] = 2
            plc_command_dict['hoistSpeed'] = speed_hoist
        
        # 3. 변환된 지령(a_t) 반환
        print("-------------------------------")
        print(f"[AI] Action : {joystick_dict}")
        for key, value in plc_command_dict.items():
            print(f"   {key} : {value}   ")
        
        
        return plc_command_dict

    except Exception as e:
        print(f"[AI 추론 오류] {e}")
        return None

# --- 4. 메인 실행 ---
if __name__ == "__main__":
    
    parser = argparse.ArgumentParser(description="Closed-Loop AI 에이전트")
    parser.add_argument(
        '-m', '--model', 
        type=str, 
        default="random_forest",
        help="사용할 모델 (mlp, random_forest 등)"
    )
    parser.add_argument(
        '-d', '--data_augmentation', 
        action='store_true',
        help="증강 데이터로 학습된 모델인지 여부 (플래그 사용 시 True)"
    )
    
    parser.add_argument(
        '-cl', '--closed_loop', 
        action='store_true',
        help="closed-loop 모드로 실행 여부 (플래그 사용 시 True)"
    )
    
    args = parser.parse_args()
    
    if args.closed_loop:
        print("--- Closed-Loop AI 에이전트 (PC:2451 <- PLC <- PC:2452) ---")
    else:
        print("--- Open-Loop AI 에이전트 (PC:2451 <- PLC) ---")
        offline_dataset = pd.read_pickle("offline_rl_dataset.pkl")
        print(f"오프라인 데이터셋 로드 완료: {len(offline_dataset)} 행")
        input_state = offline_dataset[STATES]
        iter = 0
    
    # 1. 설정 및 AI 모델 로드
    pc_to_plc_tags, plc_to_pc_tags = load_config()
    model, scaler = load_model_and_scaler(args.model, args.data_augmentation)
    if model is None or scaler is None:
        print("모델 로드 실패. 종료합니다.")
        sys.exit(1)

    # 2. 초기 상태(s_0) 및 초기 지령(a_0) 생성
    print("\n--- 3. 초기 지령(a_0) 계산 ---")
    initial_state = {tag['name']: tag.get('default', 0) for tag in plc_to_pc_tags}
    print("초기 상태(s_0) (기본값)")
    for key, value in initial_state.items():
        print(f"   {key} : {value}   ")
    
    
    current_command = get_ai_command(initial_state, model, scaler)
    if current_command is None:
        print("초기 상태(s_0) 추론 실패. 종료합니다.")
        sys.exit(1)
        
    packet_to_send = pack_command(current_command, pc_to_plc_tags)
    if packet_to_send is None:
        print("초기 지령(a_0) 패킹 실패. 종료합니다.")
        sys.exit(1)

    # 3. ACK 수신용 서버 소켓(2451) 준비
    s_ack = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s_ack.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s_ack.bind((PC_IP, ACK_PORT))
        s_ack.listen(1)
        print(f"\n--- 4. 통신 시작 ---")
        print(f"ACK 수신 포트(2451) 바인드 성공. PLC의 접속 대기 중...")
    except socket.error as e:
        print(f"치명적 오류: ACK 포트(2451) 바인드 실패: {e}")
        sys.exit(1)

    try:
        # 4. 메인 루프 (PLC가 연결할 때마다 반복)
        while True:
            conn_ack = None
            s_cmd = None
            try:
                # --- [⭐️⭐️⭐️ 핵심 순서 변경 ⭐️⭐️⭐️] ---
                # PC가 2452(지령) 포트로 "먼저" 접속을 시도합니다.
                # (PLC는 2452에서 accept 대기 중)
                
                print(f"PLC 지령 포트({PLC_IP}:{COMMAND_PORT})에 연결 시도 중...")
                s_cmd = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s_cmd.connect((PLC_IP, COMMAND_PORT))
                print(f"지령 포트(2452) 연결 성공.")

                # PLC가 2452 연결을 감지했으므로, PLC는 2451로 접속을 시도할 것입니다.
                # 이제 2451에서 PLC의 접속을 기다립니다.

                # 4a. PLC가 2451로 접속하기를 대기 (블로킹)
                print(f"ACK 포트(2451)에서 PLC의 연결 대기 중...")
                conn_ack, addr = s_ack.accept()
                print(f"ACK 포트(2451)에 PLC({addr}) 연결됨.")
                
                
                # 수신 시간 : 송신 이후부터 다시 수신 까지의 시간 
                # 추론 시간 : 수신 이후부터 추론, 패킹후 다시 송신 까지의 시간.
                with s_cmd, conn_ack:
                    
                    s_cmd.sendall(packet_to_send)
                    last_send_time = time.time()
                    while True:

                        ack_data = recv_all(conn_ack, ACK_PACKET_SIZE)
                        
                        receive_timestamp = time.time()
                        time_receive = (receive_timestamp - last_send_time) * 1000 # ms
                        print(f"[Time] 🔁 수신 시간: {time_receive:.2f} ms")
                        
                        if not ack_data:
                            print("! ACK 포트(2451) 연결 끊어짐.")
                            raise socket.error("ACK 포트 연결 종료")

                        # (2) 상태 파싱
                        if args.closed_loop:
                            parsed_state = parse_state(ack_data, plc_to_pc_tags)
                            if parsed_state is None:
                                print("! 상태(s_t) 파싱 실패. 루프 건너뜀.")
                                continue

                            # (3) AI 지령(a_t) 계산
                            current_command = get_ai_command(parsed_state, model, scaler)
                            if current_command is None:
                                print("! AI 추론 실패. 루프 건너뜀.")
                                continue
                        
                        else :
                            iter += 1
                            if iter >= len(input_state):
                                print("데이터셋 끝에 도달. 처음(0)으로 돌아갑니다.")
                                iter = 0 # 인덱스를 0으로 리셋
                            parsed_state = input_state.iloc[iter].to_dict()
                            
                            current_command = get_ai_command(parsed_state, model, scaler)
                            if current_command is None:
                                print("! AI 추론 실패. 루프 건너뜀.")
                                continue
                        
                        # (4) 지령 패킹
                        packet_to_send = pack_command(current_command, pc_to_plc_tags)
                        if packet_to_send is None:
                            print("! 지령(a_t) 패킹 실패. 루프 건너뜀.")
                            continue
                        
                        inference_timestamp = time.time()
                        time_inference = (inference_timestamp - receive_timestamp) * 1000 # ms
                        print(f"[Time] 🤖 추론 시간: {time_inference:.2f} ms")
                        
                        # (5) 지령(a_t) 송신
                        s_cmd.sendall(packet_to_send)
                        last_send_time = time.time()

            
            except socket.error as e:
                print(f"소켓 오류 발생: {e}. 3초 후 재연결합니다...")
                if conn_ack:
                    conn_ack.close()
                if s_cmd:
                    s_cmd.close()
                time.sleep(3)
                
    except KeyboardInterrupt:
        print("\n(Ctrl+C) 사용자 요청으로 테스트를 종료합니다.")
    finally:
        if 's_ack' in locals():
            s_ack.close()
        if 's_cmd' in locals():
            s_cmd.close()
        if 'conn_ack' in locals():
            conn_ack.close()
        print("스크립트 종료.")