
import cv2
import threading
import time


class Camera:

    def __init__(self, camera_index=0):
        self.camera_index = camera_index
        self.capture = None

        self.latest_frame = None
        self.lock = threading.Lock()

        self.running = False
        self.thread = None
        self.error = ""

    def start(self, on_ready=None, on_error=None):

        if self.running:
            return True

        if self.thread is not None and self.thread.is_alive():
            self.error = "Previous camera thread is still stopping."
            return False

        self.error = ""
        self.thread = None

        self.capture = cv2.VideoCapture(
            self.camera_index,
            cv2.CAP_DSHOW
        )

        if not self.capture.isOpened():
            print("DirectShow failed. Trying default camera backend...")

            self.capture.release()
            self.capture = cv2.VideoCapture(self.camera_index)

        if not self.capture.isOpened():
            self.capture.release()
            self.capture = None
            self.error = "Unable to access camera."
            print(self.error)
            return False

        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 320)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 240)

        self.capture.set(
            cv2.CAP_PROP_FOURCC,
            cv2.VideoWriter_fourcc(*"MJPG")
        )

        self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        with self.lock:
            self.latest_frame = None

        self.running = True

        self.thread = threading.Thread(
            target=self._capture_loop,
            args=(self.capture,),
            daemon=True
        )

        self.thread.start()

        print("Camera successfully started!")
        return True

    def _capture_loop(self, capture):

        try:
            while self.running:

                success, frame = capture.read()

                if not self.running:
                    break

                if success:
                    with self.lock:
                        self.latest_frame = frame
                else:
                    time.sleep(0.01)

        except Exception as error:
            if self.running:
                self.error = str(error)
                self.running = False
                print("Camera capture error:", error)

    def read_frame(self):

        with self.lock:
            if self.latest_frame is None:
                return False, None

            return True, self.latest_frame.copy()

    def stop(self):

        self.running = False

        capture = self.capture

        if capture is not None:
            try:
                capture.release()
            except Exception as error:
                print("Camera release error:", error)

        if self.thread is not None:
            self.thread.join(timeout=2)

            if not self.thread.is_alive():
                self.thread = None

        self.capture = None

        with self.lock:
            self.latest_frame = None

        print("Camera stopped.")
