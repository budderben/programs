from flask import Flask, request, send_from_directory
from flask_socketio import SocketIO, emit
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
import sqlite3
import secrets
import os
import base64

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['PROFILE_FOLDER'] = 'profiles'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt', 'doc', 'docx', 'mp4', 'mp3'}

socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=16 * 1024 * 1024)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROFILE_FOLDER'], exist_ok=True)

def init_db():
    conn = sqlite3.connect('chat.db')
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL,
                  profile_pic TEXT,
                  bio TEXT,
                  status TEXT DEFAULT 'online',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    c.execute('''CREATE TABLE IF NOT EXISTS messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  username TEXT,
                  message TEXT,
                  message_type TEXT DEFAULT 'text',
                  file_path TEXT,
                  file_name TEXT,
                  is_private INTEGER DEFAULT 0,
                  recipient_id INTEGER,
                  recipient_username TEXT,
                  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    conn.commit()
    conn.close()

init_db()

active_users = {}

def get_db():
    conn = sqlite3.connect('chat.db')
    conn.row_factory = sqlite3.Row
    return conn

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Advanced Chat App</title>
    <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }

        .container {
            width: 100%;
            max-width: 1400px;
            height: 95vh;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }

        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }

        .header-left h1 {
            font-size: 24px;
            margin-bottom: 5px;
        }

        .user-count {
            font-size: 14px;
            opacity: 0.9;
        }

        .header-right {
            display: flex;
            align-items: center;
            gap: 15px;
        }

        .profile-btn, .logout-btn {
            background: rgba(255,255,255,0.2);
            border: none;
            color: white;
            padding: 8px 16px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            transition: background 0.3s;
        }

        .profile-btn:hover, .logout-btn:hover {
            background: rgba(255,255,255,0.3);
        }

        .main-content {
            display: flex;
            flex: 1;
            overflow: hidden;
        }

        /* Sidebar - Scrollable Users List */
        .sidebar {
            width: 300px;
            background: #f8f9fa;
            border-right: 1px solid #e0e0e0;
            display: flex;
            flex-direction: column;
        }

        .sidebar-header {
            padding: 20px;
            border-bottom: 1px solid #e0e0e0;
            font-weight: bold;
            color: #667eea;
            font-size: 16px;
        }

        .users-list {
            flex: 1;
            overflow-y: auto;
            padding: 10px;
        }

        .user-item {
            padding: 12px;
            margin-bottom: 8px;
            background: white;
            border-radius: 10px;
            cursor: pointer;
            transition: all 0.3s;
            display: flex;
            align-items: center;
            gap: 12px;
            position: relative;
        }

        .user-item:hover {
            background: #e8eaf6;
            transform: translateX(5px);
        }

        .user-item.active {
            background: #667eea;
            color: white;
        }

        .user-avatar {
            width: 45px;
            height: 45px;
            border-radius: 50%;
            object-fit: cover;
            background: #ddd;
            border: 2px solid #fff;
        }

        .user-info {
            flex: 1;
            min-width: 0;
        }

        .user-name {
            font-weight: 600;
            font-size: 14px;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }

        .user-status {
            font-size: 12px;
            color: #999;
            margin-top: 2px;
        }

        .user-item.active .user-status {
            color: rgba(255,255,255,0.8);
        }

        .online-indicator {
            width: 10px;
            height: 10px;
            border-radius: 50%;
            background: #4caf50;
            position: absolute;
            top: 12px;
            right: 12px;
        }

        /* Auth Screens */
        .auth-screen {
            flex: 1;
            display: flex;
            flex-direction: column;
            justify-content: center;
            align-items: center;
            padding: 40px;
        }

        .auth-screen h2 {
            color: #667eea;
            margin-bottom: 30px;
        }

        .auth-form {
            width: 100%;
            max-width: 350px;
        }

        .auth-form input {
            width: 100%;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 16px;
            margin-bottom: 15px;
            transition: border-color 0.3s;
        }

        .auth-form input:focus {
            outline: none;
            border-color: #667eea;
        }

        .auth-form button {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            cursor: pointer;
            transition: transform 0.2s;
        }

        .auth-form button:hover {
            transform: translateY(-2px);
        }

        .auth-toggle {
            text-align: center;
            margin-top: 15px;
            color: #666;
        }

        .auth-toggle a {
            color: #667eea;
            cursor: pointer;
            text-decoration: none;
            font-weight: 600;
        }

        .error-msg {
            color: #e74c3c;
            font-size: 14px;
            margin-bottom: 15px;
            text-align: center;
            padding: 10px;
            background: #fee;
            border-radius: 8px;
        }

        /* Chat Screen */
        #chat-screen {
            display: none;
            flex: 1;
        }

        .chat-area {
            flex: 1;
            display: flex;
            flex-direction: column;
        }

        .chat-header {
            padding: 20px;
            border-bottom: 1px solid #e0e0e0;
            background: white;
        }

        .chat-title {
            font-size: 18px;
            font-weight: bold;
            color: #333;
        }

        .chat-subtitle {
            font-size: 14px;
            color: #999;
            margin-top: 5px;
        }

        /* Messages - Scrollable */
        #messages {
            flex: 1;
            overflow-y: auto;
            padding: 20px;
            background: #f8f9fa;
            scroll-behavior: smooth;
        }

        .message {
            margin-bottom: 20px;
            animation: slideIn 0.3s ease-out;
            display: flex;
            gap: 10px;
        }

        @keyframes slideIn {
            from {
                opacity: 0;
                transform: translateY(10px);
            }
            to {
                opacity: 1;
                transform: translateY(0);
            }
        }

        .message-avatar {
            width: 40px;
            height: 40px;
            border-radius: 50%;
            object-fit: cover;
            background: #ddd;
            flex-shrink: 0;
        }

        .message-body {
            flex: 1;
            max-width: 70%;
        }

        .message-header {
            display: flex;
            align-items: center;
            margin-bottom: 5px;
            gap: 8px;
            flex-wrap: wrap;
        }

        .message .username {
            font-weight: bold;
            color: #667eea;
        }

        .message .timestamp {
            font-size: 12px;
            color: #999;
        }

        .private-badge {
            background: #ff9800;
            color: white;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 11px;
            font-weight: 600;
        }

        .message-content {
            background: white;
            padding: 12px 15px;
            border-radius: 12px;
            word-wrap: break-word;
            box-shadow: 0 1px 2px rgba(0,0,0,0.1);
        }

        .message-text {
            color: #333;
            line-height: 1.5;
        }

        .message-file {
            display: flex;
            align-items: center;
            gap: 10px;
            padding: 15px;
            background: #f0f0f0;
            border-radius: 10px;
            margin-top: 8px;
        }

        .message-image {
            max-width: 100%;
            max-height: 300px;
            border-radius: 8px;
            margin-top: 8px;
            cursor: pointer;
        }

        .file-icon {
            font-size: 24px;
        }

        .download-btn {
            padding: 8px 16px;
            background: #667eea;
            color: white;
            border: none;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            text-decoration: none;
            display: inline-block;
        }

        .download-btn:hover {
            background: #764ba2;
        }

        .system-message {
            text-align: center;
            color: #999;
            font-size: 14px;
            margin: 15px 0;
            font-style: italic;
        }

        .typing-indicator {
            color: #999;
            font-size: 14px;
            font-style: italic;
            padding: 10px 20px;
            min-height: 30px;
        }

        .input-container {
            padding: 20px;
            background: white;
            border-top: 1px solid #e0e0e0;
        }

        .input-row {
            display: flex;
            gap: 10px;
            align-items: center;
        }

        #message-input {
            flex: 1;
            padding: 15px;
            border: 2px solid #e0e0e0;
            border-radius: 12px;
            font-size: 16px;
            transition: border-color 0.3s;
            resize: none;
        }

        #message-input:focus {
            outline: none;
            border-color: #667eea;
        }

        .btn {
            padding: 15px 25px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 12px;
            font-size: 16px;
            cursor: pointer;
            transition: transform 0.2s;
            font-weight: 600;
        }

        .btn:hover {
            transform: translateY(-2px);
        }

        .btn-icon {
            padding: 15px;
            background: #f0f0f0;
            border: none;
            border-radius: 12px;
            cursor: pointer;
            font-size: 20px;
            transition: background 0.3s;
        }

        .btn-icon:hover {
            background: #e0e0e0;
        }

        #file-input, #profile-pic-input {
            display: none;
        }

        .file-preview {
            padding: 12px;
            background: #f0f0f0;
            border-radius: 8px;
            margin-bottom: 10px;
            display: none;
            align-items: center;
            justify-content: space-between;
        }

        .file-preview.show {
            display: flex;
        }

        .cancel-file {
            background: #e74c3c;
            color: white;
            border: none;
            padding: 6px 12px;
            border-radius: 5px;
            cursor: pointer;
            font-weight: 600;
        }

        /* Profile Modal */
        .modal {
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            width: 100%;
            height: 100%;
            background: rgba(0,0,0,0.5);
            z-index: 1000;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }

        .modal.show {
            display: flex;
        }

        .modal-content {
            background: white;
            border-radius: 20px;
            padding: 30px;
            max-width: 500px;
            width: 100%;
            max-height: 90vh;
            overflow-y: auto;
        }

        .modal-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 25px;
        }

        .modal-header h2 {
            color: #667eea;
            font-size: 24px;
        }

        .close-btn {
            background: none;
            border: none;
            font-size: 28px;
            cursor: pointer;
            color: #999;
            line-height: 1;
        }

        .close-btn:hover {
            color: #333;
        }

        .profile-pic-container {
            text-align: center;
            margin-bottom: 25px;
        }

        .profile-pic-large {
            width: 120px;
            height: 120px;
            border-radius: 50%;
            object-fit: cover;
            background: #ddd;
            margin-bottom: 15px;
            border: 4px solid #667eea;
        }

        .upload-pic-btn {
            background: #667eea;
            color: white;
            border: none;
            padding: 10px 20px;
            border-radius: 8px;
            cursor: pointer;
            font-weight: 600;
            transition: background 0.3s;
        }

        .upload-pic-btn:hover {
            background: #764ba2;
        }

        .form-group {
            margin-bottom: 20px;
        }

        .form-group label {
            display: block;
            margin-bottom: 8px;
            font-weight: 600;
            color: #333;
        }

        .form-group input,
        .form-group textarea {
            width: 100%;
            padding: 12px;
            border: 2px solid #e0e0e0;
            border-radius: 10px;
            font-size: 14px;
            font-family: inherit;
        }

        .form-group textarea {
            resize: vertical;
            min-height: 100px;
        }

        .form-group input:focus,
        .form-group textarea:focus {
            outline: none;
            border-color: #667eea;
        }

        .save-profile-btn {
            width: 100%;
            padding: 15px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 16px;
            cursor: pointer;
            font-weight: 600;
            transition: transform 0.2s;
        }

        .save-profile-btn:hover {
            transform: translateY(-2px);
        }

        /* Scrollbar Styles */
        ::-webkit-scrollbar {
            width: 10px;
            height: 10px;
        }

        ::-webkit-scrollbar-track {
            background: #f1f1f1;
            border-radius: 10px;
        }

        ::-webkit-scrollbar-thumb {
            background: #667eea;
            border-radius: 10px;
        }

        ::-webkit-scrollbar-thumb:hover {
            background: #764ba2;
        }

        .hidden {
            display: none !important;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div class="header-left">
                <h1>💬 Advanced Chat App</h1>
                <div class="user-count" id="user-count">0 users online</div>
            </div>
            <div class="header-right" id="user-info" style="display: none;">
                <button class="profile-btn" onclick="openProfile()">⚙️ Profile</button>
                <button class="logout-btn" onclick="logout()">Logout</button>
            </div>
        </div>

        <!-- Login Screen -->
        <div id="login-screen" class="auth-screen">
            <h2>Welcome! Login to Chat</h2>
            <div class="auth-form">
                <div id="login-error" class="error-msg" style="display: none;"></div>
                <input type="text" id="login-username" placeholder="Username" autocomplete="username">
                <input type="password" id="login-password" placeholder="Password" autocomplete="current-password">
                <button onclick="login()">Login</button>
                <div class="auth-toggle">
                    Don't have an account? <a onclick="showRegister()">Register</a>
                </div>
            </div>
        </div>

        <!-- Register Screen -->
        <div id="register-screen" class="auth-screen hidden">
            <h2>Create Your Account</h2>
            <div class="auth-form">
                <div id="register-error" class="error-msg" style="display: none;"></div>
                <input type="text" id="register-username" placeholder="Username" autocomplete="username">
                <input type="password" id="register-password" placeholder="Password" autocomplete="new-password">
                <input type="password" id="register-confirm" placeholder="Confirm Password" autocomplete="new-password">
                <button onclick="register()">Register</button>
                <div class="auth-toggle">
                    Already have an account? <a onclick="showLogin()">Login</a>
                </div>
            </div>
        </div>

        <!-- Chat Screen -->
        <div id="chat-screen" class="main-content">
            <div class="sidebar">
                <div class="sidebar-header">👥 Online Users</div>
                <div class="users-list" id="users-list"></div>
            </div>

            <div class="chat-area">
                <div class="chat-header">
                    <div class="chat-title" id="chat-title">Public Chat</div>
                    <div class="chat-subtitle" id="chat-subtitle">Send messages to everyone</div>
                </div>
                <div id="messages"></div>
                <div class="typing-indicator" id="typing-indicator"></div>
                <div class="input-container">
                    <div class="file-preview" id="file-preview">
                        <span id="file-name"></span>
                        <button class="cancel-file" onclick="cancelFile()">✕</button>
                    </div>
                    <div class="input-row">
                        <input type="file" id="file-input" onchange="handleFileSelect(event)">
                        <button class="btn-icon" onclick="document.getElementById('file-input').click()" title="Attach file">📎</button>
                        <input type="text" id="message-input" placeholder="Type a message..." autocomplete="off">
                        <button class="btn" onclick="sendMessage()">Send</button>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Profile Modal -->
    <div class="modal" id="profile-modal">
        <div class="modal-content">
            <div class="modal-header">
                <h2>Profile Settings</h2>
                <button class="close-btn" onclick="closeProfile()">×</button>
            </div>
            <div class="profile-pic-container">
                <img id="profile-pic-preview" class="profile-pic-large" src="" alt="Profile Picture">
                <br>
                <input type="file" id="profile-pic-input" accept="image/*" onchange="handleProfilePic(event)">
                <button class="upload-pic-btn" onclick="document.getElementById('profile-pic-input').click()">📷 Change Picture</button>
            </div>
            <div class="form-group">
                <label>Username</label>
                <input type="text" id="profile-username" readonly>
            </div>
            <div class="form-group">
                <label>Bio / Status</label>
                <textarea id="profile-bio" placeholder="Tell others about yourself..."></textarea>
            </div>
            <button class="save-profile-btn" onclick="saveProfile()">💾 Save Profile</button>
        </div>
    </div>

    <script>
        const socket = io();
        let currentUser = null;
        let currentUserId = null;
        let selectedFile = null;
        let currentChatUser = null;
        let currentProfilePic = null;

        // Auth functions
        function showLogin() {
            document.getElementById('login-screen').classList.remove('hidden');
            document.getElementById('register-screen').classList.add('hidden');
        }

        function showRegister() {
            document.getElementById('login-screen').classList.add('hidden');
            document.getElementById('register-screen').classList.remove('hidden');
        }

        function login() {
            const username = document.getElementById('login-username').value.trim();
            const password = document.getElementById('login-password').value;
            
            if (!username || !password) {
                showError('login-error', 'Please fill in all fields');
                return;
            }

            socket.emit('login', { username, password });
        }

        function register() {
            const username = document.getElementById('register-username').value.trim();
            const password = document.getElementById('register-password').value;
            const confirm = document.getElementById('register-confirm').value;
            
            if (!username || !password || !confirm) {
                showError('register-error', 'Please fill in all fields');
                return;
            }

            if (password !== confirm) {
                showError('register-error', 'Passwords do not match');
                return;
            }

            if (password.length < 6) {
                showError('register-error', 'Password must be at least 6 characters');
                return;
            }

            socket.emit('register', { username, password });
        }

        function logout() {
            socket.emit('logout');
            currentUser = null;
            currentUserId = null;
            currentChatUser = null;
            document.getElementById('chat-screen').style.display = 'none';
            document.getElementById('login-screen').classList.remove('hidden');
            document.getElementById('user-info').style.display = 'none';
            document.getElementById('messages').innerHTML = '';
        }

        function showError(elementId, message) {
            const errorEl = document.getElementById(elementId);
            errorEl.textContent = message;
            errorEl.style.display = 'block';
            setTimeout(() => {
                errorEl.style.display = 'none';
            }, 4000);
        }

        // Profile functions
        function openProfile() {
            socket.emit('get_profile');
            document.getElementById('profile-modal').classList.add('show');
        }

        function closeProfile() {
            document.getElementById('profile-modal').classList.remove('show');
        }

        function handleProfilePic(event) {
            const file = event.target.files[0];
            if (file) {
                if (file.size > 5 * 1024 * 1024) {
                    alert('Profile picture must be less than 5MB');
                    return;
                }
                const reader = new FileReader();
                reader.onload = function(e) {
                    document.getElementById('profile-pic-preview').src = e.target.result;
                    currentProfilePic = e.target.result;
                };
                reader.readAsDataURL(file);
            }
        }

        function saveProfile() {
            const bio = document.getElementById('profile-bio').value;
            socket.emit('update_profile', {
                bio: bio,
                profile_pic: currentProfilePic
            });
            closeProfile();
        }

        // User list functions
        function selectUser(userId, username) {
            currentChatUser = userId ? { id: userId, username: username } : null;
            
            document.querySelectorAll('.user-item').forEach(item => {
                item.classList.remove('active');
            });
            
            if (userId) {
                const userItem = document.querySelector(`[data-user-id="${userId}"]`);
                if (userItem) userItem.classList.add('active');
                document.getElementById('chat-title').textContent = `Private Chat with ${username}`;
                document.getElementById('chat-subtitle').textContent = '🔒 Only you and ' + username + ' can see this';
            } else {
                const allUsersItem = document.querySelector('.user-item:first-child');
                if (allUsersItem) allUsersItem.classList.add('active');
                document.getElementById('chat-title').textContent = 'Public Chat';
                document.getElementById('chat-subtitle').textContent = 'Everyone can see these messages';
            }
            
            socket.emit('load_chat', { user_id: userId });
        }

        // File handling
        function handleFileSelect(event) {
            const file = event.target.files[0];
            if (file) {
                if (file.size > 16 * 1024 * 1024) {
                    alert('File size must be less than 16MB');
                    return;
                }
                selectedFile = file;
                document.getElementById('file-name').textContent = file.name;
                document.getElementById('file-preview').classList.add('show');
            }
        }

        function cancelFile() {
            selectedFile = null;
            document.getElementById('file-input').value = '';
            document.getElementById('file-preview').classList.remove('show');
        }

        function sendMessage() {
            const messageInput = document.getElementById('message-input');
            const message = messageInput.value.trim();

            if (selectedFile) {
                const reader = new FileReader();
                reader.onload = function(e) {
                    socket.emit('send_file', {
                        file_data: e.target.result,
                        file_name: selectedFile.name,
                        file_type: selectedFile.type,
                        message: message,
                        recipient_id: currentChatUser ? currentChatUser.id : null,
                        recipient_username: currentChatUser ? currentChatUser.username : null
                    });
                    cancelFile();
                    messageInput.value = '';
                };
                reader.readAsDataURL(selectedFile);
            } else if (message) {
                socket.emit('send_message', {
                    message: message,
                    recipient_id: currentChatUser ? currentChatUser.id : null,
                    recipient_username: currentChatUser ? currentChatUser.username : null
                });
                messageInput.value = '';
            }
        }

        document.getElementById('message-input').addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendMessage();
            }
        });

        // Socket events
        socket.on('login_success', (data) => {
            currentUser = data.username;
            currentUserId = data.user_id;
            document.getElementById('login-screen').classList.add('hidden');
            document.getElementById('chat-screen').style.display = 'flex';
            document.getElementById('user-info').style.display = 'flex';
            document.getElementById('message-input').focus();
        });

        socket.on('login_error', (data) => {
            showError('login-error', data.message);
        });

        socket.on('register_success', () => {
            showError('register-error', '✓ Registration successful! Please login.');
            setTimeout(showLogin, 2000);
        });

        socket.on('register_error', (data) => {
            showError('register-error', data.message);
        });

        socket.on('users_list', (data) => {
            const usersList = document.getElementById('users-list');
            usersList.innerHTML = '';
            
            // Add "All Users" option
            const allUsersItem = document.createElement('div');
            allUsersItem.className = 'user-item';
            if (!currentChatUser) allUsersItem.classList.add('active');
            allUsersItem.innerHTML = `
                <div class="user-avatar" style="background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); display: flex; align-items: center; justify-content: center; color: white; font-size: 20px;">👥</div>
                <div class="user-info">
                    <div class="user-name">All Users</div>
                    <div class="user-status">Public chat room</div>
                </div>
            `;
            allUsersItem.onclick = () => selectUser(null, null);
            usersList.appendChild(allUsersItem);
            
            // Add individual users
            data.users.forEach(user => {
                if (user.username !== currentUser) {
                    const userItem = document.createElement('div');
                    userItem.className = 'user-item';
                    userItem.setAttribute('data-user-id', user.user_id);
                    
                    const profilePicUrl = user.profile_pic || 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="100" height="100"%3E%3Crect fill="%23ddd" width="100" height="100"/%3E%3Ctext x="50%25" y="50%25" font-size="40" text-anchor="middle" dy=".3em"%3E👤%3C/text%3E%3C/svg%3E';
                    
                    userItem.innerHTML = `
                        <img class="user-avatar" src="${profilePicUrl}" alt="${user.username}">
                        <div class="user-info">
                            <div class="user-name">${escapeHtml(user.username)}</div>
                            <div class="user-status">${user.bio ? escapeHtml(user.bio).substring(0, 25) + '...' : 'Available to chat'}</div>
                        </div>
                        <div class="online-indicator"></div>
                    `;
                    userItem.onclick = () => selectUser(user.user_id, user.username);
                    usersList.appendChild(userItem);
                }
            });
            
            updateUserCount(data.users.length);
        });

        socket.on('load_messages', (data) => {
            document.getElementById('messages').innerHTML = '';
            data.messages.forEach(msg => addMessage(msg));
            scrollToBottom();
        });

        socket.on('new_message', (data) => {
            // Only show message if it's for current chat
            if (!data.is_private || 
                (currentChatUser && (data.senderId === currentChatUser.id || data.recipientId === currentChatUser.id))) {
                addMessage(data);
                scrollToBottom();
            }
        });

        socket.on('user_joined', (data) => {
            addSystemMessage(`${data.username} joined the chat`);
        });

        socket.on('user_left', (data) => {
            addSystemMessage(`${data.username} left the chat`);
        });

        socket.on('profile_data', (data) => {
            document.getElementById('profile-username').value = data.username;
            document.getElementById('profile-bio').value = data.bio || '';
            const profilePic = data.profile_pic || 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="100" height="100"%3E%3Crect fill="%23ddd" width="100" height="100"/%3E%3Ctext x="50%25" y="50%25" font-size="40" text-anchor="middle" dy=".3em"%3E👤%3C/text%3E%3C/svg%3E';
            document.getElementById('profile-pic-preview').src = profilePic;
        });

        socket.on('profile_updated', (data) => {
            alert('Profile updated successfully!');
        });

        function addMessage(data) {
            const messagesDiv = document.getElementById('messages');
            const msgDiv = document.createElement('div');
            msgDiv.className = 'message';
            
            const profilePic = data.profile_pic || 'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="100" height="100"%3E%3Crect fill="%23ddd" width="100" height="100"/%3E%3Ctext x="50%25" y="50%25" font-size="40" text-anchor="middle" dy=".3em"%3E👤%3C/text%3E%3C/svg%3E';
            
            let content = '';
            if (data.message_type === 'file') {
                const isImage = ['png', 'jpg', 'jpeg', 'gif'].includes(data.file_name.split('.').pop().toLowerCase());
                if (isImage) {
                    content = `<img src="/uploads/${data.file_path}" class="message-image" alt="${data.file_name}" onclick="window.open(this.src, '_blank')">`;
                } else {
                    content = `
                        <div class="message-file">
                            <span class="file-icon">📄</span>
                            <span>${escapeHtml(data.file_name)}</span>
                            <a href="/uploads/${data.file_path}" download="${data.file_name}" class="download-btn">Download</a>
                        </div>
                    `;
                }
                if (data.message) {
                    content = `<div class="message-text">${escapeHtml(data.message)}</div>` + content;
                }
            } else {
                content = `<div class="message-text">${escapeHtml(data.message)}</div>`;
            }
            
            const privateBadge = data.is_private ? '<span class="private-badge">🔒 Private</span>' : '';
            
            msgDiv.innerHTML = `
                <img src="${profilePic}" class="message-avatar" alt="${data.username}">
                <div class="message-body">
                    <div class="message-header">
                        <span class="username">${escapeHtml(data.username)}</span>
                        <span class="timestamp">${data.timestamp}</span>
                        ${privateBadge}
                    </div>
                    <div class="message-content">
                        ${content}
                    </div>
                </div>
            `;
            
            messagesDiv.appendChild(msgDiv);
        }

        function addSystemMessage(text) {
            const messagesDiv = document.getElementById('messages');
            const msgDiv = document.createElement('div');
            msgDiv.className = 'system-message';
            msgDiv.textContent = text;
            messagesDiv.appendChild(msgDiv);
            scrollToBottom();
        }

        function updateUserCount(count) {
            document.getElementById('user-count').textContent = `${count} user${count !== 1 ? 's' : ''} online`;
        }

        function scrollToBottom() {
            const messagesDiv = document.getElementById('messages');
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }

        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    </script>
</body>
</html>
'''

@app.route('/')
def index():
    return HTML_TEMPLATE

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/profiles/<filename>')
def profile_pic(filename):
    return send_from_directory(app.config['PROFILE_FOLDER'], filename)

@socketio.on('register')
def handle_register(data):
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        emit('register_error', {'message': 'Invalid input'})
        return
    
    try:
        conn = get_db()
        c = conn.cursor()
        hashed_pw = generate_password_hash(password)
        c.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_pw))
        conn.commit()
        conn.close()
        emit('register_success')
    except sqlite3.IntegrityError:
        emit('register_error', {'message': 'Username already exists'})

@socketio.on('login')
def handle_login(data):
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM users WHERE username = ?', (username,))
    user = c.fetchone()
    conn.close()
    
    if user and check_password_hash(user['password'], password):
        active_users[request.sid] = {
            'username': username,
            'user_id': user['id'],
            'profile_pic': user['profile_pic']
        }
        
        emit('login_success', {'username': username, 'user_id': user['id']})
        send_users_list()
        load_chat_messages(None)
        
        emit('user_joined', {
            'username': username,
            'user_count': len(active_users)
        }, broadcast=True)
    else:
        emit('login_error', {'message': 'Invalid username or password'})

def send_users_list():
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id, username, profile_pic, bio FROM users')
    users = c.fetchall()
    conn.close()
    
    users_list = []
    for user in users:
        profile_pic = f'/profiles/{user["profile_pic"]}' if user['profile_pic'] else None
        users_list.append({
            'user_id': user['id'],
            'username': user['username'],
            'profile_pic': profile_pic,
            'bio': user['bio']
        })
    
    emit('users_list', {'users': users_list}, broadcast=True)

@socketio.on('logout')
def handle_logout():
    if request.sid in active_users:
        username = active_users[request.sid]['username']
        del active_users[request.sid]
        emit('user_left', {'username': username, 'user_count': len(active_users)}, broadcast=True)

@socketio.on('disconnect')
def handle_disconnect():
    if request.sid in active_users:
        username = active_users[request.sid]['username']
        del active_users[request.sid]
        emit('user_left', {'username': username, 'user_count': len(active_users)}, broadcast=True)

@socketio.on('get_profile')
def handle_get_profile():
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT username, profile_pic, bio FROM users WHERE id = ?', (user_info['user_id'],))
    user = c.fetchone()
    conn.close()
    
    if user:
        profile_pic = f'/profiles/{user["profile_pic"]}' if user['profile_pic'] else None
        emit('profile_data', {
            'username': user['username'],
            'profile_pic': profile_pic,
            'bio': user['bio']
        })

@socketio.on('update_profile')
def handle_update_profile(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    bio = data.get('bio', '')
    profile_pic_data = data.get('profile_pic')
    
    conn = get_db()
    c = conn.cursor()
    
    if profile_pic_data:
        file_content = base64.b64decode(profile_pic_data.split(',')[1])
        filename = f"{user_info['user_id']}_{secrets.token_hex(8)}.jpg"
        file_path = os.path.join(app.config['PROFILE_FOLDER'], filename)
        
        with open(file_path, 'wb') as f:
            f.write(file_content)
        
        c.execute('UPDATE users SET bio = ?, profile_pic = ? WHERE id = ?',
                  (bio, filename, user_info['user_id']))
        active_users[request.sid]['profile_pic'] = filename
    else:
        c.execute('UPDATE users SET bio = ? WHERE id = ?', (bio, user_info['user_id']))
    
    conn.commit()
    conn.close()
    
    emit('profile_updated', {'success': True})
    send_users_list()

@socketio.on('load_chat')
def handle_load_chat(data):
    recipient_id = data.get('user_id')
    load_chat_messages(recipient_id)

def load_chat_messages(recipient_id):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    conn = get_db()
    c = conn.cursor()
    
    if recipient_id:
        c.execute('''SELECT m.*, u.profile_pic FROM messages m
                     LEFT JOIN users u ON m.user_id = u.id
                     WHERE ((m.user_id = ? AND m.recipient_id = ?) OR 
                            (m.user_id = ? AND m.recipient_id = ?))
                     AND m.is_private = 1
                     ORDER BY m.id DESC LIMIT 50''',
                  (user_info['user_id'], recipient_id, recipient_id, user_info['user_id']))
    else:
        c.execute('''SELECT m.*, u.profile_pic FROM messages m
                     LEFT JOIN users u ON m.user_id = u.id
                     WHERE m.is_private = 0
                     ORDER BY m.id DESC LIMIT 50''')
    
    messages = c.fetchall()
    conn.close()
    
    messages_list = []
    for msg in reversed(messages):
        profile_pic = f'/profiles/{msg["profile_pic"]}' if msg['profile_pic'] else None
        messages_list.append({
            'username': msg['username'],
            'message': msg['message'],
            'message_type': msg['message_type'],
            'file_path': msg['file_path'],
            'file_name': msg['file_name'],
            'is_private': msg['is_private'],
            'profile_pic': profile_pic,
            'senderId': msg['user_id'],
            'recipientId': msg['recipient_id'],
            'timestamp': datetime.fromisoformat(msg['timestamp']).strftime('%H:%M')
        })
    
    emit('load_messages', {'messages': messages_list})

@socketio.on('send_message')
def handle_message(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    message = data.get('message', '').strip()
    recipient_id = data.get('recipient_id')
    recipient_username = data.get('recipient_username')
    
    if not message:
        return
    
    is_private = 1 if recipient_id else 0
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''INSERT INTO messages (user_id, username, message, message_type, is_private, recipient_id, recipient_username) 
                 VALUES (?, ?, ?, ?, ?, ?, ?)''',
              (user_info['user_id'], user_info['username'], message, 'text', is_private, recipient_id, recipient_username))
    conn.commit()
    conn.close()
    
    profile_pic = f'/profiles/{user_info["profile_pic"]}' if user_info.get('profile_pic') else None
    
    msg_data = {
        'username': user_info['username'],
        'message': message,
        'message_type': 'text',
        'is_private': is_private,
        'profile_pic': profile_pic,
        'senderId': user_info['user_id'],
        'recipientId': recipient_id,
        'timestamp': datetime.now().strftime('%H:%M')
    }
    
    if is_private:
        for sid, uinfo in active_users.items():
            if uinfo['user_id'] == recipient_id or sid == request.sid:
                emit('new_message', msg_data, room=sid)
    else:
        emit('new_message', msg_data, broadcast=True)

@socketio.on('send_file')
def handle_file(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    file_data = data.get('file_data')
    file_name = secure_filename(data.get('file_name'))
    message = data.get('message', '').strip()
    recipient_id = data.get('recipient_id')
    recipient_username = data.get('recipient_username')
    
    if not file_data or not file_name:
        return
    
    file_content = base64.b64decode(file_data.split(',')[1])
    unique_filename = f"{secrets.token_hex(8)}_{file_name}"
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
    
    with open(file_path, 'wb') as f:
        f.write(file_content)
    
    is_private = 1 if recipient_id else 0
    
    conn = get_db()
    c = conn.cursor()
    c.execute('''INSERT INTO messages (user_id, username, message, message_type, file_path, file_name, is_private, recipient_id, recipient_username) 
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)''',
              (user_info['user_id'], user_info['username'], message, 'file', unique_filename, file_name, is_private, recipient_id, recipient_username))
    conn.commit()
    conn.close()
    
    profile_pic = f'/profiles/{user_info["profile_pic"]}' if user_info.get('profile_pic') else None
    
    msg_data = {
        'username': user_info['username'],
        'message': message,
        'message_type': 'file',
        'file_path': unique_filename,
        'file_name': file_name,
        'is_private': is_private,
        'profile_pic': profile_pic,
        'senderId': user_info['user_id'],
        'recipientId': recipient_id,
        'timestamp': datetime.now().strftime('%H:%M')
    }
    
    if is_private:
        for sid, uinfo in active_users.items():
            if uinfo['user_id'] == recipient_id or sid == request.sid:
                emit('new_message', msg_data, room=sid)
    else:
        emit('new_message', msg_data, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
