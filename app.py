import os
import sqlite3

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    session,
    redirect,
    url_for
)

from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from model import extract_gps, detect_objects_and_damage


# ============================================================
# FLASK CONFIGURATION
# ============================================================

app = Flask(__name__)

app.secret_key = "AI_PUBLIC_INSPECTOR_SECRET_KEY_2026"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

DATABASE = os.path.join(BASE_DIR, "users.db")

ALLOWED_EXTENSIONS = {
    "jpg",
    "jpeg",
    "png",
    "webp"
}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# ============================================================
# DATABASE
# ============================================================

def get_db():

    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row

    return connection


def init_database():

    connection = get_db()

    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
        """
    )

    connection.commit()
    connection.close()


# ============================================================
# FILE CHECK
# ============================================================

def allowed_file(filename):

    if "." not in filename:
        return False

    extension = filename.rsplit(".", 1)[1].lower()

    return extension in ALLOWED_EXTENSIONS


# ============================================================
# HOME
# ============================================================

@app.route("/")
def home():

    if "user_id" not in session:

        return render_template(
            "index.html",
            page="login"
        )

    return render_template(
        "index.html",
        page="dashboard",
        username=session.get("username")
    )


# ============================================================
# LOGIN PAGE
# ============================================================

@app.route("/login", methods=["GET"])
def login_page():

    if "user_id" in session:

        return redirect(url_for("home"))

    return render_template(
        "index.html",
        page="login"
    )


# ============================================================
# REGISTER PAGE
# ============================================================

@app.route("/register", methods=["GET"])
def register_page():

    if "user_id" in session:

        return redirect(url_for("home"))

    return render_template(
        "index.html",
        page="register"
    )


# ============================================================
# REGISTER API
# ============================================================

@app.route("/api/register", methods=["POST"])
def register():

    try:

        data = request.get_json(silent=True)

        if not data:

            return jsonify({
                "success": False,
                "message": "No registration data received."
            }), 400

        username = str(
            data.get("username", "")
        ).strip()

        password = str(
            data.get("password", "")
        )

        if not username or not password:

            return jsonify({
                "success": False,
                "message": "Please enter username and password."
            }), 400

        if len(username) < 3:

            return jsonify({
                "success": False,
                "message": "Username must contain at least 3 characters."
            }), 400

        if len(password) < 4:

            return jsonify({
                "success": False,
                "message": "Password must contain at least 4 characters."
            }), 400

        connection = get_db()

        existing_user = connection.execute(
            "SELECT id FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        if existing_user:

            connection.close()

            return jsonify({
                "success": False,
                "message": "Username already exists."
            }), 409

        password_hash = generate_password_hash(password)

        connection.execute(
            """
            INSERT INTO users (username, password)
            VALUES (?, ?)
            """,
            (username, password_hash)
        )

        connection.commit()
        connection.close()

        return jsonify({
            "success": True,
            "message": "Registration successful. You can now login."
        })

    except Exception as error:

        print("REGISTER ERROR:", error)

        return jsonify({
            "success": False,
            "message": "Server error during registration."
        }), 500


# ============================================================
# LOGIN API
# ============================================================

@app.route("/api/login", methods=["POST"])
def login():

    try:

        data = request.get_json(silent=True)

        if not data:

            return jsonify({
                "success": False,
                "message": "No login data received."
            }), 400

        username = str(
            data.get("username", "")
        ).strip()

        password = str(
            data.get("password", "")
        )

        if not username or not password:

            return jsonify({
                "success": False,
                "message": "Please enter username and password."
            }), 400

        connection = get_db()

        user = connection.execute(
            """
            SELECT id, username, password
            FROM users
            WHERE username = ?
            """,
            (username,)
        ).fetchone()

        connection.close()

        if not user:

            return jsonify({
                "success": False,
                "message": "Invalid username or password."
            }), 401

        if not check_password_hash(
            user["password"],
            password
        ):

            return jsonify({
                "success": False,
                "message": "Invalid username or password."
            }), 401

        session["user_id"] = user["id"]
        session["username"] = user["username"]

        return jsonify({
            "success": True,
            "message": "Login successful."
        })

    except Exception as error:

        print("LOGIN ERROR:", error)

        return jsonify({
            "success": False,
            "message": "Server error during login."
        }), 500


# ============================================================
# LOGOUT
# ============================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login_page"))


# ============================================================
# IMAGE ANALYSIS
# ============================================================

@app.route("/api/analyze", methods=["POST"])
def analyze():

    if "user_id" not in session:

        return jsonify({
            "success": False,
            "message": "Please login first."
        }), 401

    try:

        # ----------------------------------------------------
        # CHECK IMAGE
        # ----------------------------------------------------

        if "image" not in request.files:

            return jsonify({
                "success": False,
                "message": "Please select or capture an image."
            }), 400

        image = request.files["image"]

        if image.filename == "":

            return jsonify({
                "success": False,
                "message": "No image selected."
            }), 400

        if not allowed_file(image.filename):

            return jsonify({
                "success": False,
                "message": (
                    "Only JPG, JPEG, PNG and WEBP images are allowed."
                )
            }), 400

        # ----------------------------------------------------
        # CURRENT DEVICE LOCATION
        # ----------------------------------------------------

        current_latitude = request.form.get(
            "latitude",
            ""
        )

        current_longitude = request.form.get(
            "longitude",
            ""
        )

        current_accuracy = request.form.get(
            "accuracy",
            ""
        )

        # ----------------------------------------------------
        # SAVE IMAGE
        # ----------------------------------------------------

        original_filename = secure_filename(
            image.filename
        )

        filename = original_filename

        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        counter = 1

        name, extension = os.path.splitext(
            filename
        )

        while os.path.exists(file_path):

            filename = (
                f"{name}_{counter}{extension}"
            )

            file_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                filename
            )

            counter += 1

        image.save(file_path)

        # ====================================================
        # GPS DETECTION
        # ====================================================

        exif_gps = extract_gps(file_path)

        latitude = None
        longitude = None
        accuracy = None
        location_available = False
        location_source = "No GPS"
        location_message = ""

        # ----------------------------------------------------
        # PRIORITY 1: EXIF GPS
        # ----------------------------------------------------

        if exif_gps:

            latitude = exif_gps["latitude"]
            longitude = exif_gps["longitude"]

            location_available = True

            location_source = "EXIF GPS"

            location_message = (
                "GPS coordinates were found inside the image."
            )

        # ----------------------------------------------------
        # PRIORITY 2: DEVICE GPS
        # ----------------------------------------------------

        elif current_latitude and current_longitude:

            try:

                latitude = float(
                    current_latitude
                )

                longitude = float(
                    current_longitude
                )

                if current_accuracy:

                    try:

                        accuracy = float(
                            current_accuracy
                        )

                    except ValueError:

                        accuracy = None

                location_available = True

                location_source = (
                    "Current Device GPS"
                )

                location_message = (
                    "The image has no usable EXIF GPS. "
                    "The location shown is the current "
                    "device/browser location."
                )

            except ValueError:

                location_available = False

                location_source = "No GPS"

                location_message = (
                    "The supplied device location was invalid."
                )

        # ----------------------------------------------------
        # NO GPS
        # ----------------------------------------------------

        else:

            location_available = False

            location_source = "No GPS"

            location_message = (
                "No EXIF GPS was found and no current "
                "device location was provided."
            )

        # ====================================================
        # OBJECT + DAMAGE DETECTION
        # ====================================================

        detection_result = detect_objects_and_damage(
            file_path
        )

        # ====================================================
        # FINAL RESPONSE
        # ====================================================

        result = {

            "success": True,

            "filename": filename,

            # GPS
            "location_available": location_available,

            "latitude": latitude,

            "longitude": longitude,

            "accuracy": accuracy,

            "source": location_source,

            "message": location_message,

            # OBJECT DETECTION
            "objects": detection_result.get(
                "objects",
                []
            ),

            "object_count": detection_result.get(
                "object_count",
                0
            ),

            # DAMAGE DETECTION
            "damaged_objects": detection_result.get(
                "damaged_objects",
                []
            ),

            "damage_count": detection_result.get(
                "damage_count",
                0
            ),

            "damage_model_available": detection_result.get(
                "damage_model_available",
                False
            ),

            "detection_message": detection_result.get(
                "message",
                ""
            )
        }

        return jsonify(result)

    except Exception as error:

        print("ANALYZE ERROR:", error)

        return jsonify({
            "success": False,
            "message": (
                "Server error while analyzing the image."
            )
        }), 500


# ============================================================
# RUN SERVER
# ============================================================

if __name__ == "__main__":

    init_database()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )