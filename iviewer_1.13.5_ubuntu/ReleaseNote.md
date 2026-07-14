# iViewer Release Notes


## Introduction

1. This document describes the software updates for the `iViewer`.
2. For further details on the softwares, please contact **json@hybo.co** or **jungingyo@hybo.co**.


## Change Log


### [V1.13.5] - 2025-04-17

- fixed:
  - Fixed an issue where areas outside the image circle of iTFS-80 sensors were represented in 3D point clouds.

### [V1.13.4] - 2024-11-06

- changed:
  - Update to support iTFW F/W V1.5.0 and above

### [V1.13.2] - 2024-06-02

- fixed:
  - Edge rejection filter working normally for all modes

- changed:
  - edge rejection filer is automatically turned on when sensor is connected.
  - change the density of the point cloud to reflect the binning mode
  - window changes to a pleasing proportion on first launch
  - improved visibility for all kinds of views

### [V1.13.1] - 2024-05-17

- added:
  - Edge rejection filtering is added

### [V1.12.7] - 2024-05-02

- fix: Troubleshooting for orthographic view and displayed unit of shutter length
  - Fixed an issue where orthographic view was not the right aspect ratio
  - Fixed an issue where the shutter length was incorrectly displayed
  - Fixed the problem about orthographic view zoom
  - Now, zoom in orthographic view is available

- added:
  - Add keyboard input for up (CTRL) and down (SPACE)

- changed:
  - Now, keyboard input (WASD CTRL SPACE) is more smoother.

### [V1.12.5] - 2024-02-21

- Fixed
    - Fixed an issue where changing the IP address of a sensor to a value other than 192.168.5.X made CONFIG impossible

### [V1.12.3] - 2024-01-18

- First public release of the iViewer