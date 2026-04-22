let currentNovelId = null;
let currentChapterId = null;
let isReordering = false;

document.addEventListener('DOMContentLoaded', () => {
    loadNovels().then(() => {
        // 尝试从 localStorage 恢复上一次选中的小说和章节
        const lastNovelId = localStorage.getItem('last_novel_id');
        const lastChapterId = localStorage.getItem('last_chapter_id');
        
        if (lastNovelId) {
            currentNovelId = parseInt(lastNovelId);
            // 找到对应的列表项并激活
            const novelItems = document.querySelectorAll('.novel-sidebar .list-item');
            novelItems.forEach(item => {
                // 这里需要一种方法来匹配 ID，或者重新加载时处理
            });
            // 简单起见，如果保存了 ID，就在加载章节后尝试加载内容
            loadChapters(currentNovelId).then(() => {
                if (lastChapterId) {
                    currentChapterId = parseInt(lastChapterId);
                    loadChapterContent(currentChapterId);
                }
            });
        }
    });
    initControls();
});

function initControls() {
    // 重命名小说
    document.getElementById('btn-rename-novel').onclick = async () => {
        if (!currentNovelId) {
            alert('请先选择一部小说');
            return;
        }
        const activeItem = document.querySelector('.novel-sidebar .list-item.active');
        const oldTitle = activeItem.innerText;
        const newTitle = prompt('请输入新的小说名称:', oldTitle);
        if (newTitle && newTitle !== oldTitle) {
            await fetch(`/api/novels/${currentNovelId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title: newTitle })
            });
            loadNovels();
        }
    };

    // 启用排序模式
    document.getElementById('btn-reorder-chapters').onclick = () => {
        if (!currentNovelId) return;
        isReordering = !isReordering;
        document.getElementById('reorder-actions').style.display = isReordering ? 'block' : 'none';
        document.getElementById('btn-reorder-chapters').classList.toggle('active');
        loadChapters(currentNovelId);
    };

    // 保存排序
    document.getElementById('btn-save-reorder').onclick = async () => {
        // 关键：确保按当前 DOM 顺序获取所有章节 ID
        const items = Array.from(document.querySelectorAll('#chapter-list .list-item'));
        const chapterIds = items.map(el => parseInt(el.dataset.id));
        
        console.log('Sending reorder request for novel:', currentNovelId, 'with IDs:', chapterIds);
        
        try {
            const res = await fetch(`/api/novels/${currentNovelId}/reorder`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ chapter_ids: chapterIds })
            });
            
            if (res.ok) {
                isReordering = false;
                document.getElementById('reorder-actions').style.display = 'none';
                document.getElementById('btn-reorder-chapters').classList.remove('active');
                // 刷新列表以确认后端顺序已更改
                await loadChapters(currentNovelId);
                alert('排序已成功保存到数据库');
            } else {
                const err = await res.text();
                alert('保存失败: ' + err);
            }
        } catch (e) {
            alert('网络错误: ' + e);
        }
    };

    // 取消排序
    document.getElementById('btn-cancel-reorder').onclick = () => {
        isReordering = false;
        document.getElementById('reorder-actions').style.display = 'none';
        document.getElementById('btn-reorder-chapters').classList.remove('active');
        loadChapters(currentNovelId);
    };

    // 重新生成摘要
    document.getElementById('btn-resummarize').onclick = async () => {
        if (!currentChapterId) return;
        
        const btn = document.getElementById('btn-resummarize');
        const originalText = btn.innerText;
        btn.innerText = '正在生成...';
        btn.disabled = true;

        try {
            const res = await fetch(`/api/chapters/${currentChapterId}/summarize`, {
                method: 'POST'
            });
            if (res.ok) {
                alert('摘要生成已启动，请稍后刷新查看');
                // 轮询检查摘要是否更新
                checkSummaryUpdate(currentChapterId);
            } else {
                alert('启动失败');
            }
        } catch (e) {
            alert('错误: ' + e);
        } finally {
            btn.innerText = originalText;
            btn.disabled = false;
        }
    };

    async function checkSummaryUpdate(chapterId) {
        let attempts = 0;
        const interval = setInterval(async () => {
            attempts++;
            if (attempts > 10) {
                clearInterval(interval);
                return;
            }
            const res = await fetch(`/api/chapters/${chapterId}`);
            const data = await res.json();
            if (data.summary) {
                loadChapterContent(chapterId); // 重新加载以显示新摘要
                clearInterval(interval);
            }
        }, 3000); // 每3秒检查一次
    }

    document.getElementById('btn-delete-chapter').onclick = async () => {
        if (!currentChapterId) return;
        if (confirm('确定要删除当前章节吗？')) {
            await fetch(`/api/chapters/${currentChapterId}`, { method: 'DELETE' });
            loadChapters(currentNovelId);
            document.getElementById('reader-title').innerText = '选择一部小说开始阅读';
            document.getElementById('reader-body').innerText = '请从左侧选择小说和章节。';
            document.getElementById('edit-controls').style.display = 'none';
        }
    };

    document.getElementById('btn-delete-novel').onclick = async () => {
        if (!currentNovelId) return;
        if (confirm('确定要删除整部小说吗？')) {
            await fetch(`/api/novels/${currentNovelId}`, { method: 'DELETE' });
            loadNovels();
            document.getElementById('chapter-list').innerHTML = '';
            document.getElementById('reader-title').innerText = '选择一部小说开始阅读';
            document.getElementById('reader-body').innerText = '请从左侧选择小说和章节。';
            document.getElementById('edit-controls').style.display = 'none';
        }
    };

    document.getElementById('btn-save-edit').onclick = async () => {
        if (!currentChapterId) return;
        
        const title = document.getElementById('reader-title').innerText;
        const bodyClone = document.getElementById('reader-body').cloneNode(true);
        const summaryEl = bodyClone.querySelector('.ai-summary-box');
        if (summaryEl) summaryEl.remove();
        const content = bodyClone.innerText.trim();
        
        const btn = document.getElementById('btn-save-edit');
        const originalText = btn.innerText;
        btn.innerText = '正在保存...';
        btn.disabled = true;

        try {
            await fetch(`/api/chapters/${currentChapterId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ title, content })
            });
            // 保存成功后清除缓存
            localStorage.removeItem(`draft_chapter_${currentChapterId}`);
            localStorage.removeItem(`draft_chapter_title_${currentChapterId}`);
            alert('保存成功');
            // 刷新章节列表以更新标题
            loadChapters(currentNovelId);
        } catch (e) {
            alert('保存失败: ' + e);
        } finally {
            btn.innerText = originalText;
            btn.disabled = false;
        }
    };
}

async function loadNovels() {
    const res = await fetch('/api/novels');
    const novels = await res.json();
    const list = document.getElementById('novel-list');
    list.innerHTML = '';
    novels.forEach(n => {
        const div = document.createElement('div');
        div.className = 'list-item';
        if (currentNovelId && n.id === currentNovelId) div.classList.add('active');
        div.innerText = n.title;
        div.onclick = () => {
            currentNovelId = n.id;
            localStorage.setItem('last_novel_id', n.id);
            currentChapterId = null;
            localStorage.removeItem('last_chapter_id');
            document.querySelectorAll('.novel-sidebar .list-item').forEach(el => el.classList.remove('active'));
            div.classList.add('active');
            loadChapters(n.id);
            document.getElementById('edit-controls').style.display = 'block';
        };
        list.appendChild(div);
    });
}

async function loadChapters(novelId) {
    const res = await fetch(`/api/novels/${novelId}/chapters`);
    const chapters = await res.json();
    const list = document.getElementById('chapter-list');
    list.innerHTML = '';
    chapters.forEach((c, index) => {
        const div = document.createElement('div');
        div.className = 'list-item';
        if (currentChapterId && c.id === currentChapterId) div.classList.add('active');
        div.dataset.id = c.id;
        div.dataset.index = index;
        // 移除“第x章”前缀，仅显示标题
        div.innerText = c.title || '无标题';
        
        if (isReordering) {
            div.draggable = true;
            div.style.cursor = 'move';
            
            div.ondragstart = (e) => {
                e.dataTransfer.setData('text/plain', index);
                div.classList.add('dragging');
            };
            
            div.ondragend = () => {
                div.classList.remove('dragging');
            };
            
            div.ondragover = (e) => {
                e.preventDefault();
                const draggingItem = document.querySelector('.dragging');
                if (draggingItem !== div) {
                    const rect = div.getBoundingClientRect();
                    const midpoint = (rect.top + rect.bottom) / 2;
                    if (e.clientY < midpoint) {
                        list.insertBefore(draggingItem, div);
                    } else {
                        list.insertBefore(draggingItem, div.nextElementSibling);
                    }
                }
            };
        } else {
            div.onclick = () => {
                currentChapterId = c.id;
                localStorage.setItem('last_chapter_id', c.id);
                document.querySelectorAll('.chapter-sidebar .list-item').forEach(el => el.classList.remove('active'));
                div.classList.add('active');
                loadChapterContent(c.id);
            };
        }
        list.appendChild(div);
    });
}

async function loadChapterContent(chapterId) {
    const res = await fetch(`/api/chapters/${chapterId}`);
    const data = await res.json();
    
    // 检查是否有缓存
    const draftContent = localStorage.getItem(`draft_chapter_${chapterId}`);
    const draftTitle = localStorage.getItem(`draft_chapter_title_${chapterId}`);
    
    const displayContent = draftContent !== null ? draftContent : data.content;
    const displayTitle = draftTitle !== null ? draftTitle : (data.title || '无标题');
    
    // 阅读器标题也移除“第x章”前缀
    document.getElementById('reader-title').innerText = displayTitle;
    document.getElementById('reader-body').innerText = displayContent;
    
    // 显示摘要（如果有）
    if (data.summary) {
        const summaryDiv = document.createElement('div');
        summaryDiv.className = 'ai-summary-box';
        summaryDiv.contentEditable = 'false'; // 摘要不可编辑
        summaryDiv.style.background = '#f0f7ff';
        summaryDiv.style.padding = '15px';
        summaryDiv.style.borderLeft = '4px solid #4a90e2';
        summaryDiv.style.marginBottom = '20px';
        summaryDiv.style.borderRadius = '4px';
        summaryDiv.style.fontSize = '0.9rem';
        summaryDiv.style.color = '#333';
        summaryDiv.innerHTML = `<strong style="color: #4a90e2;">AI 摘要 (自动生成):</strong><br>${data.summary}`;
        document.getElementById('reader-body').prepend(summaryDiv);
    }
    
    document.getElementById('edit-controls').style.display = 'block';
    
    // 监听输入，实时保存到缓存
    document.getElementById('reader-body').oninput = () => {
        const bodyClone = document.getElementById('reader-body').cloneNode(true);
        const summaryEls = bodyClone.querySelectorAll('.ai-summary-box');
        summaryEls.forEach(el => el.remove());
        const content = bodyClone.innerText.trim();
        localStorage.setItem(`draft_chapter_${currentChapterId}`, content);
    };

    // 监听标题输入
    document.getElementById('reader-title').oninput = () => {
        const title = document.getElementById('reader-title').innerText.trim();
        localStorage.setItem(`draft_chapter_title_${currentChapterId}`, title);
    };
    
    const features = JSON.parse(data.features || '{}');
    let featHtml = '<h4>本章特征:</h4><div class="tags-container">';
    if (features.theme_prefs) {
        for (let t in features.theme_prefs) {
            const val = features.theme_prefs[t];
            if (val > 0.05) {
                featHtml += `<span class="tag">${t}: ${(val * 100).toFixed(0)}%</span>`;
            }
        }
    }
    featHtml += `<span class="tag">情感: ${data.sentiment_score?.toFixed(2) || 0}</span>`;
    featHtml += '</div>';
    document.getElementById('reader-features').innerHTML = featHtml;
}
