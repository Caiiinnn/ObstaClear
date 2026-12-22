
from ultralytics import YOLO
import shutil
import os

print("Loading official YOLOv8n model...")

# Downloads official pretrained weights automatically
model = YOLO("yolov8n.pt")

print("Exporting model to ONNX at 320x320...")

onnx_path = model.export(
    format="onnx",
    imgsz=320,
    opset=12,
    simplify=False,
    dynamic=False
)

# Keep the optimized model separate from the original
destination = os.path.join(
    "assets", "models", "yolov8n_320.onnx"
)

shutil.copy2(onnx_path, destination)

print("\nExport completed!")
print("Optimized model:", destination)
