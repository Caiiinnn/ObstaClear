import os

import cv2
import numpy as np

from jnius import autoclass

from modules.yolo_preprocess import(
    prepare_yolo_input,
    map_box_to_original
)

def load_java_detector_class():
    return autoclass("org.obstaclear.detection.OrtDetector")


class ObstacleDetector:

    def __init__(self, model_path, java_detector_class=None):

        self.input_size = 320
        self.confidence_threshold = 0.40
        self.nms_threshold = 0.45

        self.class_names = [
            "person", "bicycle", "car", "motorcycle", "airplane",
            "bus", "train", "truck", "boat", "traffic light",
            "fire hydrant", "stop sign", "parking meter", "bench",
            "bird", "cat", "dog", "horse", "sheep", "cow",
            "elephant", "bear", "zebra", "giraffe", "backpack",
            "umbrella", "handbag", "tie", "suitcase", "frisbee",
            "skis", "snowboard", "sports ball", "kite",
            "baseball bat", "baseball glove", "skateboard",
            "surfboard", "tennis racket", "bottle", "wine glass",
            "cup", "fork", "knife", "spoon", "bowl", "banana",
            "apple", "sandwich", "orange", "broccoli", "carrot",
            "hot dog", "pizza", "donut", "cake", "chair",
            "couch", "potted plant", "bed", "dining table",
            "toilet", "tv", "laptop", "mouse", "remote",
            "keyboard", "cell phone", "microwave", "oven",
            "toaster", "sink", "refrigerator", "book", "clock",
            "vase", "scissors", "teddy bear", "hair drier",
            "toothbrush"
        ]

        project_root = os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))
        )

        if os.path.isabs(model_path):
            full_model_path = model_path
        else:
            full_model_path = os.path.join(
                project_root,
                model_path
            )

        full_model_path = os.path.abspath(full_model_path)

        if not os.path.isfile(full_model_path):
            raise FileNotFoundError(
                "ONNX model not found: " + full_model_path
            )

        if java_detector_class is None:
            self.java_detector = load_java_detector_class()
        else:
            self.java_detector = java_detector_class

        initialized = self.java_detector.initialize(
            full_model_path
        )

        if not initialized:
            error = self.java_detector.getError()
            raise RuntimeError(
                "ONNX initialization failed: " + str(error)
            )

        print("Android ONNX detector initialized.")

    def detect(self, frame):

        height, width = frame.shape[:2]

        # Prepare the image using aspect-ratio-preserving
        # resizing and padding.
        (
            blob,
            scale,
            pad_left,
            pad_top
        ) = prepare_yolo_input(
            frame,
            self.input_size
        )

        # Send the prepared image to the Android Java detector.
        output = self.java_detector.run(
            blob.tobytes()
        )

        if output is None:
            error = self.java_detector.getError()
            raise RuntimeError(
                "Android inference failed: " + str(error)
            )

        predictions = np.fromiter(
            (float(value) for value in output),
            dtype=np.float32
        )

        expected_size = 84 * 2100

        if predictions.size != expected_size:
            raise RuntimeError(
                "Unexpected model output size: "
                + str(predictions.size)
            )

        predictions = predictions.reshape(
            84,
            2100
        ).T

        boxes = []
        confidences = []
        class_ids = []

        for prediction in predictions:

            class_scores = prediction[4:]

            class_id = int(np.argmax(class_scores))
            confidence = float(class_scores[class_id])

            if confidence < self.confidence_threshold:
                continue

            cx, cy, box_width, box_height = prediction[:4]

            # Convert coordinates from the padded model image
            # back to the original camera frame.
            box = map_box_to_original(
                cx,
                cy,
                box_width,
                box_height,
                scale,
                pad_left,
                pad_top,
                width,
                height
            )

            if box is None:
                continue

            x, y, box_width, box_height = box

            boxes.append([
                x,
                y,
                box_width,
                box_height
            ])

            confidences.append(confidence)
            class_ids.append(class_id)

        indices = cv2.dnn.NMSBoxes(
            boxes,
            confidences,
            self.confidence_threshold,
            self.nms_threshold
        )

        detections = []

        if len(indices) > 0:

            for i in np.array(indices).flatten():

                x, y, box_width, box_height = boxes[i]
                class_id = class_ids[i]

                center_x = x + box_width / 2

                if center_x < width / 3:
                    position = "LEFT"

                elif center_x < 2 * width / 3:
                    position = "CENTER"

                else:
                    position = "RIGHT"

                detections.append({
                    "label": self.class_names[class_id],
                    "confidence": confidences[i],
                    "position": position,
                    "box": (
                        x,
                        y,
                        box_width,
                        box_height
                    )
                })

        return detections


    def close(self):
        if self.java_detector is not None:

            self.java_detector.close()
            self.java_detector = None
            print("Android ONNX detector closed.")
