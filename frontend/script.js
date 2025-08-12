document.addEventListener('DOMContentLoaded', function() {
    // --- Chat History Persistence ---
    let conversation = JSON.parse(localStorage.getItem('chat_history') || '[]');
    renderConversation();

    function renderConversation() {
        const convDiv = document.getElementById('conversation');
        convDiv.innerHTML = '';
        conversation.forEach(msg => addMessage(msg.text, msg.sender, msg.source, false));
        convDiv.scrollTop = convDiv.scrollHeight;
    }

    // --- Add Message with Markdown, Emoji ---
    function addMessage(text, sender, source, save = true) {
        const convDiv = document.getElementById('conversation');
        const msgDiv = document.createElement('div');
        msgDiv.className = 'message ' + sender;
        let badge = '';
        if (source === 'repo') badge = '<span class="badge source-repo">Repo</span>';
        if (source === 'ai') badge = '<span class="badge source-ai">AI</span>';
        if (source === 'user') badge = '<span class="badge source-user">User</span>';
        let bubble = `<span class="bubble">${marked.parse(text)}</span>${badge}`;
        msgDiv.innerHTML = bubble;
        convDiv.appendChild(msgDiv);
        convDiv.scrollTop = convDiv.scrollHeight;
        if (save) {
            conversation.push({ text, sender, source });
            localStorage.setItem('chat_history', JSON.stringify(conversation));
        }
    }

    // --- Welcome Message ---
    if (conversation.length === 0) {
        addMessage("Welcome! Ask me anything about your repo.", "bot", "ai");
    }

    // --- Typing Animation ---
    function showTyping() {
        addMessage('<span class="spinner-border text-primary"></span> Bot is typing...', 'bot', 'ai', false);
    }
    function removeTyping() {
        const convDiv = document.getElementById('conversation');
        const lastMsg = convDiv.lastChild;
        if (lastMsg && lastMsg.querySelector('.spinner-border')) {
            convDiv.removeChild(lastMsg);
        }
    }

    // --- Ask from repo ---
    document.getElementById('ask-ai-button').onclick = async function() {
        const question = document.getElementById('question').value.trim();
        if (!question) return;
        addMessage(question, 'user', 'user');
        document.getElementById('loading').style.display = 'inline';
        document.getElementById('feedback-container').style.display = 'none';
        document.getElementById('user-answer-form').style.display = 'none';
        document.getElementById('ai-answer-container').style.display = 'none';
        document.getElementById('current-question').value = question;

        const res = await fetch('/ask', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question })
        });
        const data = await res.json();
        document.getElementById('loading').style.display = 'none';

        let source = '';
        if (data.from_database) source = 'repo';
        else if (data.from_local) source = 'repo';
        else if (data.from_ai) source = 'ai';

        addMessage(data.answer || 'No answer found.', 'bot', source);

        // Show feedback buttons only if answer not found in repo or Q&A DB
        if (data.options && data.options.includes('provide_answer') && data.options.includes('ask_ai')) {
            document.getElementById('feedback-container').style.display = 'flex';
        }
    };

    // --- Ask AI directly ---
    document.getElementById('ask-ai-btn').onclick = async function() {
        const question = document.getElementById('current-question').value;
        if (!question) return;
        document.getElementById('ai-answer-container').style.display = 'block';
        document.getElementById('feedback-container').style.display = 'none';
        document.getElementById('ai-generated-answer').innerHTML = '<span class="spinner-border text-primary"></span> Thinking...';

        const res = await fetch('/generate-answer', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question })
        });
        const data = await res.json();
        document.getElementById('ai-generated-answer').innerHTML = marked.parse(data.answer || 'No answer found.');
        removeTyping();
        // Show save button after AI answer
        document.getElementById('ai-answer-container').style.display = 'block';
    };

    document.getElementById('question').addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            document.getElementById('ask-ai-button').click();
        }
    });

    document.getElementById('provide-answer-btn').onclick = function() {
        document.getElementById('user-answer-form').style.display = 'block';
        document.getElementById('feedback-container').style.display = 'none';
        document.getElementById('better-answer').focus();
    };

    document.getElementById('save-user-answer-btn').onclick = async function() {
        const question = document.getElementById('current-question').value;
        const answer = document.getElementById('better-answer').value.trim();
        if (!answer) return showToast('Please enter your answer.');
        const res = await fetch('/submit-feedback', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, answer, source: 'user' })
        });
        const data = await res.json();
        showToast(data.message || data.error);
        document.getElementById('user-answer-form').style.display = 'none';
        addMessage(answer, 'bot', 'user');
    };

    document.getElementById('save-ai-answer-btn').onclick = async function() {
        const question = document.getElementById('current-question').value;
        const answer = document.getElementById('ai-generated-answer').innerText;
        const res = await fetch('/submit-feedback', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, answer, source: 'ai' })
        });
        const data = await res.json();
        showToast(data.message || data.error);
        document.getElementById('ai-answer-container').style.display = 'none';
        addMessage(answer, 'bot', 'ai');
    };

    function showToast(msg) {
        const toast = document.getElementById('toast');
        const toastBody = document.getElementById('toast-body');
        toastBody.innerText = msg;
        toast.style.display = 'block';
        setTimeout(() => { toast.style.display = 'none'; }, 2000);
    }

   document.getElementById('clear-history-btn').onclick = function() {
    localStorage.removeItem('chat_history');
    conversation = [];
    renderConversation();
    showToast('Chat history cleared!');

    // Hide and reset all feedback/answer UI
    document.getElementById('feedback-container').style.display = 'none';
    document.getElementById('user-answer-form').style.display = 'none';
    document.getElementById('ai-answer-container').style.display = 'none';
    document.getElementById('better-answer').value = '';
    document.getElementById('ai-generated-answer').innerHTML = '';
    document.getElementById('current-question').value = '';
};

    document.getElementById('question').focus();
});