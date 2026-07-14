import socket
import struct
import threading
import time
import csv

# --- 0. 설정 ---
# PC의 실제 IP를 쓰는 것이 좋지만, 0.0.0.0으로 바인딩하여 모든 인터페이스 수락
HOST_IP = '0.0.0.0' 
STATUS_PORT = 2450 # (PLC -> PC) 이 포트만 수신
LOG_FILE_NAME = 'plc_status_only_log.csv'

# --- 0. 규격 정의 ---
PLC_TO_PC_FORMAT = '<hhh14xffffffhh52x' # 100 바이트
# 로깅에 필요한 인덱스 (h(3개), f(6개))
# h h h | 14x | f f f f f f | 56x
# 0 1 2 |     | 3 4 5 6 7 8 |
PLC_INDICES = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
PLC_HEADERS = [
    'plc_trolley_dir', 'plc_hoist_dir', 'plc_gantry_dir', # h, h, h
    'plc_trolley_pos', 'plc_hoist_pos', 'plc_gantry_pos', # f, f, f
    'plc_trolley_speed', 'plc_hoist_speed', 'plc_gantry_speed', # f, f, f
    'joistick_trolley', 'joistick_hoist' # h, h
    ]
HEADERS = ['timestamp'] + PLC_HEADERS

# --- 1. 공용 데이터 ---
# (공유 데이터는 더 이상 필요 없으므로 제거 - thread_data_logger 삭제 가정)
# g_latest_plc_status = None 
# g_data_lock = threading.Lock() # 동기화 불필요

# --- 2. 헬퍼 함수 정의 ---

def recv_all(sock, n):
    """정확히 n 바이트를 수신 보장"""
    data = b''
    while len(data) < n:
        packet = sock.recv(n - len(data))
        if not packet:
            return None
        data += packet
    return data

def log_plc_status(writer, file_obj, current_status): 
    """수신된 튜플을 CSV 파일에 기록"""
    timestamp = time.time()
    
    try:
        # PLC_INDICES는 전역 범위에 있다고 가정합니다.
        plc_values = [current_status[i] for i in PLC_INDICES]
        # CSV 파일에 쓰기
        writer.writerow([timestamp] + plc_values)
        print("logging 완료 : ", [timestamp] + plc_values )
        
        # 🌟 수정된 핵심 코드: 전달받은 파일 객체의 flush()를 호출 🌟
        file_obj.flush() 
        
    except Exception as e:
        print(f"[로거 오류] 데이터 기록 실패: {e}")

# --- 3. 스레드 함수 정의 ---

def thread_status_receiver(host_ip, host_port, file_name): # 파일 이름을 인수로 추가
    """(스레드 1) PLC 상태 수신 + 수신 즉시 로깅"""
    
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind((host_ip, host_port))
    s.listen(1)
    print(f"[수신 스레드 @ {host_port}] PLC 접속 대기 중...")

    # 파일 열기를 스레드 내부 최상단에 배치
    with open(file_name, 'w', newline='', encoding='utf-8') as f:
        csv_writer = csv.writer(f)
        csv_writer.writerow(HEADERS) # 헤더 작성
        print(f"[수신 스레드] {file_name} 파일 로깅 준비 완료.")
        
        while True:
            try:
                conn, addr = s.accept()
                print(f"[수신 스레드 @ {host_port}] PLC({addr}) 연결됨. 로깅 시작.")
                
                # --- 주기 측정을 위한 변수 ---
                last_recv_time = None 
                # --------------------------
                
                with conn:
                    while True:
                        # 1. 100바이트 수신 (블로킹)
                        data = recv_all(conn, 100)
                        if not data:
                            print(f"[수신 스레드 @ {host_port}] PLC 연결 끊어짐.")
                            break
                        
                        current_time = time.time() 
                        
                        # --- [주기 측정] ---
                        if last_recv_time is not None:
                            interval = current_time - last_recv_time
                            if interval != 0:
                                # 수신 주기가 약 4Hz임을 확인
                                print(f"[수신 스레드] 수신 주기: {interval:.4f}초 (약 {1.0/interval:.2f} Hz)")
                        last_recv_time = current_time
                        # ------------------
                        
                        # 2. 언패킹
                        plc_status_tuple = struct.unpack(PLC_TO_PC_FORMAT, data)
                        # print("plc status : ", plc_status_tuple)
                        
                        # 3. 🌟 수신 즉시 로깅 🌟
                        log_plc_status(csv_writer, f, plc_status_tuple)
                        
            except socket.error as e:
                print(f"[수신 스레드 @ {host_port}] 소켓 오류: {e}")
                time.sleep(1)

# thread_data_logger 함수는 이제 삭제합니다.

# --- 4. 메인 실행 ---
if __name__ == "__main__":
    
    print("PC 기준 오프라인 RL 데이터 수집기 (PLC 상태 s_t 전용) 시작...")
    
    # 스레드 1: PLC 상태 수신 및 즉시 로깅
    t_recv = threading.Thread(target=thread_status_receiver, 
                              args=(HOST_IP, STATUS_PORT, LOG_FILE_NAME), # HOST_IP 사용 및 LOG_FILE_NAME 전달
                              daemon=True)
                              
    t_recv.start()

    print("[메인 스레드] 수신 및 로깅 시작. (Ctrl+C로 종료)")
    try:
        # 메인 스레드는 t_recv 스레드가 종료될 때까지 대기
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("데이터 수집을 종료합니다.")