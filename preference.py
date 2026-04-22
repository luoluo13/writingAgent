from database import get_db_connection
import json
from datetime import datetime

def update_user_prefs():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 获取最近20个章节
    cursor.execute('''
        SELECT features, c.id, s.score 
        FROM chapters c
        LEFT JOIN scores s ON c.id = s.chapter_id
        ORDER BY c.created_at DESC LIMIT 20
    ''')
    rows = cursor.fetchall()
    
    if not rows:
        return

    total_weight = 0
    agg_theme = {"suspense": 0, "humor": 0, "tragedy": 0}
    agg_sentiment = 0
    agg_style = {"avg_sentence_len": 0, "dialogue_ratio": 0}

    for i, row in enumerate(rows):
        features = json.loads(row['features']) if row['features'] else {}
        if not features: continue
        
        score = row['score'] if row['score'] else 3
        # 时间加权 (越近权重越高) + 评分加权
        weight = (1.0 / (i + 1)) * (score / 3.0)
        total_weight += weight
        
        for k in agg_theme:
            agg_theme[k] += features.get('theme_prefs', {}).get(k, 0) * weight
        
        agg_sentiment += features.get('sentiment_score', 0) * weight
        
        style = features.get('style_prefs', {})
        agg_style['avg_sentence_len'] += style.get('avg_sentence_len', 15) * weight
        agg_style['dialogue_ratio'] += style.get('dialogue_ratio', 0.3) * weight

    if total_weight > 0:
        final_theme = {k: v / total_weight for k, v in agg_theme.items()}
        final_sentiment = agg_sentiment / total_weight
        final_style = {k: v / total_weight for k, v in agg_style.items()}
        
        cursor.execute('''
            UPDATE user_prefs 
            SET theme_prefs = ?, sentiment_target = ?, style_prefs = ?, updated_at = ?
            WHERE id = 1
        ''', (json.dumps(final_theme), final_sentiment, json.dumps(final_style), datetime.now()))
        conn.commit()
    
    conn.close()
