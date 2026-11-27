"""
Workout Logger - SQLite Database Persistence Layer
Stores and aggregates workout history, repetitions, sets, duration, and exercise statistics.
"""

import sqlite3
import os
import threading
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

DB_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(DB_DIR, "workouts.db")

class WorkoutLogger:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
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
        
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO workouts (exercise_type, sets, reps, duration_seconds, created_at)
                    VALUES (?, ?, ?, ?, ?)
                """, (exercise_type, max(1, int(sets)), max(0, int(reps)), max(0, int(duration_seconds)), datetime.now().isoformat()))
                conn.commit()
                workout_id = cursor.lastrowid
                
        return {
            "id": workout_id,
            "exercise_type": exercise_type,
            "sets": sets,
            "reps": reps,
            "duration_seconds": duration_seconds
        }

    def get_recent_workouts(self, limit: int = 5) -> List[Dict[str, Any]]:
        """Retrieve recent workouts ordered by newest first"""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT id, exercise_type, sets, reps, duration_seconds, created_at
                    FROM workouts
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (limit,))
                rows = cursor.fetchall()

        results = []
        for r in rows:
            created_dt = datetime.fromisoformat(str(r["created_at"])) if isinstance(r["created_at"], str) else r["created_at"]
            date_str = created_dt.strftime("%Y-%m-%d %H:%M") if hasattr(created_dt, "strftime") else str(created_dt)[:16]
            results.append({
                "id": r["id"],
                "date": date_str,
                "exercise_type": r["exercise_type"],
                "sets": r["sets"],
                "reps": r["reps"],
                "duration_seconds": r["duration_seconds"]
            })
        return results

    def get_weekly_stats(self) -> Dict[str, Dict[str, int]]:
        """Calculate workout count for each day over the past 7 days"""
        today = datetime.now().date()
        stats = {}
        for i in range(7):
            day = today - timedelta(days=6 - i)
            day_name = day.strftime("%A")
            stats[day_name] = {"workout_count": 0, "date": day.isoformat()}

        week_ago = datetime.now() - timedelta(days=7)
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT created_at FROM workouts
                    WHERE created_at >= ?
                """, (week_ago.isoformat(),))
                rows = cursor.fetchall()

        for r in rows:
            try:
                dt = datetime.fromisoformat(str(r["created_at"]))
                day_name = dt.strftime("%A")
                if day_name in stats:
                    stats[day_name]["workout_count"] += 1
            except Exception:
                continue

        return stats

    def get_exercise_distribution(self) -> Dict[str, int]:
        """Aggregate total workouts grouped by exercise type"""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT exercise_type, COUNT(*) as count
                    FROM workouts
                    GROUP BY exercise_type
                    ORDER BY count DESC
                """)
                rows = cursor.fetchall()
        return {r["exercise_type"]: r["count"] for r in rows}

    def get_user_stats(self) -> Dict[str, int]:
        """Calculate global user statistics: total workouts, distinct exercises, streak days"""
        with self._lock:
            with self._get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*), COUNT(DISTINCT exercise_type) FROM workouts")
                total_workouts, total_exercises = cursor.fetchone()

                # Calculate current active day streak
                cursor.execute("""
                    SELECT DISTINCT DATE(created_at) as workout_date 
                    FROM workouts 
                    ORDER BY workout_date DESC
                """)
                distinct_dates = [r[0] for r in cursor.fetchall() if r[0]]

        streak = 0
        if distinct_dates:
            today_str = datetime.now().date().isoformat()
            yesterday_str = (datetime.now().date() - timedelta(days=1)).isoformat()
            
            # If the user worked out today or yesterday, streak is alive
            if distinct_dates[0] in (today_str, yesterday_str):
                current_check = datetime.fromisoformat(distinct_dates[0]).date()
                for d_str in distinct_dates:
                    d = datetime.fromisoformat(d_str).date()
                    if d == current_check:
                        streak += 1
                        current_check -= timedelta(days=1)
                    else:
                        break

        return {
            "total_workouts": total_workouts or 0,
            "total_exercises": total_exercises or 0,
            "streak_days": streak
        }
