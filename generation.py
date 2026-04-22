import json
import os
import requests
from database import get_db_connection
from redis_cache import cache
from convergence import check_convergence

def load_api_config():
    with open('api.json', 'r') as f:
        return json.load(f)

def build_prompt(mode, user_input, identity, prefs, convergence, instruction="", use_react=False):
    system_prompt = identity['system_prompt'] if identity and identity['system_prompt'] else ''
    if not system_prompt:
        system_prompt = "你是一个小说创作助手。"
    
    system_prompt += f"\n角色设定：{identity['role_name'] if identity else ''}。世界观：{identity['world_view'] if identity else ''}。风格关键词：{identity['style_keywords'] if identity else ''}。\n"
    
    if prefs:
        theme_prefs = json.loads(prefs['theme_prefs']) if prefs['theme_prefs'] else {}
        style_prefs = json.loads(prefs['style_prefs']) if prefs['style_prefs'] else {}
        system_prompt += f"用户偏好：主题倾向 {theme_prefs}，风格倾向 {style_prefs}。\n"

    system_prompt += "\n你拥有访问小说库的能力。如果用户要求你从某部小说续写，或者查询小说内容，你必须遵循以下流程：\n1. **思考**：分析用户提到的作品和章节，确定需要调用的工具。\n2. **行动**：调用相应的工具（如 get_novel_list, get_chapter_list, get_chapter_context）。\n3. **观察**：根据工具返回的结果，决定是继续查询还是开始创作。\n4. **输出**：在完全理解上下文后，给出最终的创作或回复。\n\n不要在没有查阅内容的情况下凭空捏造已知小说的情节。"

    if mode == "free":
        system_prompt += "当前为自由创作模式：请发挥想象力，注重剧情推演和意外转折，保持较高的随机性。"
        temp = 1.1
    else:
        system_prompt += f"当前为定向创作模式：请严格遵循用户指令。指令：{instruction}"
        temp = 0.9
        if convergence and convergence['locked_temperature']:
            temp = convergence['locked_temperature']
            system_prompt += "\n系统已进入收敛状态，将采用更稳定的写作风格。"
        
        if use_react:
            system_prompt += "\n你需要按照 思考(Thought) -> 行动(Action) -> 观察(Observation) 的方式逐步完成指令，最后输出最终章节内容。"

    return system_prompt, temp

def get_novel_list():
    conn = get_db_connection()
    rows = conn.execute("SELECT id, title, total_chapters, status FROM novels").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_chapter_list(novel_id: int):
    conn = get_db_connection()
    rows = conn.execute("SELECT id, chapter_num, title FROM chapters WHERE novel_id = ? ORDER BY chapter_num ASC", (novel_id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_chapter_context(chapter_id: int):
    conn = get_db_connection()
    row = conn.execute("SELECT title, content, summary FROM chapters WHERE id = ?", (chapter_id,)).fetchone()
    conn.close()
    if row:
        return dict(row)
    return {"error": "Chapter not found"}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_novel_list",
            "description": "获取小说库中所有小说的列表，包括ID和标题。",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_chapter_list",
            "description": "获取指定小说的章节列表。",
            "parameters": {
                "type": "object",
                "properties": {
                    "novel_id": {"type": "integer", "description": "小说的ID"}
                },
                "required": ["novel_id"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "get_chapter_context",
            "description": "获取指定章节的详细内容和摘要，用于理解上下文。",
            "parameters": {
                "type": "object",
                "properties": {
                    "chapter_id": {"type": "integer", "description": "章节的ID"}
                },
                "required": ["chapter_id"]
            }
        }
    }
]

def generate_content(mode, user_input, instruction="", use_react=False):
    # 1. 检查缓存
    cache_key = cache.get_key(mode, user_input, f"{instruction}:{use_react}")
    cached = cache.get(cache_key)
    if cached:
        return json.loads(cached)

    # 2. 获取上下文
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM identity WHERE id = 1")
    identity = cursor.fetchone()
    cursor.execute("SELECT * FROM user_prefs WHERE id = 1")
    prefs = cursor.fetchone()
    convergence = check_convergence()
    conn.close()

    # 3. 构建 Prompt
    system_msg, temperature = build_prompt(mode, user_input, identity, prefs, convergence, instruction, use_react)
    
    # 4. 调用 API
    config = load_api_config()
    headers = {
        "Authorization": f"Bearer {config['api_key']}",
        "Content-Type": "application/json"
    }
    
    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": user_input}
    ]
    
    payload = {
        "model": "deepseek-chat",
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 1500 if use_react else 800,
        "tools": TOOLS,
        "tool_choice": "auto"
    }

    try:
        response = requests.post(f"{config['base_url']}/chat/completions", headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        # 处理 Tool Calls
        message = result['choices'][0]['message']
        while message.get('tool_calls'):
            messages.append(message)
            for tool_call in message['tool_calls']:
                func_name = tool_call['function']['name']
                args = json.loads(tool_call['function']['arguments'])
                
                if func_name == "get_novel_list":
                    tool_result = get_novel_list()
                elif func_name == "get_chapter_list":
                    tool_result = get_chapter_list(args.get('novel_id'))
                elif func_name == "get_chapter_context":
                    tool_result = get_chapter_context(args.get('chapter_id'))
                else:
                    tool_result = {"error": "Unknown function"}
                
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call['id'],
                    "name": func_name,
                    "content": json.dumps(tool_result)
                })
            
            # 再次调用 API 获取最终回答或下一步 Action
            payload['messages'] = messages
            # 注意：不要移除 tools，直到没有 tool_calls 为止
            
            response = requests.post(f"{config['base_url']}/chat/completions", headers=headers, json=payload, timeout=60)
            response.raise_for_status()
            result = response.json()
            message = result['choices'][0]['message']
        
        content = message['content']
        
        data = {
            "content": content,
            "prompt_template": system_msg,
            "temperature": temperature
        }
        
        # 5. 存入缓存
        cache.set(cache_key, json.dumps(data))
        return data
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return {"error": f"{type(e).__name__}: {str(e)}"}
