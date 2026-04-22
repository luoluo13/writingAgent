import json
import requests
import os

def load_api_config():
    with open('api.json', 'r') as f:
        return json.load(f)

def summarize_content(content: str) -> str:
    """
    使用 AI 对长文本进行压缩摘要。
    """
    if not content or len(content) < 500:
        return content[:200] + "..." if len(content) > 200 else content

    config = load_api_config()
    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": "application/json"
    }
    
    system_msg = "你是一个小说编辑，负责将长章节压缩成简洁的摘要（约200-300字），保留核心剧情、关键人物行动和重要伏笔，方便后续续写参考。"
    user_input = f"请对以下小说章节进行摘要压缩：\n\n{content}"
    
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_msg},
            {"role": "user", "content": user_input}
        ],
        "temperature": 0.3,
        "max_tokens": 500
    }

    try:
        response = requests.post(f"{config['base_url']}/chat/completions", headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        summary = result['choices'][0]['message']['content']
        return summary
    except Exception as e:
        print(f"Summarization error: {e}")
        return content[:300] + "..." # Fallback to simple truncation
