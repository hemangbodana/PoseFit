"""
Workout Logger - SQLite Database Persistence Layer
Stores and aggregates workout history, repetitions, sets, duration, and exercise statistics.
"""

import sqlite3
import os
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from config import Config

DEFAULT_DB_PATH = Config.DATABASE_PATH

class WorkoutLogger:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._lock = threading.Lock()
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        """Create workout table and indexes if they don't exist"""
        with self._lock:
            with self._get_connection() as conn:
                conn.execute("""
                    CREATE TABLE IF NOT EXISTS workouts (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        exercise_type TEXT NOT NULL,
                        sets INTEGER NOT NULL DEFAULT 1,
                        reps INTEGER NOT NULL DEFAULT 0,
                        duration_seconds INTEGER NOT NULL DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                conn.execute("""
                    CREATE INDEX IF NOT EXISTS idx_workouts_created_at 
                    ON workouts(created_at)
                """)
                conn.commit()

    def log_workout(self, exercise_type: str, sets: int = 1, reps: int = 0, duration_seconds: int = 0) -> Dict[str, Any]:
        """Save completed workout to database"""
        if not exercise_type:
            return {}
        
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "INSERT INTO workouts (exercise_type, sets, reps, duration_seconds, created_at) VALUES (?, ?, ?, ?, ?)",
                    (exercise_type, sets, reps, duration_seconds, now_str)
                )
                conn.commit()
                workout_id = cursor.lastrowid
                return {
                    "id": workout_id,
                    "exercise_type": exercise_type,
                    "sets": sets,
                    "reps": reps,
                    "duration_seconds": duration_seconds,
                    "created_at": now_str
                }

    def get_recent_workouts(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve most recent workout sessions"""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT id, exercise_type, sets, reps, duration_seconds, created_at FROM workouts ORDER BY created_at DESC LIMIT ?",
                    (limit,)
                )
                rows = cursor.fetchall()
                results = []
                for row in rows:
                    results.append({
                        "id": row["id"],
                        "exercise_type": row["exercise_type"],
                        "sets": row["sets"],
                        "reps": row["reps"],
                        "duration_seconds": row["duration_seconds"],
                        "date": row["created_at"]
                    })
                return results

    def get_weekly_stats(self) -> Dict[str, Any]:
        """Aggregate workouts by day of the week for past 7 days"""
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        stats = {day: {"workout_count": 0, "total_reps": 0, "total_duration": 0} for day in days}
        
        one_week_ago = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S")
        
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT exercise_type, sets, reps, duration_seconds, created_at FROM workouts WHERE created_at >= ?",
                    (one_week_ago,)
                )
                rows = cursor.fetchall()
                for row in rows:
                    created_at_str = row["created_at"]
                    try:
                        # SQLite DEFAULT CURRENT_TIMESTAMP format: YYYY-MM-DD HH:MM:SS
                        created_dt = datetime.strptime(created_at_str, "%Y-%m-%d %H:%M:%S")
                    except Exception:
                        try:
                            created_dt = datetime.fromisoformat(created_at_str)
                        except Exception:
                            continue
                    day_name = days[created_dt.weekday()]
                    stats[day_name]["workout_count"] += 1
                    stats[day_name]["total_reps"] += row["reps"]
                    stats[day_name]["total_duration"] += row["duration_seconds"]
                    
        return stats

    def get_exercise_distribution(self) -> Dict[str, int]:
        """Count distribution of exercise types performed"""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    "SELECT exercise_type, COUNT(*) as count FROM workouts GROUP BY exercise_type ORDER BY count DESC"
                )
                rows = cursor.fetchall()
                return {row["exercise_type"]: row["count"] for row in rows}

    def get_user_stats(self) -> Dict[str, Any]:
        """Compute lifetime aggregate workout metrics"""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.execute("SELECT COUNT(*) as total_workouts, SUM(reps) as total_reps, SUM(duration_seconds) as total_seconds FROM workouts")
                summary = cursor.fetchone()
                total_workouts = summary["total_workouts"] or 0
                total_reps = summary["total_reps"] or 0
                total_seconds = summary["total_seconds"] or 0
                
                cursor = conn.execute("SELECT COUNT(DISTINCT exercise_type) as total_exercises FROM workouts")
                exercises_summary = cursor.fetchone()
                total_exercises = exercises_summary["total_exercises"] or 0
                
                # Compute streak
                streak_days = self._calculate_streak(conn)
                
                return {
                    "total_workouts": total_workouts,
                    "total_reps": total_reps,
                    "total_seconds": total_seconds,
                    "total_exercises": total_exercises,
                    "streak_days": streak_days
                }

    def _calculate_streak(self, conn: sqlite3.Connection) -> int:
        """Calculate continuous day streak of workouts"""
        cursor = conn.execute("SELECT DISTINCT date(created_at) as workout_date FROM workouts ORDER BY workout_date DESC")
        dates = [row["workout_date"] for row in cursor.fetchall()]
        
        if not dates:
            return 0
            
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        try:
            most_recent = datetime.strptime(dates[0], "%Y-%m-%d").date()
        except Exception:
            return 0
            
        if most_recent != today and most_recent != yesterday:
            return 0
            
        streak = 1
        expected = most_recent - timedelta(days=1)
        
        for date_str in dates[1:]:
            try:
                d = datetime.strptime(date_str, "%Y-%m-%d").date()
                if d == expected:
                    streak += 1
                    expected = expected - timedelta(days=1)
                else:
                    break
            except Exception:
                break
                
        return streak
