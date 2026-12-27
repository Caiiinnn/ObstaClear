
import cv2
import numpy as np
import onnxruntime as ort

from modules.yolo_preprocess import (
    prepare_yolo_input,
    map_box_to_original
)

class ObstacleDetector:

    def __init__(self, model_path):
        self.input_size = 320
        self.confidence_threshold = 0.40
        self.nms_threshold = 0.45

        self.session = ort.InferenceSession(
            model_path,
            providers=["CPUExecutionProvider"]
        )

        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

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

    def detect(self, frame):
        height, width = frame.shape[:2]
        
        (
            blob,
            scale,
            pad_left,
            pad_top
        ) = prepare_yolo_input(
            frame,
            self.input_size
        )

        outputs = self.session.run(
            [self.output_name],
            {self.input_name: blob}
        )

        predictions = np.squeeze(outputs[0])

        if predictions.shape[0] == 84:
            predictions = predictions.T

        boxes = []
        confidences = []
        class_ids = []

        for prediction in predictions:
            class_scores = prediction[4:]
            class_id = int(np.argmax(class_scores))
            confidence = float(class_scores[class_id])

            if confidence < self.confidence_threshold:
                continue

            cx, cy, w, h = prediction[:4]

            box = map_box_to_original(
                cx,
                cy,
                w,
                h,
                scale,
                pad_left,
                pad_top,
                width,
                height
            )

            if box is None:
                continue

            x, y, box_w, box_h = box

            boxes.append([x, y, box_w, box_h])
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
                x, y, w, h = boxes[i]
                class_id = class_ids[i]

                center_x = x + w / 2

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
                    "box": (x, y, w, h)
                })

        return detections

    def close(self):
        if self.session is not None:
            self.session = None
            print("ONNX detector closed.")
