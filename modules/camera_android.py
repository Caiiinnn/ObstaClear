
import cv2
import numpy as np

from jnius import autoclass
from android.permissions import (
    Permission,
    check_permission,
    request_permissions
)


class Camera:

    def __init__(self, camera_index=0):
        self.running = False
        self.bridge = None
        self.error = ""
        self.on_ready = None
        self.on_error = None
        self.start_requested = False
        self.rotation_degrees = 0

    def start(self, on_ready=None, on_error=None):

        if self.running:
            return True

        self.error = ""

        self.start_requested = True
        self.on_ready = on_ready
        self.on_error = on_error

        try:
            if check_permission(Permission.CAMERA):
                return self._start_bridge()

            request_permissions(
                [Permission.CAMERA],
                self._permission_callback
            )

            return None  # Permission request is pending.

        except Exception as e:
            self.error = str(e)
            self.running = False
            self.start_requested = False
            
            print("Android camera error:", self.error)
            return False

    def _permission_callback(self, permissions, grants):

        if not self.start_requested:
            return

        if grants and all(grants):
            if not self._start_bridge():
                if self.on_error:
                    self.on_error(self.error)
        else:
            self.error = "Camera permission denied."
            self.start_requested = False
            if self.on_error:
                self.on_error(self.error)

    def _start_bridge(self):

        try:
            PythonActivity = autoclass(
                "org.kivy.android.PythonActivity"
            )

            CameraBridge = autoclass(
                "org.obstaclear.camera.CameraBridge"
            )

            activity = PythonActivity.mActivity
            CameraBridge.start(activity)

            self.bridge = CameraBridge
            self.running = True
            self.error = ""

            return True

        except Exception as e:
            self.error = str(e)
            self.running = False
            print("Camera bridge error:", self.error)
            return False

    def read_frame(self):

        if not self.running or self.bridge is None:
            return False, None

        if not self.is_ready():
            return False, None

        try:
            bridge_error = str(self.bridge.getError())

            if bridge_error:
                self.error = bridge_error
                return False, None

            java_frame = self.bridge.getLatestFrame()
            if java_frame is None:
                return False, None

            width = self.bridge.getWidth()
            height = self.bridge.getHeight()
            row_stride = self.bridge.getRowStride()

            self.rotation_degrees = int(
                self.bridge.getRotationDegrees()
            )

            if width <= 0 or height <= 0 or row_stride <= 0:
                return False, None

            raw = np.frombuffer(
                bytes(java_frame),
                dtype=np.uint8
            )

            required = row_stride * height

            if raw.size < required:
                return False, None

            raw = raw[:required].reshape(
                height,
                row_stride
            )

            rgba = raw[:, :width * 4].reshape(
                height,
                width,
                4
            )

            frame = cv2.cvtColor(
                rgba,
                cv2.COLOR_RGBA2BGR
            )

            return True, frame.copy()

        except Exception as e:
            self.error = str(e)
            print("Frame read error:", self.error)
            return False, None

    def is_ready(self):
        if not self.running or self.bridge is None:
            return False
            
        try:
            bridge_error = str(self.bridge.getError())
            if bridge_error:
                self.error = bridge_error
                return False
                
            return bool(self.bridge.isReady())

        except Exception as error:
            self.error = str(error)
            print("Camera readiness error:", self.error)
            return False

    def stop(self):

        self.start_requested = False

        try:
            if self.bridge is not None:
                self.bridge.stop()

        except Exception as error:
            print("Camera stop error:", error)

        finally:
            self.bridge = None
            self.running = False
            self.error = ""
            self.on_ready = None
            self.on_error = None

        print("Android camera stopped")
