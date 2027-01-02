# memory/enhanced_memory.py
import sqlite3
import json
import time
from pathlib import Path
from typing import Any, Optional, List, Dict
from datetime import datetime, timedelta

DB_PATH = Path("enhanced_memory.db")

def get_plan_for_run(run_id: str):
    return memory_store.read_short(f"{run_id}.plan")


class EnhancedMemoryStore:
    def __init__(self):
        self._init_database()
    
    def _conn(self):
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        return conn
    
    def _init_database(self):
        conn = self._conn()
        
        # Enhanced tables for intelligent memory
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS kv (
                key TEXT PRIMARY KEY,
                value TEXT,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                user_message TEXT,
                agent_response TEXT,
                intent TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                user_feedback TEXT
            );
            
            CREATE TABLE IF NOT EXISTS user_patterns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pattern_type TEXT,
                pattern_data TEXT,
                frequency INTEGER DEFAULT 1,
                last_seen DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            
            CREATE TABLE IF NOT EXISTS proactive_triggers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trigger_type TEXT,
                condition_data TEXT,
                suggested_action TEXT,
                is_active BOOLEAN DEFAULT 1
            );
            
            CREATE TABLE IF NOT EXISTS learning_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                interaction_id TEXT,
                user_query TEXT,
                system_response TEXT,
                user_satisfaction INTEGER,
                improvement_notes TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()
        conn.close()
    
    # Original methods (backward compatibility)
    def write_short(self, key: str, value: Any):
        conn = self._conn()
        conn.execute("INSERT OR REPLACE INTO kv (key, value) VALUES (?, ?)", (key, json.dumps(value)))
        conn.commit()
        conn.close()
    
    def read_short(self, key: str) -> Optional[Any]:
        conn = self._conn()
        cur = conn.execute("SELECT value FROM kv WHERE key = ?", (key,))
        row = cur.fetchone()
        conn.close()
        return json.loads(row[0]) if row else None
    
    def append_long(self, namespace: str, record: Any):
        existing = self.read_short(namespace) or []
        existing.append(record)
        self.write_short(namespace, existing)
    
    # NEW: Conversation Memory
    def save_conversation(self, session_id: str, user_message: str, agent_response: str, intent: str = None):
        conn = self._conn()
        conn.execute("""
            INSERT INTO conversations (session_id, user_message, agent_response, intent)
            VALUES (?, ?, ?, ?)
        """, (session_id, user_message, agent_response, intent))
        conn.commit()
        conn.close()
    
    def get_conversation_history(self, session_id: str, limit: int = 10) -> List[Dict]:
        conn = self._conn()
        cur = conn.execute("""
            SELECT user_message, agent_response, intent, timestamp
            FROM conversations 
            WHERE session_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
        """, (session_id, limit))
        
        history = []
        for row in cur.fetchall():
            history.append({
                "user_message": row[0],
                "agent_response": row[1], 
                "intent": row[2],
                "timestamp": row[3]
            })
        
        conn.close()
        return history
    
    def get_plan_for_run(run_id: str):
        return memory_store.read_short(f"{run_id}.plan")

    
    # NEW: User Pattern Learning
    def learn_user_pattern(self, pattern_type: str, pattern_data: Dict):
        conn = self._conn()
        pattern_json = json.dumps(pattern_data)
        
        # Check if pattern exists, update frequency
        cur = conn.execute("SELECT id, frequency FROM user_patterns WHERE pattern_type = ? AND pattern_data = ?", 
                          (pattern_type, pattern_json))
        existing = cur.fetchone()
        
        if existing:
            conn.execute("UPDATE user_patterns SET frequency = ?, last_seen = CURRENT_TIMESTAMP WHERE id = ?",
                        (existing[1] + 1, existing[0]))
        else:
            conn.execute("INSERT INTO user_patterns (pattern_type, pattern_data) VALUES (?, ?)",
                        (pattern_type, pattern_json))
        
        conn.commit()
        conn.close()
    
    def get_user_patterns(self, pattern_type: str = None) -> List[Dict]:
        conn = self._conn()
        if pattern_type:
            cur = conn.execute("SELECT * FROM user_patterns WHERE pattern_type = ? ORDER BY frequency DESC", (pattern_type,))
        else:
            cur = conn.execute("SELECT * FROM user_patterns ORDER BY frequency DESC")
        
        patterns = []
        for row in cur.fetchall():
            patterns.append({
                "id": row[0],
                "pattern_type": row[1],
                "pattern_data": json.loads(row[2]),
                "frequency": row[3],
                "last_seen": row[4]
            })
        
        conn.close()
        return patterns
    
    # NEW: Proactive Suggestions
    def add_proactive_trigger(self, trigger_type: str, condition_data: Dict, suggested_action: str):
        conn = self._conn()
        conn.execute("""
            INSERT INTO proactive_triggers (trigger_type, condition_data, suggested_action)
            VALUES (?, ?, ?)
        """, (trigger_type, json.dumps(condition_data), suggested_action))
        conn.commit()
        conn.close()
    
    def get_active_triggers(self) -> List[Dict]:
        conn = self._conn()
        cur = conn.execute("SELECT * FROM proactive_triggers WHERE is_active = 1")
        
        triggers = []
        for row in cur.fetchall():
            triggers.append({
                "id": row[0],
                "trigger_type": row[1],
                "condition_data": json.loads(row[2]),
                "suggested_action": row[3]
            })
        
        conn.close()
        return triggers
    
    # NEW: Learning & Feedback
    def save_learning_feedback(self, interaction_id: str, user_query: str, system_response: str, 
                             user_satisfaction: int, improvement_notes: str = ""):
        conn = self._conn()
        conn.execute("""
            INSERT INTO learning_feedback 
            (interaction_id, user_query, system_response, user_satisfaction, improvement_notes)
            VALUES (?, ?, ?, ?, ?)
        """, (interaction_id, user_query, system_response, user_satisfaction, improvement_notes))
        conn.commit()
        conn.close()
    
    def get_learning_insights(self, days_back: int = 30) -> Dict:
        conn = self._conn()
        since_date = (datetime.now() - timedelta(days=days_back)).isoformat()
        
        cur = conn.execute("""
            SELECT 
                AVG(user_satisfaction) as avg_satisfaction,
                COUNT(*) as total_interactions,
                COUNT(CASE WHEN user_satisfaction >= 4 THEN 1 END) as positive_interactions
            FROM learning_feedback
            WHERE timestamp >= ?
        """, (since_date,))
        
        stats = cur.fetchone()
        conn.close()
        
        return {
            "avg_satisfaction": stats[0] or 0,
            "total_interactions": stats[1] or 0,
            "positive_rate": (stats[2] / stats[1]) if stats[1] > 0 else 0
        }

# Singleton instance
memory_store = EnhancedMemoryStore()

# Backward compatibility functions
def write_short(key: str, value: Any):
    return memory_store.write_short(key, value)

def read_short(key: str) -> Optional[Any]:
    return memory_store.read_short(key)

def append_long(namespace: str, record: Any):
    return memory_store.append_long(namespace, record)