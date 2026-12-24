
import subprocess
import threading
import queue
import shutil


class VoiceGuidance:

    OBSTACLE_CLASSES = {
        # People
        "person",

        # Outdoor transportation
        "bicycle",
        "car",
        "motorcycle",
        "bus",
        "train",
        "truck",
        "boat",

        # Outdoor obstacles
        "traffic light",
        "fire hydrant",
        "stop sign",
        "bench",

        # Indoor furniture
        "chair",
        "couch",
        "bed",
        "dining table",
        "toilet",

        # Other potential obstacles
        "potted plant",
        "suitcase",
        "backpack",
        "umbrella",
        "dog",
        "cat",
    }

    def __init__(self):
        self.speech_queue = queue.Queue(maxsize=1)
        self.running = True

        self.last_announcement = {}
        self.last_speech_time = 0

        self.cooldown = 5.0
        self.global_cooldown = 3.0

        self.error = None
        self.process = None
        self.process_lock = threading.Lock()

        # Locate eSpeak NG.
        self.espeak_path = shutil.which("espeak-ng")

        if not self.espeak_path:
            self.error = "eSpeak NG executable not found in PATH."
            print("Voice guidance error:", self.error)
            self.running = False
            return

        self.thread = threading.Thread(
            target=self._speech_loop,
            daemon=True
        )
        self.thread.start()

        print("eSpeak NG voice guidance initialized.")

    def _speech_loop(self):

        while self.running:
            message = self.speech_queue.get()

            if message is None:
                break

            try:
                with self.process_lock:

                    if not self.running:
                        break

                    self.process = subprocess.Popen(
                        [
                            self.espeak_path,
                            "-s", "165",
                            "-v", "en-us",
                            message
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=getattr(
                            subprocess,
                            "CREATE_NO_WINDOW",
                            0
                        )
                    )

                    process = self.process

                process.wait()

                with self.process_lock:
                    if self.process is process:
                        self.process = None

            except Exception as error:
                self.error = str(error)
                print("Voice guidance error:", error)

    
    def process_detections(self, detections):

        if not detections or self.error or not self.running:
            return

        # Keep only recognized obstacle classes.
        filtered_detections = [
            item for item in detections
            if item["label"].lower() in self.OBSTACLE_CLASSES
        ]

        if not filtered_detections:
            return

        # Directional priority.
        priority = {
            "CENTER": 0,
            "LEFT": 1,
            "RIGHT": 2
        }

        selected = min(
            filtered_detections,
            key=lambda item: priority.get(
            item["position"], 3
            )
        )

        position = selected["position"]

        if position not in priority:
            return

        import time
        now = time.monotonic()

        # Global cooldown.
        if now - self.last_speech_time < self.global_cooldown:
            return

        # Per-direction cooldown.
        last_time = self.last_announcement.get(position, 0)

        if now - last_time < self.cooldown:
            return

        messages = {
            "LEFT": "Obstacle on your left.",
            "CENTER": "Obstacle ahead.",
            "RIGHT": "Obstacle on your right."
        }

        message = messages[position]

        try:
            self.speech_queue.put_nowait(message)

            self.last_announcement[position] = now
            self.last_speech_time = now

        except queue.Full:
            pass


    def stop(self):

        self.running = False

        with self.process_lock:
            process = self.process

            if process and process.poll() is None:
                process.terminate()

        if process and process.poll() is None:
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

        while not self.speech_queue.empty():
            try:
                self.speech_queue.get_nowait()
            except queue.Empty:
                break

        self.speech_queue.put_nowait(None)

        if hasattr(self, "thread") and self.thread.is_alive():
            self.thread.join(timeout=3)

        print("eSpeak NG stopped.")
