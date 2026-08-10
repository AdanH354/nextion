# 🖥️ Nextion HMI System Monitor – Python Controller for Smart Displays
A multi‑threaded, event‑driven Python controller for Nextion smart touch displays. Designed to monitor Linux system resources (CPU, RAM, Disk) and manage interactive UI states over serial (cCTalk, TTL, or USB)—perfect for embedded dashboards, industrial HMIs, and IoT status panels.

# ✨ Key Features
⚡ Event‑Driven Architecture – Thread‑safe queues decouple low‑level binary serial frame parsing from UI state management, ensuring responsive performance

🔍 Auto‑Discovery – Automatically scans available serial interfaces (/dev/ttyS2, /dev/ttyS4, and USB devices like CP2102N) to locate and connect to the display

⏱️ Inactivity Auto‑Return – Tracks touch interactions and automatically navigates back to the home page after 10 seconds of inactivity

📊 Real‑Time System Diagnostics – Dynamically queries Linux system metrics (RAM, Disk space, CPU load, system date/time) and updates Nextion display components in real‑time

🔒 Context Manager Support – Supports Python's with statement (__enter__ / __exit__) for safe setup and automatic serial port cleanup

# 📋 Requirements
Requirement	Details
Python	3.8+
Dependency	pyserial
Target Hardware	Nextion Smart Display (any series: Basic, Discovery, Enhanced, Intelligent)
Connection	Serial UART (TTL 5V/3.3V, RS232, or USB via CP2102N)
Default Baud Rate	9600

# 🚀 Getting Started
1. Clone the Repository
bash
git clone https://github.com/AdanH354/nextion_display_manager.git
cd nextion_display_manager
2. Install Dependencies
bash
pip install pyserial
3. Basic Usage
python
from nextion_manager import NextionManager

# Use context manager for automatic cleanup
with NextionManager() as display:
    display.update_system_metrics()  # Push CPU, RAM, Disk to display
    display.set_page("home")          # Navigate to home page
4. Run the Manager
bash
python nextion_manager.py

# 🛠️ Tech Stack
Component	Technology
Language	Python 3.8+
Serial Communication	PySerial
Target Display	Nextion Smart Display (HMI)
UI Development	Nextion Editor (free drag‑and‑drop GUI software)
Target Platform	Linux

# 🏗️ Architecture Overview

![Arquitecture](arquitecture.png)