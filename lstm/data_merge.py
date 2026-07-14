import pandas as pd
import glob
import os
from pathlib import Path

# --- 1. 경로 설정 ---
BASE_PATH = Path(__file__).resolve().parent
INPUT_DIR = BASE_PATH / "data/test_results"  # CSV 파일들이 있는 폴더
OUTPUT_FILE = BASE_PATH / "data/raw_merged_data.csv" # 합쳐진 파일 저장 경로

def merge_csv_files():
    print(f"📂 입력 폴더: {INPUT_DIR}")
    
    # 1. 모든 CSV 파일 찾기
    csv_files = list(INPUT_DIR.glob("*.csv"))
    
    if not csv_files:
        print("❌ 오류: 해당 폴더에 .csv 파일이 하나도 없습니다!")
        return

    print(f"🔍 총 {len(csv_files)}개의 CSV 파일을 발견했습니다.")

    # 2. 파일 읽어서 리스트에 담기
    df_list = []
    for file in csv_files:
        try:
            df = pd.read_csv(file)
            if df.empty:
                print(f"⚠️ 빈 파일 건너뜀: {file.name}")
                continue
            df_list.append(df)
            print(f"   - 로드 완료: {file.name} ({len(df)} rows)")
        except Exception as e:
            print(f"❌ 읽기 실패 ({file.name}): {e}")

    if not df_list:
        print("❌ 합칠 데이터가 없습니다.")
        return

    # 3. 데이터 병합 (Concat)
    print("🔄 데이터 병합 중...")
    merged_df = pd.concat(df_list, ignore_index=True)

    # 4. [수정됨] 타임스탬프 정제 및 정렬
    if 'timestamp' in merged_df.columns:
        print("🧹 데이터 정제 및 정렬 중...")
        
        # (1) 강제로 숫자로 변환 (문자열 헤더는 NaN이 됨)
        merged_df['timestamp'] = pd.to_numeric(merged_df['timestamp'], errors='coerce')
        
        # (2) NaN(오염된 행) 제거
        before_len = len(merged_df)
        merged_df = merged_df.dropna(subset=['timestamp'])
        dropped_len = before_len - len(merged_df)
        
        if dropped_len > 0:
            print(f"   ㄴ ⚠️ 오염된 데이터(헤더 포함) {dropped_len}행 제거됨")

        # (3) 정렬 수행 (이제 안전함)
        merged_df = merged_df.sort_values('timestamp').reset_index(drop=True)
    else:
        print("⚠️ 'timestamp' 컬럼이 없어 정렬하지 않았습니다.")

    # 5. 저장
    os.makedirs(OUTPUT_FILE.parent, exist_ok=True)
    merged_df.to_csv(OUTPUT_FILE, index=False)
    
    print("=" * 50)
    print(f"✅ 병합 완료!")
    print(f"📄 저장된 파일: {OUTPUT_FILE}")
    print(f"📊 전체 데이터 크기: {merged_df.shape}")
    print("=" * 50)

if __name__ == "__main__":
    merge_csv_files()