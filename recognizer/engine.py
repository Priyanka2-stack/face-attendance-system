"""
Face Recognition Engine
Core module for face detection, encoding generation, and matching.
Uses face_recognition library (dlib ResNet backend) for 128D face embeddings.
"""

import numpy as np
import cv2
import logging
from typing import Optional, Tuple, List

logger = logging.getLogger(__name__)

# Try to import face_recognition; fall back to simulation mode for testing
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
    logger.info("face_recognition library loaded successfully")
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    logger.warning("face_recognition not available - running in SIMULATION mode")


class FaceRecognitionEngine:
    """
    Main face recognition engine.
    Handles face detection, encoding generation, and student matching.
    """

    def __init__(self, tolerance: float = 0.5):
        self.tolerance = tolerance
        self.known_encodings = []  # List of np arrays
        self.known_student_ids = []  # Corresponding student IDs
        self.known_student_names = []  # Corresponding student names
        self._loaded = False

    def load_encodings_from_db(self):
        """Load all stored face encodings from the database."""
        # Import here to avoid circular imports
        from attendance_system.models import Student

        self.known_encodings = []
        self.known_student_ids = []
        self.known_student_names = []

        students = Student.objects.filter(is_registered=True)
        count = 0
        for student in students:
            encoding = student.get_face_encoding()
            if encoding is not None:
                self.known_encodings.append(encoding)
                self.known_student_ids.append(student.id)
                self.known_student_names.append(student.name)
                count += 1

        self._loaded = True
        logger.info(f"Loaded {count} face encodings from database")
        return count

    def encode_face_from_image(self, image_data: bytes) -> Optional[np.ndarray]:
        """
        Generate a 128D face encoding from image bytes.
        Returns the encoding array or None if no face detected.
        """
        if not FACE_RECOGNITION_AVAILABLE:
            # Simulation: return a random encoding for testing
            logger.warning("SIMULATION: Returning random face encoding")
            return np.random.rand(128).astype(np.float64)

        # Convert bytes to numpy image
        nparr = np.frombuffer(image_data, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None:
            return None

        # Convert BGR to RGB (face_recognition uses RGB)
        rgb_img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)

        # Detect face locations
        face_locations = face_recognition.face_locations(rgb_img, model='hog')
        if not face_locations:
            logger.warning("No face detected in image")
            return None

        # Generate encoding for the first (largest) face
        encodings = face_recognition.face_encodings(rgb_img, face_locations)
        if not encodings:
            return None

        return encodings[0]

    def encode_faces_from_multiple_images(self, image_data_list: List[bytes]) -> Optional[np.ndarray]:
        """
        Generate a single averaged encoding from multiple images.
        This produces a more robust representative encoding.
        """
        encodings = []
        for image_data in image_data_list:
            enc = self.encode_face_from_image(image_data)
            if enc is not None:
                encodings.append(enc)

        if not encodings:
            return None

        # Average encodings for robustness
        return np.mean(encodings, axis=0)

    def recognize_faces_in_frame(self, frame: np.ndarray) -> List[dict]:
        """
        Detect and recognize all faces in a video frame.
        Returns list of dicts with: name, student_id, confidence, location
        """
        if not self._loaded:
            self.load_encodings_from_db()

        results = []

        if not FACE_RECOGNITION_AVAILABLE:
            # Simulation mode: return mock result
            results.append({
                'name': 'Simulation Mode',
                'student_id': None,
                'confidence': 0.95,
                'location': (50, 200, 200, 50),
                'matched': False,
            })
            return results

        # Resize frame for faster processing
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)

        # Detect faces
        face_locations = face_recognition.face_locations(rgb_small_frame)
        if not face_locations:
            return results

        # Generate encodings
        face_encodings = face_recognition.face_encodings(rgb_small_frame, face_locations)

        for face_encoding, face_location in zip(face_encodings, face_locations):
            result = self._match_face(face_encoding, face_location)
            results.append(result)

        return results

    def _match_face(self, face_encoding: np.ndarray, face_location: tuple) -> dict:
        """Match a face encoding against known encodings."""
        # Scale back up face location (we resized to 0.5)
        top, right, bottom, left = face_location
        location = (top * 2, right * 2, bottom * 2, left * 2)

        if not self.known_encodings:
            return {
                'name': 'Unknown',
                'student_id': None,
                'confidence': 0.0,
                'location': location,
                'matched': False,
            }

        # Calculate distances to all known faces
        distances = face_recognition.face_distance(self.known_encodings, face_encoding)
        matches = face_recognition.compare_faces(self.known_encodings, face_encoding, tolerance=self.tolerance)

        if True in matches:
            best_match_idx = np.argmin(distances)
            if matches[best_match_idx]:
                distance = distances[best_match_idx]
                confidence = max(0, 1 - distance)  # Convert distance to confidence score

                return {
                    'name': self.known_student_names[best_match_idx],
                    'student_id': self.known_student_ids[best_match_idx],
                    'confidence': round(confidence, 3),
                    'location': location,
                    'matched': True,
                    'distance': round(float(distance), 3),
                }

        return {
            'name': 'Unknown',
            'student_id': None,
            'confidence': 0.0,
            'location': location,
            'matched': False,
        }

    def annotate_frame(self, frame: np.ndarray, recognition_results: List[dict]) -> np.ndarray:
        """Draw bounding boxes and labels on the frame."""
        annotated = frame.copy()

        for result in recognition_results:
            top, right, bottom, left = result['location']
            name = result['name']
            matched = result['matched']
            confidence = result.get('confidence', 0)

            # Choose color: green for matched, red for unknown
            color = (0, 200, 0) if matched else (0, 0, 200)

            # Draw bounding box
            cv2.rectangle(annotated, (left, top), (right, bottom), color, 2)

            # Draw label background
            label = f"{name} ({confidence:.0%})" if matched else "Unknown"
            label_size = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)[0]
            cv2.rectangle(annotated, (left, bottom - 25), (left + label_size[0] + 10, bottom), color, cv2.FILLED)

            # Draw label text
            cv2.putText(annotated, label, (left + 5, bottom - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

        return annotated


# Global engine instance
_engine = None


def get_engine() -> FaceRecognitionEngine:
    """Get or create the global face recognition engine."""
    global _engine
    if _engine is None:
        _engine = FaceRecognitionEngine(tolerance=0.5)
    return _engine


def reload_engine():
    """Force reload of face encodings (call after new student registration)."""
    global _engine
    if _engine:
        _engine.load_encodings_from_db()
