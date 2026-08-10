import queue
import threading
import time
import subprocess
import serial
import serial.tools.list_ports
from typing import Optional, NamedTuple


class TouchEvent(NamedTuple):
    event_type: str  # "ID" or "XY"
    page: int = 0
    component: int = 0
    action: int = 0
    x: int = 0
    y: int = 0
    state: int = 0


class NextionProtocol:
    """Handles binary framing and serial port connection discovery."""
    TERMINATOR = b'\xff\xff\xff'

    @staticmethod
    def encode_cmd(command: str) -> bytes:
        return command.encode('latin-1') + NextionProtocol.TERMINATOR

    @classmethod
    def auto_connect(cls) -> Optional[serial.Serial]:
        baudrate, timeout = 9600, 0.2
        candidate_ports = ["/dev/ttyS2", "/dev/ttyS4"]

        # 1. Try static serial ports
        for port in candidate_ports:
            try:
                ser = serial.Serial(port, baudrate, timeout=timeout)
                ser.reset_input_buffer()
                print(f"[Serial] Connected to static port: {port}")
                return ser
            except serial.SerialException:
                pass

        # 2. Search USB serial devices
        for port_info in sorted(serial.tools.list_ports.comports()):
            if "USB Adapter" in port_info.description or "Nextion Adapter" in port_info.description:
                try:
                    ser = serial.Serial(port_info.device, baudrate, timeout=timeout)
                    ser.reset_input_buffer()
                    print(f"[Serial] Connected to USB adapter: {port_info.device}")
                    return ser
                except serial.SerialException:
                    pass

        return None


class DiagnosticScreenManager:
    """Event-driven controller for Nextion Display UI state and background tasks."""

    def __init__(self, config_rpc):
        self.config_rpc = config_rpc
        self.ser: Optional[serial.Serial] = None
        self.running = False
        self.event_queue: queue.Queue[TouchEvent] = queue.Queue()

        # Threading workers
        self._reader_thread: Optional[threading.Thread] = None
        self._logic_thread: Optional[threading.Thread] = None

        # State tracking
        self.current_page = 0
        self.last_action_time = time.time()
        self.auto_home_timeout = 10.0

    def start(self):
        self.ser = NextionProtocol.auto_connect()
        if not self.ser:
            print("[Nextion] Failed to connect to any serial interface.")
            return False

        self.running = True
        self._reader_thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._logic_thread = threading.Thread(target=self._event_dispatcher_loop, daemon=True)

        self._reader_thread.start()
        self._logic_thread.start()

        # Initialize screen state
        self.send_command('page 1')
        time.sleep(1)
        self.go_home()
        return True

    def stop(self):
        print("[Nextion] Stopping Diagnostic Manager...")
        self.running = False
        if self.ser and self.ser.is_open:
            self.ser.close()
        print("[Nextion] Cleanup completed.")

    def send_command(self, command: str):
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(NextionProtocol.encode_cmd(command))
                self.ser.flush()
                print(f"[TX] {command}")
            except serial.SerialException as e:
                print(f"[TX Error] {e}")

    # --- Background Loops ---

    def _reader_loop(self):
        """Dedicated thread for parsing incoming binary streams from Nextion."""
        while self.running and self.ser and self.ser.is_open:
            try:
                if self.ser.in_waiting > 0:
                    frame = self.ser.read_until(NextionProtocol.TERMINATOR)
                    if not frame or len(frame) < 4:
                        continue

                    header = frame[0]
                    # Touch Component ID Event
                    if header == 0x65 and len(frame) >= 7:
                        event = TouchEvent(
                            event_type="ID",
                            page=frame[1],
                            component=frame[2],
                            action=frame[3]
                        )
                        self.event_queue.put(event)

                    # Touch Coordinate Event
                    elif header == 0x67 and len(frame) >= 9:
                        event = TouchEvent(
                            event_type="XY",
                            x=frame[1] | (frame[2] << 8),
                            y=frame[3] | (frame[4] << 8),
                            state=frame[5]
                        )
                        self.event_queue.put(event)

                time.sleep(0.02)
            except Exception as e:
                print(f"[Reader Exception] {e}")
                break

    def _event_dispatcher_loop(self):
        """Processes event queue items and handles idle state transitions."""
        while self.running:
            try:
                # Poll queue for touch events with timeout to evaluate idle home timer
                event = self.event_queue.get(timeout=0.2)
                self.last_action_time = time.time()
                self._handle_touch_event(event)

            except queue.Empty:
                # Handle auto-return timeout loop
                if self.current_page != 0 and (time.time() - self.last_action_time > self.auto_home_timeout):
                    print("[Nextion] Inactivity detected, navigating home.")
                    self.go_home()

    # --- Event Handler Router ---

    def _handle_touch_event(self, event: TouchEvent):
        if event.event_type == "ID":
            event_key = f"{event.page}-{event.component}"
            print(f"[Event] Touch ID: {event_key} (Action: {event.action})")

            if event_key == "4-6":
                self.go_home()
            elif event_key == "4-7":
                self.show_metrics()
            elif event_key == "4-8":
                self.show_system_info()
            elif event_key == "4-9":
                self.show_serial_page()

        elif event.event_type == "XY":
            print(f"[Event] Coordinate Touch: x={event.x}, y={event.y}")
            # Resets activity clock without triggering page transitions

    # --- UI Actions ---

    def go_home(self):
        self.current_page = 0
        self.send_command('page 0')
        time.sleep(0.1)
        self.send_command('sendxy=1')

    def show_metrics(self):
        self.current_page = 4
        print("[UI] Loading System Metrics...")
        try:
            time_str = time.strftime("%d/%m/%Y %I:%M %p")
            mem = subprocess.check_output("free -g | awk 'NR==2{printf \"%dG / %dG\", $3,$2}'", shell=True).decode().strip()
            disk = subprocess.check_output("df -h | awk '$NF==\"/\"{printf \"%dG / %dG\", $3,$2}'", shell=True).decode().strip()
            cpu = subprocess.check_output("top -bn1 | grep load | awk '{printf \"%.2f%%\", $(NF-2)}'", shell=True).decode().strip()

            self.send_command('page 4')
            self.send_command('b43.pic=33')
            self.send_command('b43.pic2=34')
            self.send_command('t40.txt="SYSTEM"')
            self.send_command('t41.txt_maxl=20')
            self.send_command(f't41.txt="{time_str}"')
            self.send_command(f't42.txt="RAM:  {mem}"')
            self.send_command(f't43.txt="DSK: {disk}"')
            self.send_command(f't44.txt="CPU: {cpu}"')
        except Exception as e:
            print(f"[Error] Failed fetching system metrics: {e}")

    def show_system_info(self):
        self.current_page = 4
        print("[UI] Loading System Info...")
        model = self.config_rpc.get_key_value_string("hardware.scannerModel")
        ver = self.config_rpc.get_key_value_string("system.releaseVersion")
        date = self.config_rpc.get_key_value_string("system.releaseDate")

        self.send_command('page 4')
        self.send_command('b43.pic=33')
        self.send_command('b43.pic2=34')
        self.send_command('t40.txt="SYSTEM INFO"')
        self.send_command(f't41.txt="Model: {model}"')
        self.send_command(f't42.txt="Version: {ver}"')
        self.send_command(f't43.txt="Rel: {date}"')
        self.send_command('t44.txt="Nextion Powered"')

    def show_serial_page(self):
        self.current_page = 3
        print("[UI] Loading Serial Page...")
        sn = self.config_rpc.get_key_value_string("system.A360SerialNumber")

        self.send_command('page 3')
        self.send_command('vis b30,0')
        self.send_command('sendxy=1')
        self.send_command(f't31.txt="VX-A360\r\n{sn}\r\nRev. A\r\nVXD Rev. A"')

    # --- Context Manager Support ---
    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.stop()