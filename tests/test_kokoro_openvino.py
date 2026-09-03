import os
import time
import openvino as ov

MODEL_DIR = "models/kokoro-82m-int8-ov"

print("Loading OpenVINO...")
core = ov.Core()

print("Available devices:", core.available_devices)

model_path = os.path.join(MODEL_DIR, "openvino_model.xml")

print("\nReading model:")
print(model_path)

model = core.read_model(model_path)

print("\n=== MODEL INPUTS ===")
for i, inp in enumerate(model.inputs):
    print(f"\nInput {i}")
    print("  Name:", inp.get_any_name())
    print("  Shape:", inp.partial_shape)
    print("  Type:", inp.element_type)

print("\n=== MODEL OUTPUTS ===")
for i, out in enumerate(model.outputs):
    print(f"\nOutput {i}")
    print("  Name:", out.get_any_name())
    print("  Shape:", out.partial_shape)
    print("  Type:", out.element_type)

print("\n=== COMPILING ON INTEL GPU ===")

start = time.time()
compiled = core.compile_model(model, "GPU")
elapsed = time.time() - start

print(f"✓ GPU compilation successful: {elapsed:.2f}s")

print("\n=== COMPILED INPUTS ===")
for i, inp in enumerate(compiled.inputs):
    print(f"\nInput {i}")
    print("  Name:", inp.get_any_name())
    print("  Shape:", inp.partial_shape)
    print("  Type:", inp.element_type)

print("\n=== COMPILED OUTPUTS ===")
for i, out in enumerate(compiled.outputs):
    print(f"\nOutput {i}")
    print("  Name:", out.get_any_name())
    print("  Shape:", out.partial_shape)
    print("  Type:", out.element_type)

print("\n======================================")
print("✓ KOKORO OPENVINO + INTEL GPU READY")
print("======================================")
