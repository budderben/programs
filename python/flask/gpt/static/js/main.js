const socket = io();
const chat = document.getElementById('chat');
const usernameInput = document.getElementById('username');
const messageInput = document.getElementById('message');
const sendBtn = document.getElementById('sendBtn');
const statusIndicator = document.getElementById('status');

socket.on('connect', () => {
    statusIndicator.textContent = 'Online';
    statusIndicator.classList.remove('offline');
    statusIndicator.classList.add('online');
});

socket.on('disconnect', () => {
    statusIndicator.textContent = 'Offline';
    statusIndicator.classList.remove('online');
    statusIndicator.classList.add('offline');
});

socket.on('load_messages', (msgs) => {
    chat.innerHTML = '';
    msgs.forEach(addMessage);
    scrollToBottom();
});

socket.on('new_message', (msg) => {
    addMessage(msg);
    scrollToBottom();
});

sendBtn.addEventListener('click', sendMessage);
messageInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});

function sendMessage() {
    const username = usernameInput.value.trim() || 'Anonymous';
    const message = messageInput.value.trim();
    if (!message) return;

    socket.emit('send_message', { username, message });
    messageInput.value = '';
}

function addMessage(msg) {
    const div = document.createElement('div');
    const isMe = msg.username === (usernameInput.value.trim() || 'Anonymous');
    div.classList.add('message', isMe ? 'me' : 'other');
    div.innerHTML = `<strong>${msg.username}</strong>: ${msg.message}<br><span class="timestamp">${msg.timestamp}</span>`;
    chat.appendChild(div);
}

function scrollToBottom() {
    chat.scrollTop = chat.scrollHeight;
}
