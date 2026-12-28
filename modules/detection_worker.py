import threading
import time

from kivy.utils import platform

if platform == "android":
    from modules.detection_android import ObstacleDetector
else:
    from modules.detection import ObstacleDetector

class DetectionWorker:

    def __init__(self, camera, model_path, java_detector_class=None):

        self.camera = camera
        self.model_path = model_path

        self.java_detector_class = java_detector_class

        self.running = False
        self.thread = None
        self.ready = False

        self.latest_frame = None
        self.latest_detections = []

        self.lock = threading.Lock()
        self.error = None

    def start(self):

        self.running = True

        self.thread = threading.Thread(
            target=self._detection_loop,
            daemon=True
        )

        self.thread.start()

    def submit_frame(self, frame):
        with self.lock:
            self.latest_frame = frame.copy()

    def _detection_loop(self):

        detector = None

        try:
            if platform == "android":
                detector = ObstacleDetector(
                    self.model_path,
                    self.java_detector_class
                )
            else:
                detector = ObstacleDetector(self.model_path)

            self.ready = True

            target_interval = 1.0 / 3.0

            frame_count = 0
            benchmark_start = time.perf_counter()
            total_inference_time = 0

            while self.running:
                start_time = time.perf_counter()

                with self.lock:
                    frame = self.latest_frame
                    self.latest_frame = None

                if frame is None:
                    time.sleep(0.01)
                    continue

                inference_start = time.perf_counter()

                detections = detector.detect(frame)

                inference_time = time.perf_counter() - inference_start

                total_inference_time += inference_time
                frame_count += 1

                if frame_count >= 30:
                    average = total_inference_time / frame_count

                    print(
                        "Average inference time:",
                        round(average * 1000, 2),
                        "ms"
                    )

                    print(
                        "Detection FPS:",
                        round(
                            frame_count /
                            (time.perf_counter() - benchmark_start),
                            2
                        )
                    )

                    frame_count = 0
                    total_inference_time = 0
                    benchmark_start = time.perf_counter()

                with self.lock:
                    self.latest_detections = detections

                elapsed = time.perf_counter() - start_time
                remaining = target_interval - elapsed

                if remaining > 0:
                    time.sleep(remaining)

        except Exception as error:
            self.error = str(error)
            print("Detection error:", error)

        finally:
            if detector is not None:
                try:
                    detector.close()
                except Exception as error:
                    print("Detector cleanup error:", error)

            print("Detection worker finished.")

    def read_result(self):
        with self.lock:
            return self.latest_detections.copy()

    def stop(self):

        self.running = False

        if self.thread is not None:
            self.thread.join(timeout=3)

            if not self.thread.is_alive():
                self.thread = None

        with self.lock:
            self.latest_frame = None
            self.latest_detections = []

        print("AI detection stopped.")
