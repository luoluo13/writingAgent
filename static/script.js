let currentMode = 'free';
let lastGeneration = null;

document.addEventListener('DOMContentLoaded', () => {
    loadIdentity();
    loadChatHistory();
    
    // 侧边栏切换逻辑
    const sidebar = document.getElementById('sidebar');
    const btnOpenSidebar = document.getElementById('btn-open-sidebar');
    const btnToggleSidebar = document.getElementById('btn-toggle-sidebar');

    btnOpenSidebar.addEventListener('click', () => {
        sidebar.classList.remove('collapsed');
    });

    btnToggleSidebar.addEventListener('click', () => {
        sidebar.classList.add('collapsed');
    });

    document.querySelectorAll('input[name="mode"]').forEach(radio => {
        radio.addEventListener('change', (e) => {
            currentMode = e.target.value;
            document.getElementById('mode-display').innerText = currentMode === 'free' ? '自由' : '定向';
            document.getElementById('directed-instruction').style.display = currentMode === 'directed' ? 'block' : 'none';
        });
    });

    document.getElementById('btn-send').addEventListener('click', generate);
    document.getElementById('btn-save-sidebar-identity').addEventListener('click', saveIdentity);
    
    document.getElementById('btn-reset-conv').addEventListener('click', async () => {
        await fetch('/api/reset_convergence', {method: 'POST'});
        updateStatus();
        alert('已重置收敛状态');
    });

    document.getElementById('btn-clear-chat').addEventListener('click', () => {
        if (confirm('确定要清空所有对话记录吗？')) {
            localStorage.removeItem('chat_history');
            document.getElementById('chat-container').innerHTML = '';
        }
    });
});

function saveChatHistory() {
    const chatContainer = document.getElementById('chat-container');
    const messages = [];
    chatContainer.querySelectorAll('.msg').forEach(msg => {
        const role = msg.classList.contains('user') ? 'user' : 'ai';
        // 排除掉评分 UI 和加载动画，只保存纯文本内容
        const clone = msg.cloneNode(true);
        const controls = clone.querySelector('.ai-controls');
        if (controls) controls.remove();
        const loading = clone.querySelector('.loading-dots');
        if (loading) loading.remove();
        
        messages.push({
            role: role,
            content: clone.innerText.trim()
        });
    });
    localStorage.setItem('chat_history', JSON.stringify(messages));
}

function loadChatHistory() {
    const history = localStorage.getItem('chat_history');
    if (history) {
        const messages = JSON.parse(history);
        const chatContainer = document.getElementById('chat-container');
        chatContainer.innerHTML = '';
        messages.forEach(msg => {
            const div = document.createElement('div');
            div.className = `msg ${msg.role}`;
            // 简单处理换行，恢复成 HTML
            div.innerHTML = msg.content.replace(/\n/g, '<br>');
            chatContainer.appendChild(div);
            
            // 如果是 AI 消息，尝试恢复评分 UI（虽然 genData 丢失了，但我们可以重新添加基础 UI）
            // 注意：由于 genData 无法完全恢复，保存章节功能可能受限，这里仅做展示恢复
        });
        if (chatContainer.lastElementChild) {
            chatContainer.lastElementChild.scrollIntoView();
        }
    }
}

async function loadIdentity() {
    const res = await fetch('/api/identity');
    const data = await res.json();
    document.getElementById('role-name').value = data.role_name || '';
    document.getElementById('world-view').value = data.world_view || '';
    document.getElementById('style-keywords').value = data.style_keywords || '';
    document.getElementById('system-prompt').value = data.system_prompt || '';
    updateStatus();
}

async function updateStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        const convStatus = document.getElementById('conv-status');
        const resetBtn = document.getElementById('btn-reset-conv');
        
        if (data.convergence && data.convergence.locked_template_id) {
            convStatus.innerText = '已收敛 (锁定中)';
            convStatus.style.color = '#4caf50';
            resetBtn.style.display = 'inline-block';
        } else {
            convStatus.innerText = `探索中 (连续高分: ${data.convergence?.consecutive_high_scores || 0})`;
            convStatus.style.color = '#ff9800';
            resetBtn.style.display = 'none';
        }
    } catch (e) {}
}


async function saveIdentity() {
    const data = {
        role_name: document.getElementById('role-name').value,
        world_view: document.getElementById('world-view').value,
        style_keywords: document.getElementById('style-keywords').value,
        system_prompt: document.getElementById('system-prompt').value
    };
    await fetch('/api/identity', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(data)
    });
    alert('配置已保存');
}

async function generate() {
    const userInput = document.getElementById('user-input').value;
    const instruction = document.getElementById('instruction').value;
    const useReact = document.getElementById('use-react').checked;
    if (!userInput) return;

    appendMsg('user', userInput);
    saveChatHistory();
    document.getElementById('user-input').value = '';
    
    // 创建带有加载动画的 AI 消息
    const loadingMsg = appendMsg('ai', '');
    loadingMsg.innerHTML = '<div class="loading-dots"><span></span><span></span><span></span></div>';
    
    try {
        const res = await fetch('/api/generate', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                mode: currentMode,
                user_input: userInput,
                instruction: instruction,
                use_react: useReact
            })
        });
        const data = await res.json();
        
        if (!res.ok) {
            throw new Error(data.detail || '生成失败');
        }
        
        // 模拟打字效果
        loadingMsg.innerHTML = '';
        await typeEffect(loadingMsg, data.content || '');
        saveChatHistory();
        
        lastGeneration = data;
        addRatingUI(loadingMsg, data);
    } catch (e) {
        loadingMsg.innerText = '错误: ' + e.message;
    }
}

async function typeEffect(element, text) {
    const words = text.split('');
    let i = 0;
    // 如果文字太长，降低延迟或直接显示
    const delay = text.length > 500 ? 1 : 10;
    
    return new Promise(resolve => {
        function type() {
            if (i < words.length) {
                // 处理换行符
                if (words[i] === '\n') {
                    element.innerHTML += '<br>';
                } else {
                    element.innerHTML += words[i];
                }
                i++;
                element.scrollIntoView({ behavior: 'smooth', block: 'end' });
                setTimeout(type, delay);
            } else {
                resolve();
            }
        }
        type();
    });
}

function appendMsg(role, text) {
    const div = document.createElement('div');
    div.className = `msg ${role}`;
    div.innerText = text;
    document.getElementById('chat-container').appendChild(div);
    div.scrollIntoView();
    return div;
}

function addRatingUI(msgDiv, genData) {
    const ctrl = document.createElement('div');
    ctrl.className = 'ai-controls';
    ctrl.innerHTML = `
        <div class="rating-ctrl">
            <span class="star" data-v="1">★</span>
            <span class="star" data-v="2">★</span>
            <span class="star" data-v="3">★</span>
            <span class="star" data-v="4">★</span>
            <span class="star" data-v="5">★</span>
        </div>
        <button class="btn-save-chapter secondary" style="padding: 6px 12px; font-size: 0.8125rem;">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path><polyline points="17 21 17 13 7 13 7 21"></polyline><polyline points="7 3 7 8 15 8"></polyline></svg>
            保存为章节
        </button>
    `;
    msgDiv.appendChild(ctrl);

    ctrl.querySelectorAll('.star').forEach(star => {
        star.onclick = async () => {
            const score = parseInt(star.dataset.v);
            await fetch('/api/rate', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    score: score,
                    prompt_template: genData.prompt_template,
                    temperature: genData.temperature
                })
            });
            ctrl.querySelectorAll('.star').forEach(s => {
                s.classList.toggle('active', parseInt(s.dataset.v) <= score);
            });
            updateStatus();
        };
    });

    ctrl.querySelector('.btn-save-chapter').onclick = () => {
        openSaveModal(genData.content);
    };
}

let pendingContent = '';
async function openSaveModal(content) {
    pendingContent = content;
    document.getElementById('modal-save').style.display = 'flex';
    
    // 加载小说列表
    const res = await fetch('/api/novels');
    const novels = await res.json();
    const select = document.getElementById('novel-select');
    select.innerHTML = '<option value="new">-- 新建小说 --</option>';
    novels.forEach(n => {
        select.innerHTML += `<option value="${n.id}">${n.title}</option>`;
    });
}

document.getElementById('btn-close-save').onclick = () => {
    document.getElementById('modal-save').style.display = 'none';
};

document.getElementById('btn-confirm-save').onclick = async () => {
    let novelId = document.getElementById('novel-select').value;
    const newTitle = document.getElementById('new-novel-title').value;
    const chapterTitle = document.getElementById('chapter-title').value;

    if (novelId === 'new') {
        const res = await fetch(`/api/novels?title=${encodeURIComponent(newTitle)}`, {method: 'POST'});
        const data = await res.json();
        novelId = data.id;
    }

    await fetch('/api/save_chapter', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
            novel_id: parseInt(novelId),
            title: chapterTitle,
            content: pendingContent
        })
    });

    document.getElementById('modal-save').style.display = 'none';
    alert('保存成功！');
};
