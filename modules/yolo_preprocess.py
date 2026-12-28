
import cv2
import numpy as np


def prepare_yolo_input(frame, input_size=320):
    """
    Resize an image while preserving its aspect ratio.
    Add padding to produce a square YOLO input.
    """

    height, width = frame.shape[:2]

    scale = min(
        input_size / width,
        input_size / height
    )

    new_width = int(round(width * scale))
    new_height = int(round(height * scale))

    resized = cv2.resize(
        frame,
        (new_width, new_height),
        interpolation=cv2.INTER_LINEAR
    )

    pad_width = input_size - new_width
    pad_height = input_size - new_height

    pad_left = pad_width // 2
    pad_right = pad_width - pad_left

    pad_top = pad_height // 2
    pad_bottom = pad_height - pad_top

    padded = cv2.copyMakeBorder(
        resized,
        pad_top,
        pad_bottom,
        pad_left,
        pad_right,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114)
    )

    image = cv2.cvtColor(
        padded,
        cv2.COLOR_BGR2RGB
    )

    image = image.astype(np.float32) / 255.0
    image = np.transpose(image, (2, 0, 1))

    blob = np.expand_dims(image, axis=0)

    return (
        np.ascontiguousarray(blob, dtype=np.float32),
        scale,
        pad_left,
        pad_top
    )


def map_box_to_original(
    cx,
    cy,
    box_width,
    box_height,
    scale,
    pad_left,
    pad_top,
    original_width,
    original_height
):
    """
    Convert YOLO letterboxed coordinates back to
    the original camera frame.
    """

    x1 = (cx - box_width / 2 - pad_left) / scale
    y1 = (cy - box_height / 2 - pad_top) / scale

    x2 = (cx + box_width / 2 - pad_left) / scale
    y2 = (cy + box_height / 2 - pad_top) / scale

    x1 = max(0, min(original_width, int(round(x1))))
    y1 = max(0, min(original_height, int(round(y1))))

    x2 = max(0, min(original_width, int(round(x2))))
    y2 = max(0, min(original_height, int(round(y2))))

    if x2 <= x1 or y2 <= y1:
        return None

    return (
        x1,
        y1,
        x2 - x1,
        y2 - y1
    )
