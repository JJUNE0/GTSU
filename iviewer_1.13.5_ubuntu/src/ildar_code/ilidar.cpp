#include "ilidar.hpp"
#include <cstdio>
#include <cmath>

// 센서 내부 파라미터 (반드시 실제 센서 값으로 교체해야 합니다!)
const float fx = 320.0f; // 예시 값
const float fy = 320.0f; // 예시 값
const float cx = 319.5f; // 예시 값 (image_width / 2 - 0.5)
const float cy = 239.5f; // 예시 값 (image_height / 2 - 0.5)
const float depth_scale = 0.001f; // 깊이 값이 mm 단위일 경우 m로 변환 (예: 1000 -> 1.0m)

void process_lidar_data(iTFS::device_t *device) {
    // 프레임이 유효한지 확인
    if (device->data.frame_status != 0) {
        printf("Incomplete frame received, skipping processing.\n");
        return;
    }

    std::vector<Point3D> point_cloud;
    int rows = device->data.capture_row;
    int cols = max_col; // ilidar.hpp에 정의된 max_col 사용

    for (int r = 0; r < rows; ++r) {
        for (int c = 0; c < cols; ++c) {
            // 깊이 값 가져오기 (device->data.img 배열에서 깊이/강도 순서 확인 필요)
            // 보통 짝수 row가 깊이, 홀수 row가 강도일 수 있습니다.
            // 여기서는 모든 픽셀이 깊이라고 가정합니다.
            uint16_t depth_value = device->data.img[r][c];

            // 유효한 깊이 값만 처리 (0은 보통 측정 실패)
            if (depth_value > 0) {
                Point3D p;
                p.z = static_cast<float>(depth_value) * depth_scale;
                p.x = (static_cast<float>(c) - cx) * p.z / fx;
                p.y = (static_cast<float>(r) - cy) * p.z / fy;
                point_cloud.push_back(p);
            }
        }
    }

    printf("Generated point cloud with %zu points.\n", point_cloud.size());

    // --- 2단계로 이어짐: 이 point_cloud 데이터를 Python으로 전송 ---
    send_point_cloud_to_python(point_cloud);
}

// Placeholder for the function to send data to Python.
// This will be implemented in Step 2.
void send_point_cloud_to_python(const std::vector<Point3D>& point_cloud) {
    // Implementation for sending data to Python will go here.
    printf("Sending %zu points to Python (not implemented yet).\n", point_cloud.size());
}
