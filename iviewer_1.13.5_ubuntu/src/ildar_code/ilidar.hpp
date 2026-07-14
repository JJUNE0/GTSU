#ifndef ILIDAR_HPP
#define ILIDAR_HPP

#include <vector>
#include <cstdint>

// NOTE: This is a placeholder for the actual device data structure.
// The provided C++ code depends on the definition of iTFS::device_t.
// Please provide the actual definition for this structure for the code to be correct.
namespace iTFS {
    struct device_t {
        struct {
            int frame_status;
            int capture_row;
            uint16_t img[480][640]; // Assuming max_row=480, max_col=640 as placeholders
        } data;
    };
}

// 3D 포인트를 저장할 구조체
struct Point3D {
    float x, y, z;
};

// This value was mentioned to be in ilidar.hpp. Using a common sensor width as a placeholder.
const int max_col = 640;

// 함수 선언
void process_lidar_data(iTFS::device_t *device);
void send_point_cloud_to_python(const std::vector<Point3D>& point_cloud);

#endif // ILIDAR_HPP
