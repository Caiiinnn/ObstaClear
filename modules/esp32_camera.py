
import time

import cv2
import numpy as np

from jnius import autoclass
from kivy.clock import Clock


class Esp32Camera:

    STARTUP_TIMEOUT = 20.0
    POLL_INTERVAL = 0.25

    def __init__(self, wifi_manager, stream_url):
        self.wifi_manager = wifi_manager
        self.stream_url = stream_url

        self.bridge = None
        self.running = False
        self.start_requested = False

        self.error = ""
        self.start_time = 0.0

        self.on_ready = None
        self.on_error = None

        self.poll_event = None

    def start(self, on_ready=None, on_error=None):

        if self.running:
            return True

        if self.start_requested:
            return None

        self.error = ""
        self.on_ready = on_ready
        self.on_error = on_error
        self.start_requested = True
        self.start_time = time.monotonic()

        try:
            if not self.wifi_manager.is_connected():
                raise RuntimeError(
                    "Connect to the ESP32-CAM Wi-Fi network first."
                )

            network = self.wifi_manager.get_network()

            if network is None:
                raise RuntimeError(
                    "ESP32-CAM Wi-Fi network is unavailable."
                )

            StreamBridge = autoclass(
                "org.obstaclear.network.Esp32StreamBridge"
            )

            self.bridge = StreamBridge

            result = self.bridge.start(
                network,
                self.stream_url
            )

            if not result:
                raise RuntimeError(
                    str(self.bridge.getError())
                )

            self.poll_event = Clock.schedule_interval(
                self._poll_stream,
                self.POLL_INTERVAL
            )

            return None

        except Exception as e:
            self.error = str(e)
            self.start_requested = False
            self._notify_error()
            return False

    def _poll_stream(self, dt):

        if not self.start_requested or self.bridge is None:
            return False

        try:
            if self.bridge.isReady():

                self.running = True
                self.start_requested = False

                if self.on_ready:
                    self.on_ready()

                return False

            if time.monotonic() - self.start_time > self.STARTUP_TIMEOUT:

                bridge_error = str(self.bridge.getError())

                self.error = (
                    bridge_error
                    or "Timed out waiting for the ESP32-CAM video stream."
                )

                self._stop_polling()
                self.bridge.stop()

                self.bridge = None
                self.start_requested = False

                self._notify_error()
                return False

            return True

        except Exception as e:
            self.error = str(e)
            self._stop_polling()

            if self.bridge is not None:
                try:
                    self.bridge.stop()
                except Exception:
                    pass

            self.bridge = None
            self.start_requested = False

            self._notify_error()
            return False

    def read_frame(self):

        if not self.running or self.bridge is None:
            return False, None

        try:
            bridge_error = str(self.bridge.getError())

            if bridge_error:
                self.error = bridge_error
                return False, None

            self.error = ""

            if not self.bridge.isReady():
                return False, None

            jpeg_data = self.bridge.getLatestFrame()

            if jpeg_data is None:
                return False, None

            jpeg_array = np.frombuffer(
                bytes(jpeg_data),
                dtype=np.uint8
            )

            if jpeg_array.size == 0:
                return False, None

            frame = cv2.imdecode(
                jpeg_array,
                cv2.IMREAD_COLOR
            )

            if frame is None:
                self.error = "Could not decode the ESP32-CAM video frame."
                return False, None

            return True, frame

        except Exception as e:
            self.error = str(e)
            print("ESP32 camera frame error:", self.error)
            return False, None

    def is_ready(self):

        if not self.running or self.bridge is None:
            return False

        try:
            bridge_error = str(self.bridge.getError())

            if bridge_error:
                self.error = bridge_error
                return False

            self.error = ""
            return bool(self.bridge.isReady())

        except Exception as e:
            self.error = str(e)
            return False

    def _stop_polling(self):

        if self.poll_event is not None:
            self.poll_event.cancel()
            self.poll_event = None

    def _notify_error(self):

        if self.on_error:
            try:
                self.on_error(self.error)
            except Exception as e:
                print("ESP32 camera callback error:", e)

    def stop(self):

        self.start_requested = False
        self.running = False

        self._stop_polling()

        try:
            if self.bridge is not None:
                self.bridge.stop()

        except Exception as e:
            print("ESP32 camera stop error:", e)

        finally:
            self.bridge = None
            self.error = ""
            self.on_ready = None
            self.on_error = None

        print("ESP32 camera stopped.")
