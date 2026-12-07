"""
SQLite Database Persistence Layer for Aquaculture AI.

Provides safe, parameterized SQLite operations for:
1. Users & Role-Based Access Control (users)
2. Multi-Pond Management (ponds)
3. Water quality sensor telemetry (water_measurements)
4. Computer vision analysis records (vision_analyses)
5. Decision alerts and audit logs (decision_alerts)
6. IoT device registry & suspicious activity monitoring (iot_devices, device_activity_logs)
"""

import sqlite3
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from aquaculture.auth.security import hash_password
from aquaculture.config import (
    DATABASE_PATH,
    DEFAULT_ADMIN_PASSWORD,
    DEFAULT_ADMIN_USERNAME,
)


def get_connection() -> sqlite3.Connection:
    """Returns a SQLite connection with row dictionary factory."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DATABASE_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(cursor: sqlite3.Cursor, table: str, column: str, definition: str) -> None:
    """Safely adds a missing column during schema migration."""
    cursor.execute(f"PRAGMA table_info({table})")
    existing = {row[1] for row in cursor.fetchall()}
    if column not in existing:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def init_db() -> None:
    """Initializes and migrates all database tables idempotently."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # 1. Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                full_name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'farmer',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("UPDATE users SET role = 'farmer' WHERE role IN ('operator', 'viewer')")

        # 2. Ponds table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS ponds (
                pond_id TEXT PRIMARY KEY,
                owner_user_id INTEGER DEFAULT 1,
                name TEXT NOT NULL,
                species TEXT DEFAULT 'Rohu (Labeo rohita)',
                volume_liters REAL DEFAULT 50000.0,
                location TEXT DEFAULT 'Main Farm Sector',
                stocking_count INTEGER DEFAULT 1000,
                initial_mean_weight_kg REAL DEFAULT 0.05,
                stocked_at TEXT,
                status TEXT DEFAULT 'active',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        _ensure_column(cursor, "ponds", "owner_user_id", "INTEGER DEFAULT 1")
        _ensure_column(cursor, "ponds", "location", "TEXT DEFAULT 'Main Farm Sector'")
        _ensure_column(cursor, "ponds", "stocking_count", "INTEGER DEFAULT 1000")
        _ensure_column(cursor, "ponds", "initial_mean_weight_kg", "REAL DEFAULT 0.05")
        _ensure_column(cursor, "ponds", "stocked_at", "TEXT")
        _ensure_column(cursor, "ponds", "status", "TEXT DEFAULT 'active'")

        # 3. Water Quality Measurements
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

        # 4. Vision Analysis Records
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

        # 5. Decision Support & Alert History
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS decision_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pond_id TEXT NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                advisory_level TEXT NOT NULL,
                composite_risk_score INTEGER,
                active_alerts_count INTEGER,
                remediation_summary TEXT,
                alert_source TEXT DEFAULT 'manual_analysis',
                status TEXT DEFAULT 'open',
                acknowledged_by TEXT,
                acknowledged_at TIMESTAMP,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        _ensure_column(cursor, "decision_alerts", "alert_source", "TEXT DEFAULT 'manual_analysis'")
        _ensure_column(cursor, "decision_alerts", "status", "TEXT DEFAULT 'open'")
        _ensure_column(cursor, "decision_alerts", "acknowledged_by", "TEXT")
        _ensure_column(cursor, "decision_alerts", "acknowledged_at", "TIMESTAMP")
        _ensure_column(cursor, "decision_alerts", "affected_parameter", "TEXT DEFAULT 'General'")
        _ensure_column(cursor, "decision_alerts", "risk_level", "TEXT DEFAULT 'MEDIUM'")

        # 5b. Application Settings (Admin-configurable basic thresholds)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS app_settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT NOT NULL,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        default_settings = {
            "default_mean_weight_kg": "0.35",
            "do_safe_min": "5.0",
            "do_critical_low": "3.0",
            "ammonia_safe_max": "0.05",
        }
        for k, v in default_settings.items():
            cursor.execute("INSERT OR IGNORE INTO app_settings (setting_key, setting_value) VALUES (?, ?)", (k, v))

        # 6. IoT Device Registry (ESP32 & Water Quality Nodes)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS iot_devices (
                device_id TEXT PRIMARY KEY,
                pond_id TEXT NOT NULL,
                name TEXT NOT NULL,
                device_type TEXT DEFAULT 'ESP32_WQ_NODE',
                api_key_hash TEXT NOT NULL,
                hmac_secret TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active',
                last_seen_at TIMESTAMP,
                last_ip TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (pond_id) REFERENCES ponds (pond_id)
            )
        """)

        # 7. IoT Device Activity & Security Monitoring Logs
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS device_activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL,
                pond_id TEXT,
                ip_address TEXT,
                event_type TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'INFO',
                is_suspicious INTEGER NOT NULL DEFAULT 0,
                details TEXT,
                timestamp TIMESTAMP NOT NULL
            )
        """)

        # Seed default demonstration pond if not exists
        cursor.execute("""
            INSERT OR IGNORE INTO ponds (pond_id, name, species, volume_liters, location, stocking_count, initial_mean_weight_kg, stocked_at, status)
            VALUES ('pond_1', 'Demo Production Pond A1', 'Rohu (Labeo rohita)', 100000.0, 'Sector A', 1200, 0.08, ?, 'active')
        """, ((datetime.utcnow() - timedelta(days=30)).date().isoformat(),))

        # Seed default admin account if no users exist
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                INSERT INTO users (username, email, full_name, password_hash, role, is_active)
                VALUES (?, ?, ?, ?, 'admin', 1)
            """, (
                DEFAULT_ADMIN_USERNAME,
                "admin@aquapro.local",
                "System Administrator",
                hash_password(DEFAULT_ADMIN_PASSWORD),
            ))

        conn.commit()


# ----------------- USER & AUTH OPERATIONS -----------------

def create_user(
    username: str,
    email: str,
    full_name: str,
    password_hash: str,
    role: str = "farmer",
) -> Dict[str, Any]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO users (username, email, full_name, password_hash, role, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (username.strip(), email.strip().lower(), full_name.strip(), password_hash, role))
        conn.commit()
        user_id = cursor.lastrowid
        return get_user_by_id(user_id)  # type: ignore[return-value]


def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE username = ?", (username.strip(),))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),))
        row = cursor.fetchone()
        return dict(row) if row else None


def get_user_by_id(user_id: int) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def list_users() -> List[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, username, email, full_name, role, is_active, created_at
            FROM users ORDER BY id ASC
        """)
        return [dict(r) for r in cursor.fetchall()]


def update_user_role(user_id: int, role: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
        conn.commit()
    return get_user_by_id(user_id)


def update_user_status(user_id: int, is_active: bool) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, user_id))
        conn.commit()
    return get_user_by_id(user_id)


# ----------------- MULTI-POND MANAGEMENT OPERATIONS -----------------

def list_ponds(owner_user_id: Optional[int] = None) -> List[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        if owner_user_id is not None:
            cursor.execute("SELECT * FROM ponds WHERE owner_user_id = ? ORDER BY created_at ASC", (owner_user_id,))
        else:
            cursor.execute("SELECT * FROM ponds ORDER BY created_at ASC")
        return [dict(r) for r in cursor.fetchall()]


def get_pond(pond_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM ponds WHERE pond_id = ?", (pond_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def create_pond(
    pond_id: str,
    name: str,
    species: str = "Rohu (Labeo rohita)",
    volume_liters: float = 50000.0,
    location: str = "Main Farm Sector",
    stocking_count: int = 1000,
    initial_mean_weight_kg: float = 0.05,
    stocked_at: Optional[str] = None,
    owner_user_id: int = 1,
) -> Dict[str, Any]:
    stocked_date = stocked_at or datetime.utcnow().date().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO ponds (pond_id, owner_user_id, name, species, volume_liters, location, stocking_count, initial_mean_weight_kg, stocked_at, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
        """, (pond_id, owner_user_id, name, species, volume_liters, location, stocking_count, initial_mean_weight_kg, stocked_date))
        conn.commit()
    return get_pond(pond_id)  # type: ignore[return-value]


def update_pond(pond_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    allowed = {"name", "species", "volume_liters", "location", "stocking_count", "initial_mean_weight_kg", "stocked_at", "status"}
    filtered = {k: v for k, v in updates.items() if k in allowed and v is not None}
    if not filtered:
        return get_pond(pond_id)
    set_clause = ", ".join(f"{k} = ?" for k in filtered)
    values = list(filtered.values()) + [pond_id]
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(f"UPDATE ponds SET {set_clause} WHERE pond_id = ?", values)
        conn.commit()
    return get_pond(pond_id)


def delete_pond(pond_id: str) -> bool:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM water_measurements WHERE pond_id = ?", (pond_id,))
        cursor.execute("DELETE FROM vision_analyses WHERE pond_id = ?", (pond_id,))
        cursor.execute("DELETE FROM decision_alerts WHERE pond_id = ?", (pond_id,))
        cursor.execute("DELETE FROM iot_devices WHERE pond_id = ?", (pond_id,))
        cursor.execute("DELETE FROM ponds WHERE pond_id = ?", (pond_id,))
        conn.commit()
        return cursor.rowcount > 0


# ----------------- WATER QUALITY & VISION OPERATIONS -----------------

def save_water_reading(
    pond_id: str,
    temperature: Optional[float],
    ph: Optional[float],
    dissolved_oxygen: Optional[float],
    ammonia: Optional[float],
    turbidity: Optional[float],
    timestamp: Optional[str] = None,
    source: str = "manual",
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


def get_water_readings_since(pond_id: str, since_iso: str) -> List[Dict[str, Any]]:
    """Retrieves water readings since a given ISO timestamp ordered chronologically."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT * FROM water_measurements
            WHERE pond_id = ? AND timestamp >= ?
            ORDER BY timestamp ASC
        """, (pond_id, since_iso))
        return [dict(r) for r in cursor.fetchall()]


def save_vision_analysis(
    pond_id: str,
    fish_count: int,
    mean_confidence: float,
    disease_class: str,
    disease_confidence: float,
    is_inconclusive: bool = False,
    estimated_biomass_kg: Optional[float] = None,
    image_path: Optional[str] = None,
    media_type: str = "image",
    timestamp: Optional[str] = None,
) -> int:
    """Stores fish detection and health analysis result."""
    ts = timestamp or datetime.utcnow().isoformat()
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
    """Retrieves recent vision analyses (newest first)."""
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


# ----------------- AUTOMATIC ALERTS OPERATIONS -----------------

def save_decision_alert(
    pond_id: str,
    advisory_level: str,
    composite_risk_score: int,
    active_alerts_count: int,
    remediation_summary: str,
    alert_source: str = "manual_analysis",
    timestamp: Optional[str] = None,
    affected_parameter: str = "General",
    risk_level: str = "MEDIUM",
) -> int:
    ts = timestamp or datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO decision_alerts
            (pond_id, timestamp, advisory_level, composite_risk_score, active_alerts_count, remediation_summary, alert_source, status, affected_parameter, risk_level)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?)
        """, (pond_id, ts, advisory_level, composite_risk_score, active_alerts_count, remediation_summary, alert_source, affected_parameter, risk_level))
        conn.commit()
        return cursor.lastrowid


def list_alerts(
    pond_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    owner_user_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    query = """
        SELECT a.* FROM decision_alerts a
        LEFT JOIN ponds p ON a.pond_id = p.pond_id
        WHERE 1=1
    """
    params: List[Any] = []
    if owner_user_id is not None:
        query += " AND p.owner_user_id = ?"
        params.append(owner_user_id)
    if pond_id:
        query += " AND a.pond_id = ?"
        params.append(pond_id)
    if status:
        query += " AND a.status = ?"
        params.append(status)
    query += " ORDER BY a.timestamp DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return [dict(r) for r in cursor.fetchall()]


def get_app_settings() -> Dict[str, str]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT setting_key, setting_value FROM app_settings")
        return {row[0]: row[1] for row in cursor.fetchall()}


def update_app_settings(updates: Dict[str, Any]) -> Dict[str, str]:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        for k, v in updates.items():
            if v is not None:
                cursor.execute("""
                    INSERT INTO app_settings (setting_key, setting_value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value, updated_at = excluded.updated_at
                """, (str(k), str(v), now))
        conn.commit()
    return get_app_settings()


def update_alert_status(alert_id: int, new_status: str, actor_username: str) -> Optional[Dict[str, Any]]:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE decision_alerts
            SET status = ?, acknowledged_by = ?, acknowledged_at = ?
            WHERE id = ?
        """, (new_status, actor_username, now, alert_id))
        conn.commit()
        cursor.execute("SELECT * FROM decision_alerts WHERE id = ?", (alert_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


# ----------------- IOT DEVICE & ACTIVITY MONITORING OPERATIONS -----------------

def create_iot_device(
    device_id: str,
    pond_id: str,
    name: str,
    device_type: str,
    api_key_hash: str,
    hmac_secret: str,
) -> Dict[str, Any]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO iot_devices (device_id, pond_id, name, device_type, api_key_hash, hmac_secret, status)
            VALUES (?, ?, ?, ?, ?, ?, 'active')
        """, (device_id, pond_id, name, device_type, api_key_hash, hmac_secret))
        conn.commit()
    return get_iot_device(device_id)  # type: ignore[return-value]


def get_iot_device(device_id: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM iot_devices WHERE device_id = ?", (device_id,))
        row = cursor.fetchone()
        return dict(row) if row else None


def list_iot_devices(pond_id: Optional[str] = None) -> List[Dict[str, Any]]:
    query = "SELECT device_id, pond_id, name, device_type, status, last_seen_at, last_ip, created_at FROM iot_devices"
    params: List[Any] = []
    if pond_id:
        query += " WHERE pond_id = ?"
        params.append(pond_id)
    query += " ORDER BY created_at DESC"
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return [dict(r) for r in cursor.fetchall()]


def update_iot_device_status(device_id: str, status: str) -> Optional[Dict[str, Any]]:
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE iot_devices SET status = ? WHERE device_id = ?", (status, device_id))
        conn.commit()
    return get_iot_device(device_id)


def touch_iot_device(device_id: str, ip_address: Optional[str]) -> None:
    now = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            UPDATE iot_devices SET last_seen_at = ?, last_ip = ? WHERE device_id = ?
        """, (now, ip_address, device_id))
        conn.commit()


def log_device_activity(
    device_id: str,
    event_type: str,
    severity: str = "INFO",
    is_suspicious: bool = False,
    details: str = "",
    pond_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> int:
    ts = datetime.utcnow().isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO device_activity_logs (device_id, pond_id, ip_address, event_type, severity, is_suspicious, details, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (device_id, pond_id, ip_address, event_type, severity, 1 if is_suspicious else 0, details, ts))
        conn.commit()
        return cursor.lastrowid


def list_device_activity_logs(
    device_id: Optional[str] = None,
    suspicious_only: bool = False,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    query = "SELECT * FROM device_activity_logs WHERE 1=1"
    params: List[Any] = []
    if device_id:
        query += " AND device_id = ?"
        params.append(device_id)
    if suspicious_only:
        query += " AND is_suspicious = 1"
    query += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        return [dict(r) for r in cursor.fetchall()]


def count_recent_device_requests(device_id: str, window_seconds: int = 60) -> int:
    cutoff = (datetime.utcnow() - timedelta(seconds=window_seconds)).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) FROM device_activity_logs
            WHERE device_id = ? AND timestamp >= ?
        """, (device_id, cutoff))
        return int(cursor.fetchone()[0])
