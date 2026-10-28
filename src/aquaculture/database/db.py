"""
SQLite Database Persistence Layer for Aquaculture AI.

Provides safe, parameterized SQLite operations for:
1. Water quality sensor telemetry
2. Computer vision analysis records
3. Decision alerts and audit logs
"""

import sqlite3
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
from aquaculture.config import DATABASE_PATH

def get_connection() -> sqlite3.Connection:
    """Returns a SQLite connection with row dictionary factory."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes standard database tables."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # 1. Ponds table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ponds (
                pond_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                species TEXT DEFAULT 'Rohu (Labeo rohita)',
                volume_liters REAL DEFAULT 50000.0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # 2. Water Quality Measurements
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS water_measurements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pond_id TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                temperature REAL,
                ph REAL,
                dissolved_oxygen REAL,
                ammonia REAL,
                turbidity REAL,
                source TEXT DEFAULT 'manual',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pond_id) REFERENCES ponds (pond_id)
            )
        """)

        # 3. Vision Analysis Records
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vision_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pond_id TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                media_type TEXT DEFAULT 'image',
                fish_count INTEGER DEFAULT 0,
                mean_confidence REAL DEFAULT 0.0,
                disease_class TEXT,
                disease_confidence REAL,
                is_inconclusive BOOLEAN DEFAULT 0,
                estimated_biomass_kg REAL,
                image_path TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pond_id) REFERENCES ponds (pond_id)
            )
        """)

        # 4. Decision Support & Alert History
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS decision_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pond_id TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                advisory_level TEXT NOT NULL,
                composite_risk_score INTEGER,
                active_alerts_count INTEGER,
                remediation_summary TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Insert a default demonstration pond if not exists
        cursor.execute("""
            INSERT OR IGNORE INTO ponds (pond_id, name, species, volume_liters)
            VALUES ('pond_1', 'Demo Production Pond A1', 'Rohu (Labeo rohita)', 100000.0)
        """)

        conn.commit()

def save_water_reading(
    pond_id: str,
    temperature: Optional[float],
    ph: Optional[float],
    dissolved_oxygen: Optional[float],
    ammonia: Optional[float],
    turbidity: Optional[float],
    timestamp: Optional[str] = None,
    source: str = "manual"
) -> int:
    """Inserts a validated water reading using parameterized query."""
    ts = timestamp or datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO water_measurements (pond_id, timestamp, temperature, ph, dissolved_oxygen, ammonia, turbidity, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (pond_id, ts, temperature, ph, dissolved_oxygen, ammonia, turbidity, source))
        conn.commit()
        return cursor.lastrowid

def get_recent_water_readings(pond_id: str = "pond_1", limit: int = 50) -> List[Dict[str, Any]]:
    """Retrieves recent water measurements ordered chronologically."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM water_measurements
            WHERE pond_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (pond_id, limit))
        rows = cursor.fetchall()
        return [dict(r) for r in reversed(rows)]

def save_vision_analysis(
    pond_id: str,
    fish_count: int,
    mean_confidence: float,
    disease_class: str,
    disease_confidence: float,
    is_inconclusive: bool = False,
    estimated_biomass_kg: Optional[float] = None,
    image_path: Optional[str] = None,
    media_type: str = "image"
) -> int:
    """Stores fish detection and health analysis result."""
    ts = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO vision_analyses 
            (pond_id, timestamp, media_type, fish_count, mean_confidence, disease_class, disease_confidence, is_inconclusive, estimated_biomass_kg, image_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (pond_id, ts, media_type, fish_count, mean_confidence, disease_class, disease_confidence, 1 if is_inconclusive else 0, estimated_biomass_kg, image_path))
        conn.commit()
        return cursor.lastrowid

def get_recent_vision_analyses(pond_id: str = "pond_1", limit: int = 20) -> List[Dict[str, Any]]:
    """Retrieves recent vision analyses."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM vision_analyses
            WHERE pond_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (pond_id, limit))
        rows = cursor.fetchall()
        return [dict(r) for r in rows]
