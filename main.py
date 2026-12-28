import cv2
import time
import threading

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics.texture import Texture
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.uix.button import Button
from kivy.utils import platform
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.metrics import dp
from kivy.graphics import Color, RoundedRectangle, Rectangle

from modules.camera_settings_screen import CameraSettingsScreen

if platform == "android":
    from modules.camera_android import Camera
    from modules.esp32_wifi import Esp32Wifi
    from modules.esp32_camera import Esp32Camera
else:
    from modules.camera import Camera

from modules.detection_worker import DetectionWorker

if platform == "android":
    from modules.detection_android import load_java_detector_class

if platform == "android":
    from modules.voice_guidance_android import VoiceGuidance
else:
    from modules.voice_guidance import VoiceGuidance

MODEL_PATH = "assets/models/yolov8n_320.onnx"

def set_widget_background(widget, color, radius=16):
    with widget.canvas.before:
        Color(*color)
        background = RoundedRectangle(
            radius=[dp(radius)]
        )

    def update_background(instance, value):
        background.pos = instance.pos
        background.size = instance.size

    widget.bind(
        pos=update_background,
        size=update_background
    )

class ObstaClearApp(App):
    def create_splash_screen(self):

        splash_screen = Screen(name="splash")

        layout = BoxLayout(
            orientation="vertical",
            padding=[dp(20), dp(10), dp(20), dp(10)],
            spacing=dp(8)
        )

        with layout.canvas.before:
            Color(0.015, 0.045, 0.16, 1)
            self.splash_background = Rectangle(
                pos=layout.pos,
                size=layout.size
            )

        def update_background(instance, value):
            self.splash_background.pos = instance.pos
            self.splash_background.size = instance.size

        layout.bind(
            pos=update_background,
            size=update_background
        )

        # Top spacing
        layout.add_widget(
            Label(text="", size_hint=(1, 0.34))
        )

        # App name
        title = Label(
            text="[color=ffffff]OBSTA[/color][color=00dfff]CLEAR[/color]",
            markup=True,
            font_name="assets/fonts/Rajdhani-Bold.ttf",
            font_size="38sp",
            bold=False,
        size_hint=(1, 0.10)
        )

        layout.add_widget(title)

        # Tagline
        tagline = Label(
            text="See Ahead. Move Safely.",
            font_size="17sp",
            italic=True,
            color=(1, 1, 1, 1),
            size_hint=(1, 0.07)
        )

        layout.add_widget(tagline)

        # Spacing
        layout.add_widget(
            Label(text="", size_hint=(1, 0.18))
        )

        # Loading indicator
        self.loading_label = Label(
            text="Loading",
            font_size="17sp",
            color=(0.85, 0.95, 1, 1),
            size_hint=(1, 0.07)
        )

        layout.add_widget(self.loading_label)

        # Bottom spacing
        layout.add_widget(
            Label(text="", size_hint=(1, 0.24))
        )

        splash_screen.add_widget(layout)

        return splash_screen

    def animate_loading(self, dt):
        dots = getattr(self, "loading_dots", 0)

        dots = (dots + 1) % 4

        self.loading_dots = dots

        self.loading_label.text = "Loading" + ("." * dots)

    def build(self):

        self.phone_camera = Camera()
        self.camera = self.phone_camera

        self.esp32_wifi = Esp32Wifi() if platform == "android" else None
        self.esp32_camera = None

        self.camera_source = "phone"
        self.detector_worker = None

        self._restart_detection_on_return = False

        self.camera_running = False
        self.camera_wait_event = None
        self.texture = None
        self.preview_thread = None
        self.preview_running = False

        self.preview_lock = threading.Lock()
        self.latest_preview = None
        self.latest_preview_detections = []

        self.performance_lock = threading.Lock()

        self.preview_frame_count = 0
        self.display_frame_count = 0

        self.preview_fps = 0
        self.display_fps = 0

        self.performance_last_update = time.perf_counter()

        self.display_frame_count = 0
        self.display_total_time = 0
        self.display_max_time = 0

        self.voice = VoiceGuidance()

        
        # MAIN SCREEN - CONCEPT PREVIEW LAYOUT

        layout = BoxLayout(
            orientation="vertical",
            padding=[
                dp(12),
                dp(32),
                dp(12),
                dp(40)
            ],
            spacing=dp(7)
        )

        set_widget_background(
            layout,
            (0.035, 0.075, 0.11, 1),
            radius=0
        )

        # HEADER

        header = BoxLayout(
            orientation="vertical",
            size_hint=(1, 0.10),
            spacing=dp(1)
        )

        self.title_label = Label(
            text="OBSTACLEAR",
            font_size="25sp",
            bold=True,
            color=(1, 1, 1, 1),
            halign="left",
            valign="middle"
        )

        subtitle = Label(
            text="SMART OBSTACLE DETECTION",
            font_size="10sp",
            color=(0.55, 0.72, 0.82, 1),
            halign="left"
        )

        header.add_widget(self.title_label)
        header.add_widget(subtitle)

        # SYSTEM STATUS PANEL

        status_panel = BoxLayout(
            orientation="horizontal",
            padding=dp(8),
            size_hint=(1, 0.06)
        )

        set_widget_background(
            status_panel,
            (0.07, 0.17, 0.17, 1),
            radius=10
        )

        self.status_label = Label(
            text="SYSTEM STATUS: READY",
            font_size="12sp",
            bold=True,
            color=(0.35, 0.9, 0.65, 1),
            halign="left",
            valign="middle"
        )

        status_panel.add_widget(self.status_label)

        # LIVE CAMERA PREVIEW

        preview_panel = BoxLayout(
            orientation="vertical",
            padding=dp(5),
            spacing=dp(3),
            size_hint=(1, 0.42)
        )

        set_widget_background(
            preview_panel,
            (0.09, 0.15, 0.20, 1),
            radius=14
        )

        preview_heading = Label(
            text="LIVE CAMERA FEED",
            font_size="11sp",
            bold=True,
            color=(0.55, 0.82, 0.9, 1),
            size_hint=(1, 0.12)
        )

        self.camera_display = Image(
            size_hint=(1, 0.88),
            allow_stretch=True,
            keep_ratio=True
        )

        preview_panel.add_widget(preview_heading)
        preview_panel.add_widget(self.camera_display)

        # LATEST DETECTION PANEL

        detection_panel = BoxLayout(
            orientation="vertical",
            padding=dp(10),
            spacing=dp(3),
            size_hint=(1, 0.16)
        )

        set_widget_background(
            detection_panel,
            (0.08, 0.14, 0.19, 1),
            radius=12
        )

        detection_heading = Label(
            text="LATEST DETECTION",
            font_size="11sp",
            bold=True,
            color=(0.55, 0.82, 0.9, 1),
            size_hint=(1, 0.30),
            halign="left"
        )

        self.detection_label = Label(
            text="No obstacles detected",
            font_size="14sp",
            color=(1, 1, 1, 1),
            halign="left",
            valign="middle",
            size_hint=(1, 0.70)
        )

        self.detection_label.bind(
            size=lambda instance, value: setattr(
                instance,
                "text_size",
                (value[0], None)
            )
        )

        detection_panel.add_widget(detection_heading)
        detection_panel.add_widget(self.detection_label)

        # PERFORMANCE AND VOICE STATUS CARDS

        metrics_panel = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint=(1, 0.10)
        )

        self.preview_metric_label = Label(
            text="PREVIEW\n0 FPS",
            font_size="10sp",
            bold=True,
            color=(0.65, 0.85, 0.9, 1)
        )
        set_widget_background(
            self.preview_metric_label,
            (0.08, 0.14, 0.19, 1),
            radius=9
        )

        self.display_metric_label = Label(
            text="DISPLAY\n0 FPS",
            font_size="10sp",
            bold=True,
            color=(0.65, 0.85, 0.9, 1)
        )
        set_widget_background(
            self.display_metric_label,
            (0.08, 0.14, 0.19, 1),
            radius=9
        )

        self.voice_status_label = Label(
            text="VOICE\nSTARTING",
            font_size="10sp",
            bold=True,
            color=(0.35, 0.9, 0.65, 1)
        )
        set_widget_background(
            self.voice_status_label,
            (0.08, 0.14, 0.19, 1),
            radius=9
        )

        metrics_panel.add_widget(self.preview_metric_label)
        metrics_panel.add_widget(self.display_metric_label)
        metrics_panel.add_widget(self.voice_status_label)

        # START / STOP DETECTION

        self.camera_button = Button(
            text="START DETECTION",
            size_hint=(1, 0.09),
            background_normal="",
            background_down="",
            background_color=(0.08, 0.43, 0.32, 1),
            color=(1, 1, 1, 1),
            font_size="16sp",
            bold=True
        )

        self.camera_button.bind(
            on_press=self.toggle_camera
        )

        # CAMERA SETTINGS

        self.settings_button = Button(
            text="CAMERA SETTINGS",
            size_hint=(1, 0.07),
            background_normal="",
            background_down="",
            background_color=(0.12, 0.23, 0.31, 1),
            color=(1, 1, 1, 1),
            font_size="13sp",
            bold=True
        )

        self.settings_button.bind(
            on_press=self.open_camera_settings
        )

        # MAIN SCREEN ORDER

        layout.add_widget(header)
        layout.add_widget(status_panel)
        layout.add_widget(preview_panel)
        layout.add_widget(detection_panel)
        layout.add_widget(metrics_panel)
        layout.add_widget(self.camera_button)
        layout.add_widget(self.settings_button)

        main_screen = Screen(name="main")
        main_screen.add_widget(layout)

        self.settings_screen = CameraSettingsScreen(
            on_back=self.show_main_screen,
            on_source_change=self.on_camera_source_selected,
            on_connect=self.connect_esp32_camera,
            on_disconnect=self.disconnect_esp32_camera,
            current_source=self.camera_source,
            name="camera_settings"
        )

        self.screen_manager = ScreenManager()

        self.splash_screen = self.create_splash_screen()

        self.screen_manager.add_widget(self.splash_screen)
        self.screen_manager.add_widget(main_screen)
        self.screen_manager.add_widget(self.settings_screen)

        self.screen_manager.current = "splash"

        self.loading_dots = 0

        Clock.schedule_interval(
            self.animate_loading,
            0.45
        )

        return self.screen_manager

    def open_camera_settings(self, instance):
        self.screen_manager.current = "camera_settings"

    def show_main_screen(self):
        self.screen_manager.current = "main"

        if self._restart_detection_on_return:
            self._restart_detection_on_return = False

            Clock.schedule_once(
                lambda dt: self.start_detection(),
                0.2
            )

    def connect_esp32_camera(self, ssid, password):

        if platform != "android" or self.esp32_wifi is None:
            self.settings_screen.set_connection_status(
                "ESP32-CAM connection is only available on Android."
            )
            return

        if self.esp32_wifi.is_connected():
            self.settings_screen.set_connection_status(
                "Wi-Fi is already connected. Checking video stream...",
                connected=True
            )
            return

        result = self.esp32_wifi.connect(
            ssid,
            password,
            on_connected=self._on_esp32_wifi_connected,
            on_error=self._on_esp32_wifi_error
        )

        if result is False:
            self.settings_screen.set_connection_status(
                self.esp32_wifi.error or "Could not start Wi-Fi connection."
            )

    def _on_esp32_wifi_connected(self):

        self.settings_screen.set_connection_status(
            "Wi-Fi connected. Starting camera video stream..."
        )

        self.esp32_camera = Esp32Camera(
            self.esp32_wifi,
            "http://192.168.4.1:81/stream"
        )

        result = self.esp32_camera.start(
            on_ready=self._on_esp32_stream_ready,
            on_error=self._on_esp32_stream_error
        )

        if result is False:
            self._on_esp32_stream_error(
                self.esp32_camera.error
            )

    def _on_esp32_stream_ready(self):

        self.settings_screen.set_connection_status(
            "ESP32-CAM connected. Video stream is ready. "
            "Select ESP32-CAM as your camera source.",
            connected=True
        )

    def _on_esp32_wifi_error(self, error):

        if self.esp32_camera is not None:
            self.esp32_camera.stop()
            self.esp32_camera = None

        self.esp32_wifi.disconnect()

        self.settings_screen.set_connection_status(
            "Wi-Fi connection failed: " + str(error)
        )

    def _on_esp32_stream_error(self, error):

        if self.esp32_camera is not None:
            self.esp32_camera.stop()
            self.esp32_camera = None

        if self.esp32_wifi is not None:
            self.esp32_wifi.disconnect()

        self.settings_screen.set_connection_status(
            "Camera stream failed: " + str(error)
        )

    def disconnect_esp32_camera(self):

        if self.camera_running or self.camera_wait_event is not None:
            self.stop_detection()

        if self.esp32_camera is not None:
            self.esp32_camera.stop()
            self.esp32_camera = None

        if self.esp32_wifi is not None:
            self.esp32_wifi.disconnect()

        self.camera = self.phone_camera
        self.camera_source = "phone"

        self.settings_screen.current_source = "phone"
        self.settings_screen.update_source_buttons()

        self.settings_screen.set_connection_status(
            "ESP32-CAM disconnected."
        )

    def on_camera_source_selected(self, source):

        if source not in ("phone", "esp32"):
            return False, "Unknown camera source."

        if source == "esp32" and self.esp32_camera is None:
            return (
                False,
                "Connect to ESP32-CAM and wait for the video stream first."
            )

        was_running = (
            self.camera_running
            or self.camera_wait_event is not None
        )

        if was_running:
            self.stop_detection()

        if source == "phone":
            self.camera = self.phone_camera
            self.camera_source = "phone"

            message = "Phone Camera selected successfully."

        else:
            self.camera = self.esp32_camera
            self.camera_source = "esp32"

            message = "ESP32-CAM selected successfully."

        self._restart_detection_on_return = was_running

        return True, message
    
    def on_start(self):

        Clock.schedule_once(
            lambda dt: self.start_detection(),
            0.5
        )

    def start_detection(self):

        if self.camera_running or self.camera_wait_event is not None:
            return

        self.status_label.text = "Starting camera..."

        result = self.camera.start(
            on_ready=self._on_camera_ready,
            on_error=self._on_camera_error
        )

        if result is False:
            self._on_camera_error(
                self.camera.error or "Unable to start camera."
            )
            return

        if result is None:
            self.status_label.text = "Waiting for camera permission..."

        self.camera_wait_event = Clock.schedule_interval(
            self._wait_for_camera_frame,
            0.1
        )

    def _wait_for_camera_frame(self, dt):

        if self.camera.error:
            self._on_camera_error(self.camera.error)
            return False

        if not self.camera.running:
            return True

        if not self.camera.is_ready():
            return True

        success, frame = self.camera.read_frame()

        if not success:
            return True

        if self.camera_wait_event is not None:
            self.camera_wait_event.cancel()
            self.camera_wait_event = None

        self._on_camera_ready()
        return False
            
    def _on_camera_ready(self):

        if self.camera_running:
            return

        self.camera_running = True

        self.status_label.text = "Loading AI model..."
        self.camera_button.text = "STOP DETECTION"

        java_detector_class = None

        if platform == "android":
            try:
                java_detector_class = load_java_detector_class()
            except Exception as error:
                self._on_camera_error(
                    "AI Java class loading failed: " + str(error)
                )
                return

        self.detector_worker = DetectionWorker(
            self.camera,
            MODEL_PATH,
            java_detector_class=java_detector_class
        )

        self.detector_worker.start()

        Clock.schedule_interval(
            self.check_model_ready,
            0.1
        )

        self.preview_running = True

        self.preview_thread = threading.Thread(
            target=self._preview_loop,
            daemon=True
        )

        self.preview_thread.start()

        Clock.schedule_interval(
            self.update_display,
            1.0 / 15.0
        )

    def check_model_ready(self, dt):

        if self.detector_worker is None:
            return False

        if self.detector_worker.error:
            self.screen_manager.current = "main"
            self.status_label.text = (
                "AI Error: " + self.detector_worker.error
            )
            return False

        if self.detector_worker.ready:
            self.screen_manager.current = "main"
            return False

        return True

    def _on_camera_error(self, error):

        if self.camera_wait_event is not None:
            self.camera_wait_event.cancel()
            self.camera_wait_event = None

        self.camera.stop()

        self.camera_running = False
        self.status_label.text = "Camera Error: " + error
        self.camera_button.text = "START DETECTION"
        self.screen_manager.current = "main"

    def _preview_loop(self):

        while self.preview_running and self.camera.running:

            success, frame = self.camera.read_frame()

            if not success:
                time.sleep(0.01)
                continue

            rotation = getattr(
                self.camera,
                "rotation_degrees",
                0
            )

            if rotation == 90:
                frame = cv2.rotate(
                    frame,
                    cv2.ROTATE_90_CLOCKWISE
                )

            elif rotation == 180:
                frame = cv2.rotate(
                    frame,
                    cv2.ROTATE_180
                )

            elif rotation == 270:
                frame = cv2.rotate(
                    frame,
                    cv2.ROTATE_90_COUNTERCLOCKWISE
                )

            self.detector_worker.submit_frame(frame)

            detections = self.detector_worker.read_result() or []

            for item in detections:

                x, y, w, h = item["box"]

                label = (
                    f'{item["label"]} '
                    f'{item["confidence"]:.0%} '
                    f'{item["position"]}'
                )

                cv2.rectangle(
                    frame,
                    (x, y),
                    (x + w, y + h),
                    (0, 255, 0),
                    2
                )

                cv2.putText(
                    frame,
                    label,
                    (x, max(y - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 0),
                    2
                )

            frame = cv2.cvtColor(
                frame,
                cv2.COLOR_BGR2RGB
            )

            height, width, channels = frame.shape

            preview_data = frame.tobytes()

            with self.preview_lock:
                self.latest_preview = (
                    width,
                    height,
                    preview_data
                )

                self.latest_preview_detections = detections

            with self.performance_lock:
                self.preview_frame_count += 1

            time.sleep(1.0 / 15.0)

    def update_display(self, dt):

        if self.detector_worker is None:
            return

        if self.detector_worker.error:
            error_message = self.detector_worker.error

            self.stop_detection(
                error_message="AI Error: " + error_message
            )
            return

        with self.preview_lock:
            preview = self.latest_preview
            detections = self.latest_preview_detections.copy()

        if preview is None:
            return

        width, height, preview_data = preview

        if self.texture is None:
            self.texture = Texture.create(
                size=(width, height),
                colorfmt="rgb"
            )
            self.texture.flip_vertical()

        self.texture.blit_buffer(
            preview_data,
            colorfmt="rgb",
            bufferfmt="ubyte"
        )

        self.camera_display.texture = self.texture

        with self.performance_lock:
            self.display_frame_count += 1

            now = time.perf_counter()
            elapsed = now - self.performance_last_update

            if elapsed >= 1.0:

                self.preview_fps = (
                    self.preview_frame_count / elapsed
                )

                self.display_fps = (
                    self.display_frame_count / elapsed
                )

                self.preview_frame_count = 0
                self.display_frame_count = 0

                self.performance_last_update = now

                self.preview_metric_label.text = (
                    f"PREVIEW\n{self.preview_fps:.1f} FPS"
                )

                self.display_metric_label.text = (
                    f"DISPLAY\n{self.display_fps:.1f} FPS"
                )

        if self.voice.error:
            self.voice_status_label.text = "VOICE\nERROR"
            self.voice_status_label.color = (1, 0.4, 0.4, 1)

        elif self.voice.initialized:
            self.voice_status_label.text = "VOICE\nREADY"
            self.voice_status_label.color = (0.35, 0.9, 0.65, 1)

        else:
            self.voice_status_label.text = "VOICE\nSTARTING"
            self.voice_status_label.color = (0.9, 0.75, 0.35, 1)

        self.voice.process_detections(detections)

        self.status_label.text = "System Status: AI Running"

        if detections:
            object_names = [
                f'{item["label"]} - {item["position"]}'
                for item in detections
            ]

            visible_objects = object_names[:3]

            remaining = len(object_names) - len(visible_objects)

            message = "Detected: " + ", ".join(visible_objects)

            if remaining > 0:
                message += f" + {remaining} more"

            self.detection_label.text = message

        else:
            self.detection_label.text = "Detected Objects: None"

    def stop_detection(self, error_message=None):

        Clock.unschedule(self.update_display)

        self.preview_running = False

        if self.preview_thread is not None:
            self.preview_thread.join(timeout=2)

        if (self.preview_thread is not None and not self.preview_thread.is_alive()):
            self.preview_thread = None

        with self.preview_lock:
            self.latest_preview = None
            self.latest_preview_detections = []

        if self.camera_wait_event is not None:
            self.camera_wait_event.cancel()
            self.camera_wait_event = None

        if self.detector_worker is not None:
            self.detector_worker.stop()
            self.detector_worker = None

        self.camera.stop()

        self.camera_running = False
        self.texture = None

        self.camera_display.texture = None

        if error_message:
            self.status_label.text = error_message
        else:
            self.status_label.text = "System Status: Stopped"
        self.detection_label.text = "Detected Objects: None"
        self.camera_button.text = "START DETECTION"

    def toggle_camera(self, instance):

        if self.camera_running:
            self.stop_detection()
        else:
            self.start_detection()

    def on_stop(self):
        self.stop_detection()

        if hasattr(self, "voice"):
            self.voice.stop()


if __name__ == "__main__":
    ObstaClearApp().run()
