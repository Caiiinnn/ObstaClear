
from jnius import autoclass

from android.permissions import (
    check_permission,
    request_permissions
)


class Esp32Wifi:

    NEARBY_WIFI_PERMISSION = (
        "android.permission.NEARBY_WIFI_DEVICES"
    )

    LOCATION_PERMISSION = (
        "android.permission.ACCESS_FINE_LOCATION"
    )

    def __init__(self):
        self.bridge = None
        self.ssid = ""
        self.password = ""

        self.error = ""
        self.start_requested = False

        self.on_connected = None
        self.on_error = None

    def connect(
        self,
        ssid,
        password="",
        on_connected=None,
        on_error=None
    ):
        if self.start_requested:
            return False

        if not ssid or not ssid.strip():
            self.error = "Wi-Fi network name is required."
            return False

        self.ssid = ssid.strip()
        self.password = password or ""

        self.on_connected = on_connected
        self.on_error = on_error

        self.error = ""
        self.start_requested = True

        try:
            VERSION = autoclass("android.os.Build$VERSION")
            sdk = VERSION.SDK_INT

            if sdk < 29:
                self.error = (
                    "Automatic Wi-Fi connection requires "
                    "Android 10 or newer. Use the manual "
                    "Wi-Fi settings fallback."
                )
                self.start_requested = False
                self._notify_error()
                return False

            if sdk >= 33:
                permission = self.NEARBY_WIFI_PERMISSION
            else:
                permission = self.LOCATION_PERMISSION

            if check_permission(permission):
                return self._start_bridge()

            request_permissions(
                [permission],
                self._permission_callback
            )

            return None

        except Exception as e:
            self.error = str(e)
            self.start_requested = False
            self._notify_error()
            return False

    def _permission_callback(self, permissions, grants):
        if not self.start_requested:
            return

        if not grants or not all(grants):
            self.error = (
                "Wi-Fi permission was denied. "
                "Allow the permission in Android settings "
                "before connecting."
            )
            self.start_requested = False
            self._notify_error()
            return

        self._start_bridge()

    def _start_bridge(self):
        try:
            PythonActivity = autoclass(
                "org.kivy.android.PythonActivity"
            )

            self.bridge = autoclass(
                "org.obstaclear.network.Esp32WifiBridge"
            )

            activity = PythonActivity.mActivity

            result = self.bridge.start(
                activity,
                self.ssid,
                self.password
            )

            if not result:
                self.error = str(self.bridge.getError())
                self.start_requested = False
                self._notify_error()
                return False

            return True

        except Exception as e:
            self.error = str(e)
            self.start_requested = False
            self._notify_error()
            return False

    def get_status(self):
        if self.bridge is None:
            return "DISCONNECTED"

        try:
            return str(self.bridge.getStatus())
        except Exception as e:
            self.error = str(e)
            return "ERROR"

    def get_error(self):
        if self.bridge is None:
            return self.error

        try:
            bridge_error = str(self.bridge.getError())
            return bridge_error or self.error
        except Exception:
            return self.error

    def is_connected(self):
        if self.bridge is None:
            return False

        try:
            return bool(self.bridge.isConnected())
        except Exception as e:
            self.error = str(e)
            return False

    def get_network(self):
        if not self.is_connected():
            return None

        try:
            return self.bridge.getNetwork()
        except Exception as e:
            self.error = str(e)
            return None

    def disconnect(self):
        self.start_requested = False

        try:
            if self.bridge is not None:
                self.bridge.stop()

        except Exception as e:
            self.error = str(e)

        finally:
            self.bridge = None
            self.ssid = ""
            self.password = ""

    def _notify_error(self):
        if self.on_error:
            self.on_error(self.error)
