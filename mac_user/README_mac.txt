Tung Wah Typing Capture - macOS Quick Start

1. Install Conda for macOS. Anaconda, Miniconda, or Miniforge can be used.
2. Unzip this project folder.
3. Print CheckerBoard.pdf.
4. Open the mac_user folder.
5. Double-click 1_Camera_Calibration_mac.command first. It now runs a camera preflight check before calibration.
6. After the camera check and calibration finish, double-click 2_Start_Data_Collection_mac.command.
7. The launcher searches common Anaconda, Miniconda, and Miniforge install locations automatically.
8. If Conda is not found, the launcher may ask you to install Miniconda.
9. If you already installed Anaconda but the launcher still tries to install or cannot find Conda, send a screenshot to the project maintainer.
10. The launcher activates typing_capture only inside the launcher window and should not modify your default shell environment.
11. The preflight check verifies camera index and frame size before calibration.
12. If frame size differs from the configured values, a warning is shown and calibration continues automatically.
13. If you want to change the configured frame size, manually update calibration/calibration_settings.yaml.
14. If frame_width or frame_height is changed in calibration settings, calibration must be rerun.
15. If macOS asks for camera permission, click Allow. If macOS blocks a .command file, right-click it and choose Open.
16. If an error appears, send a screenshot to the project maintainer.
17. Before recording, confirm that both elbows, wrists, and hands are visible in both camera views.
18. Wrist ROM is only calculated when the corresponding Pose elbow passes visibility and two-camera checks; otherwise wrist results are N/A.
