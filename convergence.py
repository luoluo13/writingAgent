from database import get_db_connection
from datetime import datetime, timedelta
import json

def check_convergence():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM convergence_state WHERE id = 1")
    state = cursor.fetchone()
    
    # 检查是否过期
    if state and state['locked_until']:
        locked_until = datetime.fromisoformat(state['locked_until'])
        if datetime.now() > locked_until:
            conn.close()
            reset_convergence()
            return None
            
    conn.close()
    return state

def update_convergence(score, template_id=None):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM convergence_state WHERE id = 1")
    state = cursor.fetchone()
    
    new_count = state['consecutive_high_scores']
    if score >= 4:
        new_count += 1
    else:
        new_count = 0
        if state['locked_template_id']: # 如果已锁定但得分低，则解锁
            reset_convergence()
            return

    if new_count >= 5 and not state['locked_template_id'] and template_id:
        # 触发收敛
        locked_until = (datetime.now() + timedelta(days=14)).isoformat()
        cursor.execute('''
            UPDATE convergence_state 
            SET locked_template_id = ?, locked_temperature = 0.6, 
                locked_until = ?, consecutive_high_scores = ?
            WHERE id = 1
        ''', (template_id, locked_until, new_count))
    else:
        cursor.execute("UPDATE convergence_state SET consecutive_high_scores = ? WHERE id = 1", (new_count,))
        
    conn.commit()
    conn.close()

def reset_convergence():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE convergence_state 
        SET locked_template_id = NULL, locked_temperature = NULL, 
            locked_until = NULL, consecutive_high_scores = 0
        WHERE id = 1
    ''')
    conn.commit()
    conn.close()
