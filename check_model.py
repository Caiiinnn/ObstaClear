import onnx

model = onnx.load("assets/models/yolov8n_320.onnx")

for item in model.graph.input:
	print("\nModel input:", item.name)

	dimensions = []

	for dim in item.type.tensor_type.shape.dim:
		if dim.dim_value:
			dimensions.append(dim.dim_value)
		else:
			dimensions.append(dim.dim_param or "dynamic")

	print("Input shape:", dimensions)