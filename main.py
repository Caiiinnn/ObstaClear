import cv2
import time

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics.texture import Texture
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.uix.button import Button
from kivy.utils import platform

if platform == "android":
    from modules.camera_android import Camera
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

class ObstaClearApp(App):

    def build(self):

        self.camera = Camera()
        self.detector_worker = None

        self.camera_running = False
        self.camera_wait_event = None
        self.texture = None

        self.display_frame_count = 0
        self.display_total_time = 0
        self.display_max_time = 0

        self.voice = VoiceGuidance()

        layout = BoxLayout(
            orientation="vertical",
            padding=15,
            spacing=10
        )

        self.title_label = Label(
            text="OBSTACLEAR",
            font_size="28sp",
            bold=True,
            size_hint=(1, 0.10)
        )

        self.status_label = Label(
            text="System Status: Ready",
            font_size="16sp",
            size_hint=(1, 0.08)
        )

        self.camera_display = Image(
            size_hint=(1, 0.60)
        )

        self.detection_label = Label(
            text="Detected Objects: None",
            font_size="14sp",
            size_hint=(1, 0.12)
        )

        self.camera_button = Button(
            text="START DETECTION",
            size_hint=(1, 0.10)
        )

        self.camera_button.bind(
            on_press=self.toggle_camera
        )

        layout.add_widget(self.title_label)
        layout.add_widget(self.status_label)
        layout.add_widget(self.camera_display)
        layout.add_widget(self.detection_label)
        layout.add_widget(self.camera_button)

        return layout

    def on_start(self):
        self.start_detection()

    def start_detection(self):

        if self.camera_running or self.camera_wait_event is not None:
            return

        self.status_label.text = "Starting camera..."

        result = self.camera.start(
            on_ready=self._on_camera_ready,
            on_error=self._on_camera_error
        )

        if result is False:
            self.status_label.text = (
                "Camera unavailable: " + self.camera.error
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
            self.update_display,
            1.0 / 15.0
        )

    def _on_camera_error(self, error):

        if self.camera_wait_event is not None:
            self.camera_wait_event.cancel()
            self.camera_wait_event = None

        self.camera.stop()

        self.camera_running = False
        self.status_label.text = "Camera Error: " + error
        self.camera_button.text = "START DETECTION"

    def update_display(self, dt):

        display_start = time.perf_counter()

        if self.detector_worker is None:
            return

        if self.detector_worker.error:
            error_message = self.detector_worker.error

            self.stop_detection(
                error_message = "AI Error: " + error_message
            )
            return

        success, frame = self.camera.read_frame()

        if not success:
            return

        frame = cv2.flip(frame, 1)

        self.detector_worker.submit_frame(frame)

        detections = self.detector_worker.read_result() or []
        self.voice.process_detections(detections)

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

        self.status_label.text = "System Status: AI Running"

        # Convert image for Kivy.
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        height, width, channels = frame.shape

        if self.texture is None:
            self.texture = Texture.create(
                size=(width, height),
                colorfmt="rgb"
            )
            self.texture.flip_vertical()

        self.texture.blit_buffer(
            frame.tobytes(),
            colorfmt="rgb",
            bufferfmt="ubyte"
        )

        self.camera_display.texture = self.texture

        if detections:
            object_names = [
                f'{item["label"]} - {item["position"]}'
                for item in detections
            ]

            self.detection_label.text = (
                "Detected: " + ", ".join(object_names[:5])
            )
        else:
            self.detection_label.text = "Detected Objects: None"

        display_elapsed = time.perf_counter() - display_start

        self.display_frame_count += 1
        self.display_total_time += display_elapsed
        self.display_max_time = max(
            self.display_max_time,
            display_elapsed
        )

        if self.display_frame_count >= 60:
            print(
                "DISPLAY AVG:",
                round(
                    self.display_total_time /
                    self.display_frame_count * 1000,
                    2
                ),
                "ms | MAX:",
                round(self.display_max_time * 1000, 2),
                "ms"
            )

            self.display_frame_count = 0
            self.display_total_time = 0
            self.display_max_time = 0

    def stop_detection(self, error_message=None):

        Clock.unschedule(self.update_display)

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
