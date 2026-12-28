import time

from jnius import (
    autoclass,
    PythonJavaClass,
    java_method
)


TextToSpeech = autoclass(
    "android.speech.tts.TextToSpeech"
)

Locale = autoclass("java.util.Locale")
PythonActivity = autoclass(
    "org.kivy.android.PythonActivity"
)


class TTSListener(PythonJavaClass):

    __javainterfaces__ = [
        "android/speech/tts/TextToSpeech$OnInitListener"
    ]

    __javacontext__ = "app"

    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    @java_method("(I)V")
    def onInit(self, status):

        if not self.owner.running:
            return

        if status == TextToSpeech.SUCCESS:

            result = self.owner.tts.setLanguage(
                Locale.US
            )

            if result == TextToSpeech.LANG_MISSING_DATA:
                self.owner.error = "English voice data is missing."

            elif result == TextToSpeech.LANG_NOT_SUPPORTED:
                self.owner.error = "English language is not supported."

            else:
                self.owner.initialized = True
                self.owner.error = None
                print("Android TextToSpeech initialized.")

        else:
            self.owner.error = "Android TextToSpeech initialization failed."


class VoiceGuidance:

    OBSTACLE_CLASSES = {
        "person",
        "bicycle",
        "car",
        "motorcycle",
        "bus",
        "train",
        "truck",
        "boat",
        "traffic light",
        "fire hydrant",
        "stop sign",
        "bench",
        "chair",
        "couch",
        "bed",
        "dining table",
        "toilet",
        "potted plant",
        "suitcase",
        "backpack",
        "umbrella",
        "dog",
        "cat",
    }

    def __init__(self):

        self.tts = None
        self.listener = None

        self.initialized = False
        self.running = True
        self.error = None

        self.last_announcement = {}
        self.last_speech_time = 0

        self.cooldown = 5.0
        self.global_cooldown = 3.0

        try:

            activity = PythonActivity.mActivity

            self.listener = TTSListener(self)

            self.tts = TextToSpeech(
                activity,
                self.listener
            )

        except Exception as error:
            self.error = str(error)
            print("Android voice error:", self.error)

    def process_detections(self, detections):

        if (
            not detections
            or not self.running
            or not self.initialized
            or self.error
        ):
            return

        filtered_detections = [
            item for item in detections
            if item["label"].lower() in self.OBSTACLE_CLASSES
        ]

        if not filtered_detections:
            return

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

        now = time.monotonic()

        if now - self.last_speech_time < self.global_cooldown:
            return

        last_time = self.last_announcement.get(position, 0)

        if now - last_time < self.cooldown:
            return

        messages = {
            "LEFT": "Obstacle on your left.",
            "CENTER": "Obstacle ahead.",
            "RIGHT": "Obstacle on your right."
        }

        try:

            message = messages[position]

            result = self.tts.speak(
                message,
                TextToSpeech.QUEUE_FLUSH,
                None
            )

            if result == TextToSpeech.ERROR:
                self.error = "Android speech output failed."
                return

            self.last_announcement[position] = now
            self.last_speech_time = now

        except Exception as error:
            self.error = str(error)
            print("Android speech error:", self.error)

    def stop(self):

        self.running = False

        try:
            if self.tts is not None:
                self.tts.stop()
                self.tts.shutdown()

        except Exception as error:
            print("Android TTS shutdown error:", error)

        self.initialized = False
        self.tts = None
        self.listener = None
