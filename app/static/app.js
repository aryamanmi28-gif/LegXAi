// LegXAI Dashboard JavaScript

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const loginOverlay = document.getElementById('login-overlay');
    const appContainer = document.getElementById('app-container');
    const loginForm = document.getElementById('login-form');
    const signupForm = document.getElementById('signup-form');
    const loginUsernameInput = document.getElementById('login-username');
    const loginPasswordInput = document.getElementById('login-password');
    const signupUsernameInput = document.getElementById('signup-username');
    const signupPasswordInput = document.getElementById('signup-password');
    const toggleAuthBtn = document.getElementById('toggle-auth-btn');
    const toggleAuthText = document.getElementById('toggle-auth-text');
    const loginSubtitle = document.getElementById('login-subtitle');
    const loginError = document.getElementById('login-error');
    
    const profileUsername = document.getElementById('profile-username');
    const btnLogout = document.getElementById('btn-logout');
    const btnNewChat = document.getElementById('btn-new-chat');
    const historyListContainer = document.getElementById('history-list-container');

    const statusText = document.getElementById('status-text');
    const statusIndicator = document.querySelector('.status-indicator');
    const collectionSelect = document.getElementById('collection-select');
    const fileInput = document.getElementById('file-input');
    const uploadZone = document.getElementById('upload-zone');
    const uploadStatus = document.getElementById('upload-status');
    const directoryPathInput = document.getElementById('directory-path-input');
    const btnBulkIngest = document.getElementById('btn-bulk-ingest');
    const bulkStatus = document.getElementById('bulk-status');
    const btnRefreshDocs = document.getElementById('btn-refresh-docs');
    const documentsListContainer = document.getElementById('documents-list-container');
    
    const chatContainer = document.getElementById('chat-container');
    const chatInput = document.getElementById('chat-input');
    const topKSelect = document.getElementById('top-k-select');
    const btnSend = document.getElementById('btn-send');

    // Base API URLs
    const API_HEALTH = '/health';
    const API_ASK = '/chat';
    const API_INGEST_BULK = '/ingest';
    const API_UPLOAD = '/api/v1/ingest/upload';
    const API_DOCUMENTS = '/api/v1/ingest/documents';

    // Application State Variables
    let currentUser = null;
    let sessions = [];
    let currentSessionId = null;
    let isRegisterView = false;

    // Command input history state
    let historyIndex = -1;
    let inputDraft = '';

    // ==========================================
    // 1. Authentication Logic
    // ==========================================
    
    function initAuth() {
        // Load initial users if not present
        if (!localStorage.getItem('legxai_users')) {
            localStorage.setItem('legxai_users', JSON.stringify({
                'admin': 'admin123',
                'analyst': 'analyst123'
            }));
        }

        currentUser = localStorage.getItem('legxai_current_user');
        if (currentUser) {
            showWorkspace();
        } else {
            showLogin();
        }
    }

    function showLogin() {
        loginOverlay.style.display = 'flex';
        appContainer.style.display = 'none';
        loginError.style.display = 'none';
    }

    function showWorkspace() {
        loginOverlay.style.display = 'none';
        appContainer.style.display = 'grid';
        profileUsername.textContent = currentUser;
        
        // Initialize workspace features
        checkHealth();
        fetchDocuments();
        loadSessions();
    }

    toggleAuthBtn.addEventListener('click', () => {
        isRegisterView = !isRegisterView;
        loginError.style.display = 'none';
        if (isRegisterView) {
            loginForm.style.display = 'none';
            signupForm.style.display = 'block';
            loginSubtitle.textContent = 'Create your legal analyst credentials';
            toggleAuthText.innerHTML = 'Already have an account? <span id="toggle-auth-btn">Sign In</span>';
        } else {
            loginForm.style.display = 'block';
            signupForm.style.display = 'none';
            loginSubtitle.textContent = 'Sign in to your legal workspace';
            toggleAuthText.innerHTML = 'New to LegXAI? <span id="toggle-auth-btn">Create an account</span>';
        }
        // Rebind dynamically replaced toggle button click
        document.getElementById('toggle-auth-btn').addEventListener('click', arguments.callee);
    });

    loginForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const username = loginUsernameInput.value.trim();
        const password = loginPasswordInput.value.trim();
        const users = JSON.parse(localStorage.getItem('legxai_users') || '{}');

        if (users[username] && users[username] === password) {
            currentUser = username;
            localStorage.setItem('legxai_current_user', username);
            loginUsernameInput.value = '';
            loginPasswordInput.value = '';
            showWorkspace();
        } else {
            showAuthError('Invalid username or password.');
        }
    });

    signupForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const username = signupUsernameInput.value.trim();
        const password = signupPasswordInput.value.trim();
        const users = JSON.parse(localStorage.getItem('legxai_users') || '{}');

        if (users[username]) {
            showAuthError('Username already exists.');
        } else {
            users[username] = password;
            localStorage.setItem('legxai_users', JSON.stringify(users));
            currentUser = username;
            localStorage.setItem('legxai_current_user', username);
            signupUsernameInput.value = '';
            signupPasswordInput.value = '';
            showWorkspace();
        }
    });

    btnLogout.addEventListener('click', async () => {
        const confirmed = await showCustomConfirm(
            'Sign Out',
            'Are you sure you want to sign out of your legal workspace?'
        );
        if (confirmed) {
            currentUser = null;
            localStorage.removeItem('legxai_current_user');
            currentSessionId = null;
            showLogin();
        }
    });

    function showAuthError(message) {
        loginError.className = 'status-message error';
        loginError.textContent = message;
        loginError.style.display = 'block';
    }

    // ==========================================
    // 2. Connection Health Check & Document List
    // ==========================================

    async function checkHealth() {
        try {
            const response = await fetch(API_HEALTH);
            if (response.ok) {
                const data = await response.json();
                statusIndicator.className = 'status-indicator healthy';
                statusText.textContent = `Connected (${data.version || 'v1.0.0'})`;
            } else {
                throw new Error('Healthy route returned non-200');
            }
        } catch (error) {
            statusIndicator.className = 'status-indicator error';
            statusText.textContent = 'Server Offline';
        }
    }

    async function fetchDocuments() {
        documentsListContainer.innerHTML = '<div class="loading-spinner-small"></div>';
        try {
            const response = await fetch(API_DOCUMENTS);
            if (!response.ok) throw new Error('Failed to load documents');
            
            const documents = await response.json();
            renderDocuments(documents);
        } catch (error) {
            documentsListContainer.innerHTML = `
                <p class="empty-list-text" style="color: var(--error);">
                    <i class="fa-solid fa-triangle-exclamation"></i> Error loading files
                </p>`;
            console.error('Error fetching documents:', error);
        }
    }

    function renderDocuments(documents) {
        if (!documents || documents.length === 0) {
            documentsListContainer.innerHTML = '<p class="empty-list-text">No documents indexed yet.</p>';
            return;
        }

        documentsListContainer.innerHTML = '';
        documents.forEach(docName => {
            const docItem = document.createElement('div');
            docItem.className = 'doc-item';
            
            const ext = docName.split('.').pop().toLowerCase();
            let fileIcon = 'fa-file-lines';
            if (ext === 'pdf') fileIcon = 'fa-file-pdf';
            if (ext === 'md') fileIcon = 'fa-file-code';

            docItem.innerHTML = `
                <div class="doc-info" title="${docName}">
                    <i class="fa-solid ${fileIcon} doc-icon"></i>
                    <span class="doc-name">${docName}</span>
                </div>
                <button class="doc-delete-btn" data-filename="${encodeURIComponent(docName)}" title="Delete document">
                    <i class="fa-solid fa-trash-can"></i>
                </button>
            `;

            // Delete Event Listener
            const deleteBtn = docItem.querySelector('.doc-delete-btn');
            deleteBtn.addEventListener('click', async (e) => {
                e.stopPropagation();
                const confirmed = await showCustomConfirm(
                    'Delete Document',
                    `Are you sure you want to delete and un-index "${docName}"? This action cannot be undone.`,
                    true
                );
                if (confirmed) {
                    await deleteDocument(docName);
                }
            });

            documentsListContainer.appendChild(docItem);
        });
    }

    async function deleteDocument(filename) {
        try {
            const response = await fetch(`${API_DOCUMENTS}/${encodeURIComponent(filename)}`, {
                method: 'DELETE'
            });
            if (!response.ok) throw new Error('Deletion failed');
            
            showUploadStatus(`Deleted "${filename}" successfully`, 'success');
            await fetchDocuments();
        } catch (error) {
            showUploadStatus(`Failed to delete "${filename}"`, 'error');
            console.error('Error deleting document:', error);
        }
    }

    btnRefreshDocs.addEventListener('click', fetchDocuments);

    // ==========================================
    // 3. Document File Uploads & Ingestion
    // ==========================================

    uploadZone.addEventListener('click', () => fileInput.click());

    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('dragover');
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('dragover');
    });

    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('dragover');
        const files = e.dataTransfer.files;
        if (files.length > 0) {
            handleFileUpload(files[0]);
        }
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFileUpload(e.target.files[0]);
        }
    });

    async function handleFileUpload(file) {
        const allowedExtensions = ['pdf', 'txt', 'md'];
        const fileExt = file.name.split('.').pop().toLowerCase();
        
        if (!allowedExtensions.includes(fileExt)) {
            showUploadStatus('Unsupported file type. Only PDF, TXT, and MD are supported.', 'error');
            return;
        }

        showUploadStatus(`Ingesting "${file.name}"...`, 'info');

        const formData = new FormData();
        formData.append('file', file);

        try {
            const response = await fetch(API_UPLOAD, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || 'Ingestion failed');
            }

            const data = await response.json();
            showUploadStatus(`Successfully indexed "${data.filename}" (${data.chunks_count} chunks)`, 'success');
            await fetchDocuments();
        } catch (error) {
            showUploadStatus(`Error: ${error.message}`, 'error');
            console.error('File upload error:', error);
        }
    }

    function showUploadStatus(message, type) {
        uploadStatus.className = `status-message ${type}`;
        uploadStatus.textContent = message;
        setTimeout(() => {
            uploadStatus.style.display = 'none';
        }, 8000);
    }

    btnBulkIngest.addEventListener('click', async () => {
        const directoryPath = directoryPathInput.value.trim();
        if (!directoryPath) {
            showBulkStatus('Please enter a valid directory path', 'error');
            return;
        }

        btnBulkIngest.disabled = true;
        const spinner = btnBulkIngest.querySelector('.btn-spinner');
        if (spinner) spinner.style.display = 'inline-block';
        showBulkStatus('Running ingestion pipeline on directory... this may take some time.', 'info');

        const payload = {
            directory_path: directoryPath,
            collection_name: collectionSelect.value.trim() || 'legal_documents'
        };

        try {
            const response = await fetch(API_INGEST_BULK, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || 'Bulk ingestion failed');
            }

            const data = await response.json();
            showBulkStatus(
                `Pipeline finished! Found: ${data.pdfs_found}, Loaded: ${data.pdfs_loaded}, Chunks: ${data.chunks_generated}, Vectors Stored: ${data.vectors_stored}`, 
                'success'
            );
            await fetchDocuments();
        } catch (error) {
            showBulkStatus(`Pipeline Failed: ${error.message}`, 'error');
            console.error('Bulk ingestion error:', error);
        } finally {
            btnBulkIngest.disabled = false;
            if (spinner) spinner.style.display = 'none';
        }
    });

    function showBulkStatus(message, type) {
        bulkStatus.className = `status-message ${type}`;
        bulkStatus.textContent = message;
    }

    // ==========================================
    // 4. Chat History & Session Management
    // ==========================================

    function loadSessions() {
        const key = `legxai_chat_sessions_${currentUser}`;
        sessions = JSON.parse(localStorage.getItem(key) || '[]');
        
        renderHistoryList();
        
        if (sessions.length > 0) {
            // Load the most recent session
            loadSession(sessions[0].id);
        } else {
            // Start fresh
            createNewChat();
        }
    }

    function saveSessions() {
        const key = `legxai_chat_sessions_${currentUser}`;
        localStorage.setItem(key, JSON.stringify(sessions));
        renderHistoryList();
    }

    function renderHistoryList() {
        if (sessions.length === 0) {
            historyListContainer.innerHTML = '<p class="empty-list-text">No recent chats.</p>';
            return;
        }

        historyListContainer.innerHTML = '';
        sessions.forEach(sess => {
            const historyItem = document.createElement('div');
            historyItem.className = `history-item ${sess.id === currentSessionId ? 'active' : ''}`;
            
            historyItem.innerHTML = `
                <div class="history-info">
                    <i class="fa-solid fa-message history-icon"></i>
                    <span class="history-title">${escapeHtml(sess.title)}</span>
                </div>
                <button class="history-delete-btn" title="Delete conversation">
                    <i class="fa-solid fa-trash-can"></i>
                </button>
            `;

            // Switch to chat session
            historyItem.addEventListener('click', () => {
                loadSession(sess.id);
            });

            // Delete chat session
            const delBtn = historyItem.querySelector('.history-delete-btn');
            delBtn.addEventListener('click', async (e) => {
                e.stopPropagation();
                const confirmed = await showCustomConfirm(
                    'Delete Conversation',
                    `Are you sure you want to delete the conversation "${sess.title}"?`,
                    true
                );
                if (confirmed) {
                    deleteSession(sess.id);
                }
            });

            historyListContainer.appendChild(historyItem);
        });
    }

    function createNewChat() {
        currentSessionId = 'session-' + Date.now();
        const newSession = {
            id: currentSessionId,
            title: 'New Workspace Chat',
            messages: []
        };
        sessions.unshift(newSession);
        saveSessions();
        renderActiveChat();
    }

    function loadSession(sessionId) {
        currentSessionId = sessionId;
        renderHistoryList();
        renderActiveChat();
    }

    function deleteSession(sessionId) {
        sessions = sessions.filter(s => s.id !== sessionId);
        saveSessions();
        if (currentSessionId === sessionId) {
            if (sessions.length > 0) {
                loadSession(sessions[0].id);
            } else {
                createNewChat();
            }
        }
    }

    btnNewChat.addEventListener('click', createNewChat);

    function renderActiveChat() {
        chatContainer.innerHTML = '';
        const activeSess = sessions.find(s => s.id === currentSessionId);
        
        if (!activeSess || activeSess.messages.length === 0) {
            // Render default Welcome Card
            chatContainer.innerHTML = `
                <div class="chat-message assistant-message welcome-card">
                    <div class="message-avatar">
                        <i class="fa-solid fa-scale-balanced"></i>
                    </div>
                    <div class="message-content">
                        <h3>Welcome to LegXAI Workspace</h3>
                        <p>I am your verified legal analyst. Every statement I provide is grounded in the documents stored inside your local vector database.</p>
                        
                        <div class="suggestions-label">Try asking:</div>
                        <div class="suggestions-grid">
                            <div class="suggestion-chip" onclick="useSuggestion('What are the key terms in the contract termination section?')">
                                <i class="fa-solid fa-circle-info"></i> <span>"What are the contract termination terms?"</span>
                            </div>
                            <div class="suggestion-chip" onclick="useSuggestion('Summarize the primary responsibilities and payment terms.')">
                                <i class="fa-solid fa-circle-info"></i> <span>"Summarize payment terms"</span>
                            </div>
                            <div class="suggestion-chip" onclick="useSuggestion('List the parties involved in the agreement.')">
                                <i class="fa-solid fa-circle-info"></i> <span>"Who are the parties involved?"</span>
                            </div>
                        </div>
                    </div>
                </div>
            `;
            return;
        }

        // Render existing messages
        activeSess.messages.forEach(msg => {
            if (msg.sender === 'user') {
                appendMessageToDOM('user', msg.text);
            } else {
                appendAnswerToDOM(msg.text, msg.sources, msg.follow_ups || []);
            }
        });
        scrollChatToBottom();
    }

    // ==========================================
    // 5. Conversational QA Chat
    // ==========================================

    chatInput.addEventListener('input', () => {
        chatInput.style.height = 'auto';
        chatInput.style.height = (chatInput.scrollHeight) + 'px';
    });

    chatInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendQuestion();
        } else if (e.key === 'ArrowUp') {
            const activeSess = sessions.find(s => s.id === currentSessionId);
            if (activeSess) {
                const userQueries = activeSess.messages
                    .filter(msg => msg.sender === 'user')
                    .map(msg => msg.text);
                
                if (userQueries.length > 0) {
                    if (historyIndex === -1 || historyIndex === userQueries.length) {
                        inputDraft = chatInput.value;
                        historyIndex = userQueries.length;
                    }
                    
                    if (historyIndex > 0) {
                        e.preventDefault();
                        historyIndex--;
                        chatInput.value = userQueries[historyIndex];
                        chatInput.dispatchEvent(new Event('input'));
                    }
                }
            }
        } else if (e.key === 'ArrowDown') {
            const activeSess = sessions.find(s => s.id === currentSessionId);
            if (activeSess) {
                const userQueries = activeSess.messages
                    .filter(msg => msg.sender === 'user')
                    .map(msg => msg.text);
                
                if (userQueries.length > 0 && historyIndex !== -1) {
                    if (historyIndex < userQueries.length - 1) {
                        e.preventDefault();
                        historyIndex++;
                        chatInput.value = userQueries[historyIndex];
                        chatInput.dispatchEvent(new Event('input'));
                    } else if (historyIndex === userQueries.length - 1) {
                        e.preventDefault();
                        historyIndex = userQueries.length;
                        chatInput.value = inputDraft;
                        chatInput.dispatchEvent(new Event('input'));
                    }
                }
            }
        }
    });

    btnSend.addEventListener('click', sendQuestion);

    window.useSuggestion = function(text) {
        chatInput.value = text;
        chatInput.dispatchEvent(new Event('input'));
        sendQuestion();
    };

    async function sendQuestion() {
        const question = chatInput.value.trim();
        if (!question) return;

        chatInput.value = '';
        chatInput.style.height = 'auto';
        historyIndex = -1;
        inputDraft = '';

        // Retrieve past message context (Phase 4: Memory)
        const activeSess = sessions.find(s => s.id === currentSessionId);
        const history = activeSess ? activeSess.messages.map(m => ({
            role: m.sender === 'user' ? 'user' : 'assistant',
            content: m.text
        })) : [];
        const topK = parseInt(topKSelect.value) || 5;

        // Add user message to state & UI
        appendMessageToState('user', question);
        renderActiveChat();

        // Add visual loader
        const loaderId = appendAssistantLoader();
        scrollChatToBottom();

        const collectionName = collectionSelect.value.trim() || 'legal_documents';

        try {
            const response = await fetch(API_ASK, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    question: question,
                    collection_name: collectionName,
                    history: history,
                    top_k: topK
                })
            });

            if (!response.ok) {
                const errData = await response.json();
                throw new Error(errData.detail || 'Failed to get answer');
            }

            const data = await response.json();
            
            // Remove loader and append actual message
            removeLoader(loaderId);
            appendMessageToState('assistant', data.answer, data.sources || [], data.follow_ups || []);
            renderActiveChat();

        } catch (error) {
            removeLoader(loaderId);
            const errorMsg = `Error: ${error.message}. Please check if database contains documents and LLM keys are configured.`;
            appendMessageToState('assistant', errorMsg);
            renderActiveChat();
            console.error('Chat error:', error);
        }
    }

    function appendMessageToState(sender, text, sources = [], follow_ups = []) {
        const activeSess = sessions.find(s => s.id === currentSessionId);
        if (activeSess) {
            activeSess.messages.push({ sender, text, sources, follow_ups });
            
            // Generate title from first user query if it is default
            if (activeSess.title === 'New Workspace Chat' && sender === 'user') {
                const limit = 24;
                activeSess.title = text.length > limit ? text.substring(0, limit) + '...' : text;
            }
            saveSessions();
        }
    }

    function appendMessageToDOM(sender, text) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `chat-message ${sender}-message`;
        
        const avatarIcon = sender === 'user' ? 'fa-user' : 'fa-scale-balanced';

        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid ${avatarIcon}"></i>
            </div>
            <div class="message-content">
                <p>${formatMarkdown(text)}</p>
            </div>
        `;
        
        chatContainer.appendChild(messageDiv);
    }

    function appendAssistantLoader() {
        const loaderId = 'loader-' + Date.now();
        const messageDiv = document.createElement('div');
        messageDiv.className = 'chat-message assistant-message';
        messageDiv.id = loaderId;

        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid fa-scale-balanced"></i>
            </div>
            <div class="message-content">
                <div class="typing-indicator">
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                    <div class="typing-dot"></div>
                </div>
            </div>
        `;
        
        chatContainer.appendChild(messageDiv);
        return loaderId;
    }

    function removeLoader(loaderId) {
        const loader = document.getElementById(loaderId);
        if (loader) loader.remove();
    }

    function appendAnswerToDOM(answerText, sources, followUps = []) {
        const messageDiv = document.createElement('div');
        messageDiv.className = 'chat-message assistant-message';

        let htmlContent = `<p>${formatMarkdown(answerText)}</p>`;

        // Process follow-up questions (Phase 10: Client Rerouting)
        if (followUps && followUps.length > 0) {
            let followUpsHTML = `<div class="followups-container">
                <div class="followups-list">`;
            followUps.forEach(q => {
                followUpsHTML += `
                    <div class="followup-chip" onclick="useSuggestion('${q.replace(/'/g, "\\'")}')">
                        <i class="fa-solid fa-circle-question"></i> <span>${escapeHtml(q)}</span>
                    </div>
                `;
            });
            followUpsHTML += `</div></div>`;
            htmlContent += followUpsHTML;
        }

        if (sources && sources.length > 0) {
            let sourcesHTML = `<div class="sources-container">
                <div class="sources-title"><i class="fa-solid fa-scroll"></i> Referenced Sources (${sources.length})</div>
                <div class="sources-list">`;
            
            sources.forEach((source, index) => {
                const metadata = source.metadata || {};
                const sourceName = metadata.filename || metadata.source || 'Unknown Source';
                const pageNum = metadata.page_number !== undefined ? metadata.page_number : (metadata.page !== undefined ? metadata.page : 'N/A');
                const contentText = source.content || 'No text segment extracted.';
                const score = source.score !== undefined ? ` (score: ${source.score.toFixed(3)})` : '';
                
                const badgeId = `src-badge-${Date.now()}-${index}`;
                
                sourcesHTML += `
                    <div class="source-wrapper">
                        <div class="source-badge" id="${badgeId}">
                            <span><i class="fa-solid fa-quote-left"></i> [${index + 1}] ${sourceName} (Page ${pageNum})${score}</span>
                        </div>
                        <div class="source-popover">
                            <strong>Source Chunk Segment:</strong><br>
                            ${escapeHtml(contentText)}
                        </div>
                    </div>
                `;
            });
            
            sourcesHTML += `</div></div>`;
            htmlContent += sourcesHTML;
        }

        messageDiv.innerHTML = `
            <div class="message-avatar">
                <i class="fa-solid fa-scale-balanced"></i>
            </div>
            <div class="message-content">
                ${htmlContent}
            </div>
        `;

        chatContainer.appendChild(messageDiv);

        if (sources && sources.length > 0) {
            sources.forEach((_, index) => {
                const badge = messageDiv.querySelector(`.sources-list .source-wrapper:nth-child(${index + 1}) .source-badge`);
                if (badge) {
                    badge.addEventListener('click', (e) => {
                        badge.classList.toggle('active');
                        e.stopPropagation();
                    });
                }
            });
        }
    }

    function scrollChatToBottom() {
        chatContainer.scrollTop = chatContainer.scrollHeight;
    }

    // Helper text formatting utilities
    function formatMarkdown(text) {
        if (!text) return '';
        let formatted = text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;");

        formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        formatted = formatted.replace(/^\s*[-*]\s+(.*)$/gm, '<li>$1</li>');
        formatted = formatted.replace(/(<li>.*<\/li>)/gs, '<ul>$1</ul>');
        formatted = formatted.replace(/\n\n/g, '</p><p>');
        formatted = formatted.replace(/\n/g, '<br>');

        return formatted;
    }

    function escapeHtml(text) {
        if (!text) return '';
        return text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    function showCustomConfirm(title, message, isDangerous = false) {
        return new Promise((resolve) => {
            const modal = document.getElementById('confirm-modal');
            const titleEl = document.getElementById('confirm-modal-title');
            const messageEl = document.getElementById('confirm-modal-message');
            const iconEl = modal.querySelector('.confirm-modal-icon i');

            // Clone buttons to strip all previous event listeners
            const oldConfirm = document.getElementById('confirm-modal-btn-confirm');
            const oldCancel = document.getElementById('confirm-modal-btn-cancel');
            const btnConfirm = oldConfirm.cloneNode(true);
            const btnCancel = oldCancel.cloneNode(true);
            oldConfirm.parentNode.replaceChild(btnConfirm, oldConfirm);
            oldCancel.parentNode.replaceChild(btnCancel, oldCancel);

            titleEl.textContent = title;
            messageEl.textContent = message;

            if (isDangerous) {
                btnConfirm.className = 'btn btn-danger';
                iconEl.className = 'fa-solid fa-triangle-exclamation';
                iconEl.style.color = 'var(--error)';
            } else {
                btnConfirm.className = 'btn btn-primary';
                iconEl.className = 'fa-solid fa-circle-question';
                iconEl.style.color = 'var(--accent-gold)';
            }

            modal.style.display = 'flex';

            btnConfirm.addEventListener('click', () => {
                modal.style.display = 'none';
                resolve(true);
            });

            btnCancel.addEventListener('click', () => {
                modal.style.display = 'none';
                resolve(false);
            });
        });
    }

    // Start Authentication Check
    initAuth();
});
