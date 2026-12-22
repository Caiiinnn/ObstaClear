def update_display(self, dt):

    if self.detector_worker is None:
        return

    if self.detector_worker.error:
        self.status_label.text = (
            "AI Error: " + self.detector_worker.error
        )
        return

    # Get the newest camera frame independently.
    success, frame = self.camera.read_frame()

    if not success:
        return

    # Mirror camera image.
    frame = cv2.flip(frame, 1)

    # Get the latest available AI results.
    detections = self.detector_worker.read_result()

    # Draw the latest bounding boxes over the live frame.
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
