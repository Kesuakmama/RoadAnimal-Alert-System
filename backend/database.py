"""
RoadAnimal Alert - Database Module
----------------------------------
Manages SQLite storage for real detection and warning events.
Stores detection metadata, risk levels, spatial zones, timestamps, and evidence paths.

Schema:
    id INTEGER PRIMARY KEY AUTOINCREMENT
    animal_type TEXT NOT NULL
    animal_id INTEGER
    confidence REAL NOT NULL
    zone TEXT NOT NULL
    risk_level TEXT NOT NULL
    risk_reason TEXT
    timestamp TEXT NOT NULL
    image_path TEXT
"""

import os
import sqlite3
from datetime import datetime

from backend.config import DEFAULT_DB_PATH


class DatabaseManager:
    """
    Handles SQLite database lifecycle, detection event insertions, queries, and analytics.
    """

    def __init__(self, db_path=DEFAULT_DB_PATH):
        self.db_path = db_path
        db_dir = os.path.dirname(self.db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self.init_db()

    def _get_connection(self):
        """
        Get SQLite connection configured for row dictionary access.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_db(self):
        """
        Initialize the SQLite schema if it does not already exist.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS detections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    animal_type TEXT NOT NULL,
                    animal_id INTEGER,
                    confidence REAL NOT NULL,
                    zone TEXT NOT NULL,
                    risk_level TEXT NOT NULL,
                    risk_reason TEXT,
                    timestamp TEXT NOT NULL,
                    image_path TEXT
                );
                """
            )
            # Create indexes for fast querying and filtering
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_detections_timestamp ON detections(timestamp);"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_detections_animal ON detections(animal_type);"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_detections_risk ON detections(risk_level);"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_detections_zone ON detections(zone);"
            )
            conn.commit()

    def insert_detection(
        self,
        animal_type,
        animal_id,
        confidence,
        zone,
        risk_level,
        risk_reason=None,
        timestamp=None,
        image_path=None,
    ):
        """
        Insert a new detection event into SQLite.

        Returns:
            int: The primary key ID of the inserted row.
        """
        if timestamp is None:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO detections (
                    animal_type, animal_id, confidence, zone, risk_level, risk_reason, timestamp, image_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    str(animal_type).upper(),
                    int(animal_id) if animal_id is not None else None,
                    float(confidence),
                    str(zone).upper(),
                    str(risk_level).upper(),
                    str(risk_reason) if risk_reason else None,
                    str(timestamp),
                    str(image_path) if image_path else None,
                ),
            )
            conn.commit()
            return cursor.lastrowid

    def get_detections(
        self,
        limit=100,
        offset=0,
        animal_filter=None,
        risk_filter=None,
        zone_filter=None,
        date_from=None,
        date_to=None,
        search=None,
    ):
        """
        Retrieve detections with optional filtering and pagination.

        Args:
            limit       : Max rows to return.
            offset      : Row offset for pagination.
            animal_filter: Exact animal_type match (e.g. "COW").
            risk_filter : Exact risk_level match (e.g. "HIGH").
            zone_filter : Exact zone match (e.g. "ON ROAD").
            date_from   : ISO date string "YYYY-MM-DD" — return records on/after this date.
            date_to     : ISO date string "YYYY-MM-DD" — return records on/before this date.
            search      : Free-text substring search on animal_type (case-insensitive).
        """
        query = "SELECT * FROM detections WHERE 1=1"
        params = []

        if animal_filter:
            query += " AND UPPER(animal_type) = ?"
            params.append(animal_filter.upper())

        if risk_filter:
            query += " AND UPPER(risk_level) = ?"
            params.append(risk_filter.upper())

        if zone_filter:
            query += " AND UPPER(zone) = ?"
            params.append(zone_filter.upper())

        # Date range — timestamp column is stored as "YYYY-MM-DD HH:MM:SS"
        if date_from:
            query += " AND timestamp >= ?"
            params.append(date_from + " 00:00:00")

        if date_to:
            query += " AND timestamp <= ?"
            params.append(date_to + " 23:59:59")

        # Free-text search on animal_type
        if search:
            query += " AND UPPER(animal_type) LIKE ?"
            params.append("%" + search.upper() + "%")

        query += " ORDER BY id DESC LIMIT ? OFFSET ?;"
        params.extend([limit, offset])

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]

    def get_total_count(
        self,
        animal_filter=None,
        risk_filter=None,
        zone_filter=None,
        date_from=None,
        date_to=None,
        search=None,
    ):
        """
        Return the total number of detections matching optional filters.
        Used by the frontend for pagination (how many pages exist).
        """
        query  = "SELECT COUNT(*) FROM detections WHERE 1=1"
        params = []
        if animal_filter:
            query += " AND UPPER(animal_type) = ?"
            params.append(animal_filter.upper())
        if risk_filter:
            query += " AND UPPER(risk_level) = ?"
            params.append(risk_filter.upper())
        if zone_filter:
            query += " AND UPPER(zone) = ?"
            params.append(zone_filter.upper())
        if date_from:
            query += " AND timestamp >= ?"
            params.append(date_from + " 00:00:00")
        if date_to:
            query += " AND timestamp <= ?"
            params.append(date_to + " 23:59:59")
        if search:
            query += " AND UPPER(animal_type) LIKE ?"
            params.append("%" + search.upper() + "%")
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return cursor.fetchone()[0]

    def get_distinct_animals(self):
        """
        Return a sorted list of all distinct animal_type values in the DB.
        Used to dynamically populate the animal filter dropdown.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT DISTINCT animal_type FROM detections ORDER BY animal_type;"
            )
            return [row[0] for row in cursor.fetchall()]

    def get_recent_detections(self, limit=10):
        """
        Retrieve the latest N detection records.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM detections ORDER BY id DESC LIMIT ?;", (limit,)
            )
            return [dict(row) for row in cursor.fetchall()]

    def get_statistics(self):
        """
        Compute real-time summary analytics from SQLite detection records.
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # 1. Total detection count
            cursor.execute("SELECT COUNT(*) FROM detections;")
            total_detections = cursor.fetchone()[0]

            # 2. Animal type distribution
            cursor.execute(
                "SELECT animal_type, COUNT(*) FROM detections GROUP BY animal_type ORDER BY COUNT(*) DESC;"
            )
            animal_distribution = {row[0]: row[1] for row in cursor.fetchall()}

            # 3. Risk level distribution
            cursor.execute(
                "SELECT risk_level, COUNT(*) FROM detections GROUP BY risk_level ORDER BY COUNT(*) DESC;"
            )
            risk_distribution = {row[0]: row[1] for row in cursor.fetchall()}

            # 4. Zone distribution
            cursor.execute(
                "SELECT zone, COUNT(*) FROM detections GROUP BY zone ORDER BY COUNT(*) DESC;"
            )
            zone_distribution = {row[0]: row[1] for row in cursor.fetchall()}

            # 5. Most frequently detected animal
            most_frequent_animal = (
                list(animal_distribution.keys())[0] if animal_distribution else "None"
            )

            # 6. Count with evidence images
            cursor.execute(
                "SELECT COUNT(*) FROM detections WHERE image_path IS NOT NULL AND image_path != '';"
            )
            evidence_count = cursor.fetchone()[0]

            # 7. Detection count over time (grouped by date/hour/minute or date for timeline)
            cursor.execute(
                """
                SELECT 
                    CASE 
                        WHEN (SELECT COUNT(DISTINCT date(timestamp)) FROM detections) > 1 
                        THEN strftime('%Y-%m-%d', timestamp)
                        ELSE strftime('%H:%M', timestamp)
                    END as time_label,
                    COUNT(*) as count
                FROM detections
                GROUP BY time_label
                ORDER BY min(timestamp) ASC
                LIMIT 30;
                """
            )
            detection_timeline = [
                {"time": row[0], "count": row[1]} for row in cursor.fetchall()
            ]

            # 8. Latest detection record
            cursor.execute("SELECT * FROM detections ORDER BY id DESC LIMIT 1;")
            latest_row = cursor.fetchone()
            latest_detection = dict(latest_row) if latest_row else None

            return {
                "total_detections": total_detections,
                "animal_distribution": animal_distribution,
                "risk_distribution": risk_distribution,
                "zone_distribution": zone_distribution,
                "detection_timeline": detection_timeline,
                "most_frequently_detected_animal": most_frequent_animal,
                "evidence_count": evidence_count,
                "latest_detection": latest_detection,
            }

    def clear_all(self):
        """
        Clear all records from the detections table (used for testing or reset).
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM detections;")
            cursor.execute("DELETE FROM sqlite_sequence WHERE name='detections';")
            conn.commit()
