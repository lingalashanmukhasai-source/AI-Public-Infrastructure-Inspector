from huggingface_hub import hf_hub_download
import shutil
import os

print("Downloading damage detection model...")

model_path = hf_hub_download(
    repo_id="nsr51324/Road_Damage_Object_Detection",
    filename="runs/detect/yolov8_road/weights/best.pt"
)

destination = "damage_model.pt"

shutil.copy2(model_path, destination)

print()
print("====================================")
print("Damage model downloaded successfully!")
print("Saved as:", os.path.abspath(destination))
print("====================================")