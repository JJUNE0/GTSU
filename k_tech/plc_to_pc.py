# fake_plc_simulator_ack.py
import socket
import struct
import time
import json
import os
import sys

# --- 1. 설정 ---
CONFIG_FILE = 'config.json'
COMMAND_PACKET_SIZE = 100 # PC -> PLC (지령) 패킷 크기
ACK_PACKET_SIZE = 100     # PLC -> PC (ACK/상태) 패킷 크기

# '192.168.1.127'
PLC_IP = '127.0.0.1' 
PC_IP = '127.0.0.1'  

COMMAND_PORT = 2452  # (서버) PC -> PLC (지령 수신 포트)
ACK_PORT = 2451      # (클라이언트) PLC -> PC (ACK 송신 포트)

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
    """config.json에서 'plc_to_pc_tags'를 로드합니다. (ACK 전송용)"""
    if not os.path.exists(CONFIG_FILE):
        print(f"오류: {CONFIG_FILE} 파일을 찾을 수 없습니다.")
        sys.exit(1)
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            config = json.load(f)
        if 'plc_to_pc_tags' not in config:
            print(f"오류: {CONFIG_FILE}에 'plc_to_pc_tags' 키가 없습니다.")
            sys.exit(1)
        return config['plc_to_pc_tags']
    except Exception as e:
        print(f"오류: {CONFIG_FILE} 파일 로드 실패: {e}")
        sys.exit(1)

def create_ack_packet(plc_to_pc_tags):
    """
    PLC가 PC로 보낼 ACK 패킷(100바이트)을 생성합니다.
    (이 테스트에서는 config.json의 기본값으로 고정된 패킷을 보냅니다)
    """
    packet_buffer = bytearray(ACK_PACKET_SIZE) 
    try:
        for tag in plc_to_pc_tags:
            tag_name = tag['name']
            value = tag.get('default', 0) # config.json의 기본값 사용
            tag_format = tag['format']
            
            if any(c in tag_format for c in 'hibq'):
                value = int(round(value))
            elif any(c in tag_format for c in 'fd'):
                value = float(value)
                
            struct.pack_into(tag_format, packet_buffer, tag['offset'], value)
            
        print(f"전송할 ACK(상태) 패킷 (기본값) 생성 완료 (크기: {len(packet_buffer)}바이트)")
        return packet_buffer
        
    except struct.error as e:
        print(f"[패킹 오류] {e}. (태그: {tag_name}, 값: {value}, 포맷: {tag_format})")
        return None
    except Exception as e:
        print(f"[알 수 없는 패킹 오류] {e}")
        return None

# --- 3. 메인 실행 ---
if __name__ == "__main__":
    
    print("--- 가짜 PLC 시뮬레이터 (ACK 응답형) ---")
    
    # 1. 설정 및 ACK 패킷 로드
    plc_to_pc_tags = load_config()
    static_ack_packet = create_ack_packet(plc_to_pc_tags)
    if static_ack_packet is None:
        print("ACK 패킷 생성 실패. 종료합니다.")
        sys.exit(1)

    # 2. 지령 수신용 서버 소켓(2452) 준비
    s_cmd = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s_cmd.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s_cmd.bind((PLC_IP, COMMAND_PORT))
        s_cmd.listen(1)
        print(f"지령 수신 포트({PLC_IP}:{COMMAND_PORT}) 바인드 성공. PC의 접속 대기 중...")
    except socket.error as e:
        print(f"치명적 오류: 지령 포트(2452) 바인드 실패: {e}")
        sys.exit(1)

    try:
        # 3. 메인 루프 (PC가 연결할 때마다 반복)
        while True:
            conn_cmd = None
            s_ack = None
            try:
                # 3a. PC가 2452로 접속하기를 대기 (블로킹)
                conn_cmd, addr = s_cmd.accept()
                print(f"지령 포트(2452)에 PC({addr}) 연결됨.")
                
                # 3b. PC의 2451로 ACK 소켓 연결 (클라이언트)
                s_ack = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                print(f"PC의 ACK 포트({PC_IP}:{ACK_PORT})에 연결 시도 중...")
                s_ack.connect((PC_IP, ACK_PORT))
                print(f"ACK 포트(2451) 연결 성공. 루프 시작.")

                with conn_cmd, s_ack:
                    # 4. [⭐️핵심⭐️] ACK 교환 루프
                    while True:
                        # (1) PC로부터 지령(100바이트) 수신 (블로킹)
                        data = recv_all(conn_cmd, COMMAND_PACKET_SIZE)
                        if not data:
                            print("PC(2452) 연결 끊어짐.")
                            break
                        
                        print(f"-> 지령(Command) 수신 ( {len(data)}B )", end=" ... ")
                        
                        # (2) PC로 ACK(100바이트) 즉시 송신
                        s_ack.sendall(static_ack_packet)
                        print("ACK 송신 완료.")
            
            except socket.error as e:
                print(f"\n소켓 오류 발생: {e}. PC의 재연결을 기다립니다...")
            finally:
                if conn_cmd:
                    conn_cmd.close()
                if s_ack:
                    s_ack.close()
                
    except KeyboardInterrupt:
        print("\n(Ctrl+C) 사용자 요청으로 시뮬레이터를 종료합니다.")
    finally:
        if 's_cmd' in locals():
            s_cmd.close()
        print("스크립트 종료.")