import os

from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS

from ultralytics import YOLO


# ============================================================
# PATH CONFIGURATION
# ============================================================

BASE_DIR = os.path.dirname(
    os.path.abspath(__file__)
)

# General object detection model
OBJECT_MODEL_PATH = os.path.join(
    BASE_DIR,
    "yolov8n.pt"
)

# Damage detection model
DAMAGE_MODEL_PATH = os.path.join(
    BASE_DIR,
    "damage_model.pt"
)


# ============================================================
# LOAD OBJECT DETECTION MODEL
# ============================================================

object_model = None

try:

    if os.path.exists(OBJECT_MODEL_PATH):

        print("Loading object detection model...")

        object_model = YOLO(
            OBJECT_MODEL_PATH
        )

        print("Object detection model loaded successfully.")

    else:

        print(
            "WARNING: yolov8n.pt not found."
        )

except Exception as error:

    print(
        "OBJECT MODEL ERROR:",
        error
    )


# ============================================================
# LOAD DAMAGE DETECTION MODEL
# ============================================================

damage_model = None

try:

    if os.path.exists(DAMAGE_MODEL_PATH):

        print("Loading damage detection model...")

        damage_model = YOLO(
            DAMAGE_MODEL_PATH
        )

        print("Damage detection model loaded successfully.")

    else:

        print(
            "WARNING: damage_model.pt not found."
        )

        print(
            "Damage detection is currently disabled."
        )

except Exception as error:

    print(
        "DAMAGE MODEL ERROR:",
        error
    )


# ============================================================
# GPS CONVERSION
# ============================================================

def convert_to_degrees(value):
    """
    Convert GPS coordinates from
    degrees/minutes/seconds to decimal degrees.
    """

    try:

        degrees = float(value[0])

        minutes = float(value[1])

        seconds = float(value[2])

        return (
            degrees
            + (minutes / 60.0)
            + (seconds / 3600.0)
        )

    except Exception:

        return None


# ============================================================
# EXTRACT GPS
# ============================================================

def extract_gps(image_path):
    """
    Extract GPS EXIF information from an image.

    Returns:

    {
        "latitude": float,
        "longitude": float,
        "source": "EXIF GPS"
    }

    or None if GPS is not available.
    """

    try:

        image = Image.open(
            image_path
        )

        exif = image.getexif()

        if not exif:

            return None

        gps_info = None

        # ----------------------------------------------------
        # FIND GPS INFORMATION
        # ----------------------------------------------------

        for tag_id, value in exif.items():

            tag_name = TAGS.get(
                tag_id,
                tag_id
            )

            if tag_name == "GPSInfo":

                gps_info = value

                break

        if not gps_info:

            return None

        # ----------------------------------------------------
        # DECODE GPS DATA
        # ----------------------------------------------------

        gps_data = {}

        for key, value in gps_info.items():

            gps_name = GPSTAGS.get(
                key,
                key
            )

            gps_data[gps_name] = value

        # ----------------------------------------------------
        # GET LATITUDE
        # ----------------------------------------------------

        latitude = gps_data.get(
            "GPSLatitude"
        )

        latitude_ref = gps_data.get(
            "GPSLatitudeRef"
        )

        # ----------------------------------------------------
        # GET LONGITUDE
        # ----------------------------------------------------

        longitude = gps_data.get(
            "GPSLongitude"
        )

        longitude_ref = gps_data.get(
            "GPSLongitudeRef"
        )

        if not latitude or not longitude:

            return None

        # ----------------------------------------------------
        # CONVERT
        # ----------------------------------------------------

        lat = convert_to_degrees(
            latitude
        )

        lon = convert_to_degrees(
            longitude
        )

        if lat is None or lon is None:

            return None

        # ----------------------------------------------------
        # SOUTH / WEST
        # ----------------------------------------------------

        if (
            latitude_ref
            and
            str(latitude_ref).upper() == "S"
        ):

            lat = -lat

        if (
            longitude_ref
            and
            str(longitude_ref).upper() == "W"
        ):

            lon = -lon

        return {

            "latitude": lat,

            "longitude": lon,

            "source": "EXIF GPS"
        }

    except Exception as error:

        print(
            "EXIF error:",
            error
        )

        return None


# ============================================================
# OBJECT DETECTION
# ============================================================

def detect_objects(image_path):
    """
    Detect normal objects in an image.

    Uses yolov8n.pt.
    """

    detected_objects = []

    if object_model is None:

        return detected_objects

    try:

        results = object_model.predict(
            source=image_path,
            conf=0.35,
            verbose=False
        )

        for result in results:

            if result.boxes is None:

                continue

            for box in result.boxes:

                class_id = int(
                    box.cls[0]
                )

                confidence = float(
                    box.conf[0]
                )

                class_name = object_model.names.get(
                    class_id,
                    str(class_id)
                )

                detected_objects.append({

                    "name": class_name,

                    "confidence": round(
                        confidence * 100,
                        2
                    )
                })

        return detected_objects

    except Exception as error:

        print(
            "OBJECT DETECTION ERROR:",
            error
        )

        return []


# ============================================================
# DAMAGE DETECTION
# ============================================================

def detect_damage(image_path):
    """
    Detect damaged objects/infrastructure.

    Uses damage_model.pt.

    The damage model must be trained for
    the damage classes you want to detect.
    """

    damaged_objects = []

    if damage_model is None:

        return damaged_objects

    try:

        results = damage_model.predict(
            source=image_path,
            conf=0.30,
            verbose=False
        )

        for result in results:

            if result.boxes is None:

                continue

            for box in result.boxes:

                class_id = int(
                    box.cls[0]
                )

                confidence = float(
                    box.conf[0]
                )

                class_name = damage_model.names.get(
                    class_id,
                    str(class_id)
                )

                damaged_objects.append({

                    "name": class_name,

                    "confidence": round(
                        confidence * 100,
                        2
                    )
                })

        return damaged_objects

    except Exception as error:

        print(
            "DAMAGE DETECTION ERROR:",
            error
        )

        return []


# ============================================================
# COMBINED AI DETECTION
# ============================================================

def detect_objects_and_damage(image_path):
    """
    Run both object detection and damage detection.

    Returns a single dictionary for Flask.
    """

    objects = detect_objects(
        image_path
    )

    damaged_objects = detect_damage(
        image_path
    )

    # --------------------------------------------------------
    # DAMAGE MODEL STATUS
    # --------------------------------------------------------

    if damage_model is not None:

        damage_model_available = True

        message = (
            "Object detection and damage "
            "detection completed successfully."
        )

    else:

        damage_model_available = False

        message = (
            "Object detection completed. "
            "Damage detection is unavailable because "
            "damage_model.pt was not found."
        )

    return {

        "objects": objects,

        "object_count": len(
            objects
        ),

        "damaged_objects": damaged_objects,

        "damage_count": len(
            damaged_objects
        ),

        "damage_model_available":
            damage_model_available,

        "message": message
    }