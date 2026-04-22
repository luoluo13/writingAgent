from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import database
import generation
import convergence
import feature_extractor
import preference
import json
import summarizer
from database import get_db_connection

app = FastAPI()

# 初始化数据库
database.init_db()

# 数据模型
class IdentityUpdate(BaseModel):
    role_name: str
    world_view: str
    style_keywords: str
    system_prompt: Optional[str] = ""

class GenerateRequest(BaseModel):
    mode: str
    user_input: str
    instruction: Optional[str] = ""
    use_react: Optional[bool] = False

class RateRequest(BaseModel):
    chapter_id: Optional[int] = None
    score: int
    prompt_template: str
    temperature: float

class SaveChapterRequest(BaseModel):
    novel_id: int
    title: str
    content: str

class UpdateNovelRequest(BaseModel):
    title: Optional[str] = None
    status: Optional[str] = None

class UpdateChapterRequest(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    chapter_num: Optional[int] = None

class ReorderChaptersRequest(BaseModel):
    chapter_ids: list[int]  # 按新顺序排列的 ID 列表

# API 路由
@app.get("/api/identity")
def get_identity():
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM identity WHERE id = 1").fetchone()
    conn.close()
    return dict(row)

@app.post("/api/identity")
def update_identity(data: IdentityUpdate):
    conn = get_db_connection()
    conn.execute('''
        UPDATE identity SET role_name = ?, world_view = ?, style_keywords = ?, system_prompt = ? WHERE id = 1
    ''', (data.role_name, data.world_view, data.style_keywords, data.system_prompt))
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.post("/api/generate")
def generate_novel(req: GenerateRequest):
    result = generation.generate_content(req.mode, req.user_input, req.instruction, req.use_react)
    if "error" in result:
        raise HTTPException(status_code=500, detail=result["error"])
    return result

@app.post("/api/rate")
def rate_generation(req: RateRequest):
    conn = get_db_connection()
    # 记录评分
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO scores (chapter_id, prompt_template, temperature, score)
        VALUES (?, ?, ?, ?)
    ''', (req.chapter_id, req.prompt_template, req.temperature, req.score))
    
    # 更新高分模板
    if req.score >= 4:
        cursor.execute('''
            INSERT INTO high_score_templates (template, avg_score, use_count, last_used)
            VALUES (?, ?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(template) DO UPDATE SET
                avg_score = (avg_score * use_count + EXCLUDED.avg_score) / (use_count + 1),
                use_count = use_count + 1,
                last_used = CURRENT_TIMESTAMP
        ''', (req.prompt_template, float(req.score)))
    
    conn.commit()
    template_id = cursor.lastrowid
    conn.close()
    
    # 更新收敛状态
    convergence.update_convergence(req.score, template_id)
    return {"status": "success"}

def process_chapter_background(chapter_id: int, content: str):
    # 1. 特征提取
    features = feature_extractor.extractor.extract(content)
    
    # 2. 生成摘要
    summary = summarizer.summarize_content(content)
    
    # 3. 更新数据库
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        UPDATE chapters SET features = ?, summary = ? WHERE id = ?
    ''', (json.dumps(features), summary, chapter_id))
    conn.commit()
    conn.close()
    
    # 4. 更新偏好
    preference.update_user_prefs()

@app.post("/api/save_chapter")
def save_chapter(req: SaveChapterRequest, background_tasks: BackgroundTasks):
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 获取当前最大章节号
    cursor.execute("SELECT MAX(chapter_num) FROM chapters WHERE novel_id = ?", (req.novel_id,))
    max_num = cursor.fetchone()[0] or 0
    
    cursor.execute('''
        INSERT INTO chapters (novel_id, chapter_num, title, content)
        VALUES (?, ?, ?, ?)
    ''', (req.novel_id, max_num + 1, req.title, req.content))
    
    chapter_id = cursor.lastrowid
    
    # 更新小说总章节数
    cursor.execute("UPDATE novels SET total_chapters = total_chapters + 1 WHERE id = ?", (req.novel_id,))
    
    conn.commit()
    conn.close()
    
    # 后台处理特征提取、摘要和偏好更新
    background_tasks.add_task(process_chapter_background, chapter_id, req.content)
    
    return {"chapter_id": chapter_id}

@app.get("/api/novels")
def list_novels():
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM novels ORDER BY created_at DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/api/novels")
def create_novel(title: str):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO novels (title) VALUES (?)", (title,))
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return {"id": new_id}

@app.put("/api/novels/{id}")
def update_novel(id: int, req: UpdateNovelRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    if req.title:
        cursor.execute("UPDATE novels SET title = ? WHERE id = ?", (req.title, id))
    if req.status:
        cursor.execute("UPDATE novels SET status = ? WHERE id = ?", (req.status, id))
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.delete("/api/novels/{id}")
def delete_novel(id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM novels WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.get("/api/novels/{id}/chapters")
def list_chapters(id: int):
    conn = get_db_connection()
    rows = conn.execute("SELECT id, chapter_num, title, features FROM chapters WHERE novel_id = ? ORDER BY chapter_num ASC", (id,)).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.get("/api/chapters/{id}")
def get_chapter(id: int):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM chapters WHERE id = ?", (id,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return dict(row)

@app.put("/api/chapters/{id}")
def update_chapter(id: int, req: UpdateChapterRequest, background_tasks: BackgroundTasks):
    conn = get_db_connection()
    cursor = conn.cursor()
    if req.title:
        cursor.execute("UPDATE chapters SET title = ? WHERE id = ?", (req.title, id))
    if req.chapter_num is not None:
        cursor.execute("UPDATE chapters SET chapter_num = ? WHERE id = ?", (req.chapter_num, id))
    if req.content:
        cursor.execute("UPDATE chapters SET content = ? WHERE id = ?", (req.content, id))
        # 后台处理特征提取、摘要和偏好更新
        background_tasks.add_task(process_chapter_background, id, req.content)
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.post("/api/chapters/{id}/summarize")
def resummarize_chapter(id: int, background_tasks: BackgroundTasks):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT content FROM chapters WHERE id = ?", (id,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    # 异步触发摘要生成
    background_tasks.add_task(process_chapter_background, id, row[0])
    return {"status": "success", "message": "Summary generation started"}

@app.post("/api/novels/{id}/reorder")
def reorder_chapters(id: int, req: ReorderChaptersRequest):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # 调试：打印接收到的数据
        print(f"Reordering novel {id} with chapter_ids: {req.chapter_ids}")
        
        # 1. 先将所有章节号改为负数，避免直接更新时的 UNIQUE 约束冲突
        for idx, chapter_id in enumerate(req.chapter_ids):
            cursor.execute("UPDATE chapters SET chapter_num = ? WHERE id = ? AND novel_id = ?", 
                           (-(idx + 1), chapter_id, id))
        
        # 2. 再将章节号改回正数
        for idx, chapter_id in enumerate(req.chapter_ids):
            cursor.execute("UPDATE chapters SET chapter_num = ? WHERE id = ? AND novel_id = ?", 
                           (idx + 1, chapter_id, id))
        
        # 显式提交
        conn.commit()
        
        # 验证是否更新成功
        cursor.execute("SELECT id, chapter_num FROM chapters WHERE novel_id = ? ORDER BY chapter_num ASC", (id,))
        updated_rows = cursor.fetchall()
        print(f"Verified order in DB: {updated_rows}")
        
        return {"status": "success"}
    except Exception as e:
        conn.rollback()
        print(f"Reorder Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.close()

@app.delete("/api/chapters/{id}")
def delete_chapter(id: int):
    conn = get_db_connection()
    cursor = conn.cursor()
    # 获取 novel_id 以便更新 total_chapters
    cursor.execute("SELECT novel_id FROM chapters WHERE id = ?", (id,))
    row = cursor.fetchone()
    if row:
        novel_id = row[0]
        cursor.execute("DELETE FROM chapters WHERE id = ?", (id,))
        cursor.execute("UPDATE novels SET total_chapters = total_chapters - 1 WHERE id = ?", (novel_id,))
    conn.commit()
    conn.close()
    return {"status": "success"}

@app.get("/api/status")
def get_status():
    conv = convergence.check_convergence()
    return {
        "convergence": dict(conv) if conv else None
    }

@app.post("/api/reset_convergence")
def reset_conv():
    convergence.reset_convergence()
    return {"status": "success"}

# 挂载静态文件
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
