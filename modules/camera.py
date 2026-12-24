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
		self.error = ""
		
		self.capture = cv2.VideoCapture(
			self.camera_index, 
			cv2.CAP_DSHOW
		)

		if not self.capture.isOpened():
			print("DirectShow failed. Trying default camera backend...")

			self.capture.release()
			self.capture = cv2.VideoCapture(self.camera_index)

		if not self.capture.isOpened():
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

		self.running = True

		self.thread = threading.Thread(
			target=self._capture_loop,
			daemon=True
		)

		self.thread.start()

		print("Camera successfully started!")
		return True

	def _capture_loop(self):

		while self.running:

			success, frame = self.capture.read()

			if success:
				with self.lock:
					self.latest_frame = frame
			else:
				time.sleep(0.01)

	def read_frame(self):

		with self.lock:
			if self.latest_frame is None:
				return False, None

			return True, self.latest_frame.copy()

	def stop(self):
		self.running = False

		capture = self.capture

		if self.thread is not None:
			self.thread.join(timeout=1)

		if capture is not None:
			capture.release()

		if self.thread is not None:
			self.thread.join(timeout=1)
			self.thread = None

		self.capture = None

		with self.lock:
			self.latest_frame = None

		print("Camera stopped.")
