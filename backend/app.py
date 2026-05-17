from flask import Flask, request, jsonify
from flask_cors import CORS
import cv2
import mediapipe as mp
import numpy as np
import base64
import sqlite3
import os
from datetime import datetime
from pose_analyzer import analyze_pose

app = Flask(__name__)
CORS(app)

DB_PATH = "../database/physioguard.db"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    os.makedirs("../database", exist_ok=True)
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exercise_name TEXT,
            start_time TEXT,
            end_time TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS exercise_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER,
            timestamp TEXT,
            exercise_name TEXT,
            accuracy REAL,
            angle REAL,
            status TEXT,
            FOREIGN KEY(session_id) REFERENCES sessions(id)
        )
    """)
    conn.commit()
    conn.close()

@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.json
    image_data = data.get("image", "")
    exercise = data.get("exercise", "squat")

    image_bytes = base64.b64decode(image_data.split(",")[1])
    np_arr = np.frombuffer(image_bytes, np.uint8)
    frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)

    result = analyze_pose(frame, exercise)

    conn = get_db()
    conn.execute(
        "INSERT INTO exercise_logs (session_id, timestamp, exercise_name, accuracy, angle, status) VALUES (?,?,?,?,?,?)",
        (1, datetime.now().isoformat(), result["exercise"], result["accuracy"], result["angle"], result["status"])
    )
    conn.commit()
    conn.close()

    return jsonify(result)

@app.route("/history", methods=["GET"])
def history():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM exercise_logs ORDER BY id DESC LIMIT 20"
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])

if __name__ == "__main__":
    init_db()
    print("PhysioGuard backend running at http://localhost:5000")
    app.run(debug=True, port=5000)