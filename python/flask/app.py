from flask import Flask, request, send_from_directory, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime, timedelta
import sqlite3
import secrets
import os
import base64
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['PROFILE_FOLDER'] = 'profiles'
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'pdf', 'txt', 'doc', 'docx', 'mp4', 'mp3', 'wav', 'webm', 'ogg'}

socketio = SocketIO(app, cors_allowed_origins="*", max_http_buffer_size=50 * 1024 * 1024)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['PROFILE_FOLDER'], exist_ok=True)

def init_db():
    conn = sqlite3.connect('chat.db')
    c = conn.cursor()
    
    # Users table with extended fields
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  username TEXT UNIQUE NOT NULL,
                  password TEXT NOT NULL,
                  profile_pic TEXT,
                  bio TEXT,
                  status TEXT DEFAULT 'online',
                  custom_status TEXT,
                  theme TEXT DEFAULT 'light',
                  notification_sound INTEGER DEFAULT 1,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
    
    # Messages table with extended fields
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
                  group_id INTEGER,
                  reply_to_id INTEGER,
                  edited INTEGER DEFAULT 0,
                  deleted INTEGER DEFAULT 0,
                  read_by TEXT DEFAULT '[]',
                  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  edited_at TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id),
                  FOREIGN KEY (reply_to_id) REFERENCES messages(id),
                  FOREIGN KEY (group_id) REFERENCES groups(id))''')
    
    # Reactions table
    c.execute('''CREATE TABLE IF NOT EXISTS reactions
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  message_id INTEGER,
                  user_id INTEGER,
                  emoji TEXT,
                  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (message_id) REFERENCES messages(id),
                  FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    # Groups table
    c.execute('''CREATE TABLE IF NOT EXISTS groups
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  name TEXT NOT NULL,
                  description TEXT,
                  icon TEXT,
                  created_by INTEGER,
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (created_by) REFERENCES users(id))''')
    
    # Group members table
    c.execute('''CREATE TABLE IF NOT EXISTS group_members
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  group_id INTEGER,
                  user_id INTEGER,
                  role TEXT DEFAULT 'member',
                  joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (group_id) REFERENCES groups(id),
                  FOREIGN KEY (user_id) REFERENCES users(id))''')
    
    # Starred messages table
    c.execute('''CREATE TABLE IF NOT EXISTS starred_messages
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  message_id INTEGER,
                  starred_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id),
                  FOREIGN KEY (message_id) REFERENCES messages(id))''')
    
    # Blocked users table
    c.execute('''CREATE TABLE IF NOT EXISTS blocked_users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  user_id INTEGER,
                  blocked_user_id INTEGER,
                  blocked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (user_id) REFERENCES users(id),
                  FOREIGN KEY (blocked_user_id) REFERENCES users(id))''')
    
    # Friend requests table
    c.execute('''CREATE TABLE IF NOT EXISTS friend_requests
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  from_user_id INTEGER,
                  to_user_id INTEGER,
                  status TEXT DEFAULT 'pending',
                  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                  FOREIGN KEY (from_user_id) REFERENCES users(id),
                  FOREIGN KEY (to_user_id) REFERENCES users(id))''')
    
    conn.commit()
    conn.close()

init_db()

# Active users tracking: {sid: {user_id, username, typing_to}}
active_users = {}
# User to SID mapping
user_sessions = {}

def get_db():
    conn = sqlite3.connect('chat.db')
    conn.row_factory = sqlite3.Row
    return conn

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ============= SOCKET.IO EVENTS =============

@socketio.on('connect')
def handle_connect():
    print(f'Client connected: {request.sid}')

@socketio.on('disconnect')
def handle_disconnect():
    if request.sid in active_users:
        user_info = active_users[request.sid]
        username = user_info['username']
        user_id = user_info['user_id']
        
        # Update last seen
        conn = get_db()
        conn.execute('UPDATE users SET last_seen = ? WHERE id = ?', 
                    (datetime.now(), user_id))
        conn.commit()
        conn.close()
        
        # Remove from tracking
        del active_users[request.sid]
        if username in user_sessions:
            del user_sessions[username]
        
        # Broadcast user left
        emit('user_left', {'username': username}, broadcast=True)
        emit('user_status', {'username': username, 'status': 'offline'}, broadcast=True)
        broadcast_online_users()

@socketio.on('user_join')
def handle_user_join(data):
    username = data.get('username')
    user_id = data.get('user_id')
    
    if username and user_id:
        active_users[request.sid] = {
            'user_id': user_id,
            'username': username,
            'typing_to': None
        }
        user_sessions[username] = request.sid
        
        # Update user status
        conn = get_db()
        conn.execute('UPDATE users SET status = ? WHERE id = ?', ('online', user_id))
        conn.commit()
        
        # Get user info
        user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
        conn.close()
        
        # Broadcast to all
        emit('user_joined', {'username': username}, broadcast=True)
        emit('user_status', {
            'username': username, 
            'status': 'online',
            'custom_status': user['custom_status']
        }, broadcast=True)
        
        broadcast_online_users()

@socketio.on('send_message')
def handle_message(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    conn = get_db()
    
    try:
        # Insert message
        cursor = conn.execute('''
            INSERT INTO messages (user_id, username, message, message_type, 
                                file_path, file_name, is_private, recipient_id, 
                                recipient_username, group_id, reply_to_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            user_info['user_id'],
            user_info['username'],
            data.get('message', ''),
            data.get('type', 'text'),
            data.get('file_path'),
            data.get('file_name'),
            data.get('is_private', 0),
            data.get('recipient_id'),
            data.get('recipient_username'),
            data.get('group_id'),
            data.get('reply_to_id')
        ))
        
        message_id = cursor.lastrowid
        conn.commit()
        
        # Get full message details
        msg = conn.execute('SELECT * FROM messages WHERE id = ?', (message_id,)).fetchone()
        
        # Get user profile
        user = conn.execute('SELECT profile_pic FROM users WHERE id = ?', 
                          (user_info['user_id'],)).fetchone()
        
        message_data = {
            'id': msg['id'],
            'username': msg['username'],
            'message': msg['message'],
            'type': msg['message_type'],
            'file_path': msg['file_path'],
            'file_name': msg['file_name'],
            'is_private': msg['is_private'],
            'recipient_username': msg['recipient_username'],
            'timestamp': msg['timestamp'],
            'profile_pic': user['profile_pic'],
            'reply_to_id': msg['reply_to_id'],
            'reactions': []
        }
        
        # Get reply-to message if exists
        if msg['reply_to_id']:
            reply_msg = conn.execute('SELECT username, message FROM messages WHERE id = ?', 
                                    (msg['reply_to_id'],)).fetchone()
            if reply_msg:
                message_data['reply_to'] = {
                    'username': reply_msg['username'],
                    'message': reply_msg['message'][:50]
                }
        
        if data.get('is_private') and data.get('recipient_username'):
            # Send to recipient only
            recipient_sid = user_sessions.get(data['recipient_username'])
            if recipient_sid:
                emit('new_message', message_data, room=recipient_sid)
            # Send to sender
            emit('new_message', message_data, room=request.sid)
        elif data.get('group_id'):
            # Send to group members
            members = conn.execute('''
                SELECT u.username FROM group_members gm
                JOIN users u ON gm.user_id = u.id
                WHERE gm.group_id = ?
            ''', (data['group_id'],)).fetchall()
            
            for member in members:
                member_sid = user_sessions.get(member['username'])
                if member_sid:
                    emit('new_message', message_data, room=member_sid)
        else:
            # Broadcast to all
            emit('new_message', message_data, broadcast=True)
        
    finally:
        conn.close()

@socketio.on('typing')
def handle_typing(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    username = user_info['username']
    recipient = data.get('recipient')
    is_typing = data.get('is_typing', False)
    
    if is_typing:
        user_info['typing_to'] = recipient
    else:
        user_info['typing_to'] = None
    
    if recipient:
        # Private typing indicator
        recipient_sid = user_sessions.get(recipient)
        if recipient_sid:
            emit('user_typing', {
                'username': username,
                'is_typing': is_typing
            }, room=recipient_sid)
    else:
        # Public typing indicator
        emit('user_typing', {
            'username': username,
            'is_typing': is_typing
        }, broadcast=True, include_self=False)

@socketio.on('message_read')
def handle_message_read(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    message_id = data.get('message_id')
    
    conn = get_db()
    msg = conn.execute('SELECT read_by FROM messages WHERE id = ?', (message_id,)).fetchone()
    
    if msg:
        read_by = json.loads(msg['read_by'])
        if user_info['user_id'] not in read_by:
            read_by.append(user_info['user_id'])
            conn.execute('UPDATE messages SET read_by = ? WHERE id = ?',
                        (json.dumps(read_by), message_id))
            conn.commit()
            
            # Notify sender
            sender_msg = conn.execute('SELECT user_id FROM messages WHERE id = ?', 
                                     (message_id,)).fetchone()
            if sender_msg:
                sender = conn.execute('SELECT username FROM users WHERE id = ?',
                                    (sender_msg['user_id'],)).fetchone()
                if sender:
                    sender_sid = user_sessions.get(sender['username'])
                    if sender_sid:
                        emit('message_read_receipt', {
                            'message_id': message_id,
                            'reader': user_info['username']
                        }, room=sender_sid)
    
    conn.close()

@socketio.on('edit_message')
def handle_edit_message(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    message_id = data.get('message_id')
    new_text = data.get('message')
    
    conn = get_db()
    
    # Verify ownership
    msg = conn.execute('SELECT * FROM messages WHERE id = ? AND user_id = ?',
                      (message_id, user_info['user_id'])).fetchone()
    
    if msg:
        # Check if within edit time limit (15 minutes)
        msg_time = datetime.strptime(msg['timestamp'], '%Y-%m-%d %H:%M:%S')
        if datetime.now() - msg_time < timedelta(minutes=15):
            conn.execute('''
                UPDATE messages 
                SET message = ?, edited = 1, edited_at = ?
                WHERE id = ?
            ''', (new_text, datetime.now(), message_id))
            conn.commit()
            
            emit('message_edited', {
                'message_id': message_id,
                'new_message': new_text,
                'edited_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }, broadcast=True)
    
    conn.close()

@socketio.on('delete_message')
def handle_delete_message(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    message_id = data.get('message_id')
    
    conn = get_db()
    
    # Verify ownership
    msg = conn.execute('SELECT * FROM messages WHERE id = ? AND user_id = ?',
                      (message_id, user_info['user_id'])).fetchone()
    
    if msg:
        conn.execute('UPDATE messages SET deleted = 1 WHERE id = ?', (message_id,))
        conn.commit()
        
        emit('message_deleted', {'message_id': message_id}, broadcast=True)
    
    conn.close()

@socketio.on('add_reaction')
def handle_add_reaction(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    message_id = data.get('message_id')
    emoji = data.get('emoji')
    
    conn = get_db()
    
    # Check if already reacted
    existing = conn.execute('''
        SELECT id FROM reactions 
        WHERE message_id = ? AND user_id = ? AND emoji = ?
    ''', (message_id, user_info['user_id'], emoji)).fetchone()
    
    if existing:
        # Remove reaction
        conn.execute('DELETE FROM reactions WHERE id = ?', (existing['id'],))
    else:
        # Add reaction
        conn.execute('''
            INSERT INTO reactions (message_id, user_id, emoji)
            VALUES (?, ?, ?)
        ''', (message_id, user_info['user_id'], emoji))
    
    conn.commit()
    
    # Get all reactions for this message
    reactions = conn.execute('''
        SELECT emoji, COUNT(*) as count, GROUP_CONCAT(u.username) as users
        FROM reactions r
        JOIN users u ON r.user_id = u.id
        WHERE r.message_id = ?
        GROUP BY emoji
    ''', (message_id,)).fetchall()
    
    reaction_data = [{
        'emoji': r['emoji'],
        'count': r['count'],
        'users': r['users'].split(',')
    } for r in reactions]
    
    conn.close()
    
    emit('reactions_updated', {
        'message_id': message_id,
        'reactions': reaction_data
    }, broadcast=True)

@socketio.on('update_status')
def handle_update_status(data):
    if request.sid not in active_users:
        return
    
    user_info = active_users[request.sid]
    custom_status = data.get('custom_status', '')
    
    conn = get_db()
    conn.execute('UPDATE users SET custom_status = ? WHERE id = ?',
                (custom_status, user_info['user_id']))
    conn.commit()
    conn.close()
    
    emit('user_status', {
        'username': user_info['username'],
        'status': 'online',
        'custom_status': custom_status
    }, broadcast=True)

def broadcast_online_users():
    conn = get_db()
    user_list = []
    
    for sid, info in active_users.items():
        user = conn.execute('''
            SELECT username, profile_pic, status, custom_status, bio
            FROM users WHERE id = ?
        ''', (info['user_id'],)).fetchone()
        
        if user:
            user_list.append({
                'username': user['username'],
                'profile_pic': user['profile_pic'],
                'status': 'online',
                'custom_status': user['custom_status'],
                'bio': user['bio']
            })
    
    conn.close()
    emit('online_users', {'users': user_list}, broadcast=True)

# ============= HTTP ROUTES =============

@app.route('/')
def index():
    return send_from_directory('.', 'chat.html')

@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/profiles/<path:filename>')
def profile_pic(filename):
    return send_from_directory(app.config['PROFILE_FOLDER'], filename)

@app.route('/register', methods=['POST'])
def register():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return jsonify({'success': False, 'error': 'Username and password required'}), 400
    
    if len(username) < 3:
        return jsonify({'success': False, 'error': 'Username must be at least 3 characters'}), 400
    
    if len(password) < 6:
        return jsonify({'success': False, 'error': 'Password must be at least 6 characters'}), 400
    
    conn = get_db()
    
    existing = conn.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'success': False, 'error': 'Username already exists'}), 400
    
    hashed = generate_password_hash(password)
    cursor = conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', 
                         (username, hashed))
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({'success': True, 'user_id': user_id, 'username': username})

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        return jsonify({'success': False, 'error': 'Username and password required'}), 400
    
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    
    if not user or not check_password_hash(user['password'], password):
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    
    return jsonify({
        'success': True,
        'user_id': user['id'],
        'username': user['username'],
        'profile_pic': user['profile_pic'],
        'bio': user['bio'],
        'theme': user['theme']
    })

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': 'No file selected'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = timestamp + filename
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        return jsonify({
            'success': True,
            'file_path': f'/uploads/{filename}',
            'file_name': file.filename
        })
    
    return jsonify({'success': False, 'error': 'Invalid file type'}), 400

@app.route('/upload_profile_pic', methods=['POST'])
def upload_profile_pic():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': 'No file'}), 400
    
    file = request.files['file']
    user_id = request.form.get('user_id')
    
    if not user_id:
        return jsonify({'success': False, 'error': 'User ID required'}), 400
    
    if file and file.filename:
        filename = secure_filename(file.filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S_')
        filename = f'profile_{user_id}_{timestamp}{filename}'
        filepath = os.path.join(app.config['PROFILE_FOLDER'], filename)
        file.save(filepath)
        
        conn = get_db()
        conn.execute('UPDATE users SET profile_pic = ? WHERE id = ?',
                    (f'/profiles/{filename}', user_id))
        conn.commit()
        conn.close()
        
        return jsonify({'success': True, 'profile_pic': f'/profiles/{filename}'})
    
    return jsonify({'success': False, 'error': 'Invalid file'}), 400

@app.route('/update_profile', methods=['POST'])
def update_profile():
    data = request.json
    user_id = data.get('user_id')
    bio = data.get('bio', '')
    
    if not user_id:
        return jsonify({'success': False, 'error': 'User ID required'}), 400
    
    conn = get_db()
    conn.execute('UPDATE users SET bio = ? WHERE id = ?', (bio, user_id))
    conn.commit()
    conn.close()
    
    return jsonify({'success': True})

@app.route('/messages', methods=['GET'])
def get_messages():
    limit = request.args.get('limit', 50, type=int)
    offset = request.args.get('offset', 0, type=int)
    user_id = request.args.get('user_id', type=int)
    
    conn = get_db()
    
    messages = conn.execute('''
        SELECT m.*, u.profile_pic 
        FROM messages m
        JOIN users u ON m.user_id = u.id
        WHERE m.deleted = 0
        ORDER BY m.timestamp DESC
        LIMIT ? OFFSET ?
    ''', (limit, offset)).fetchall()
    
    result = []
    for msg in messages:
        # Get reactions
        reactions = conn.execute('''
            SELECT emoji, COUNT(*) as count, GROUP_CONCAT(u.username) as users
            FROM reactions r
            JOIN users u ON r.user_id = u.id
            WHERE r.message_id = ?
            GROUP BY emoji
        ''', (msg['id'],)).fetchall()
        
        msg_data = dict(msg)
        msg_data['reactions'] = [{
            'emoji': r['emoji'],
            'count': r['count'],
            'users': r['users'].split(',') if r['users'] else []
        } for r in reactions]
        
        result.append(msg_data)
    
    conn.close()
    return jsonify({'messages': result})

@app.route('/search_messages', methods=['GET'])
def search_messages():
    query = request.args.get('q', '')
    user_id = request.args.get('user_id', type=int)
    
    if not query or len(query) < 2:
        return jsonify({'messages': []})
    
    conn = get_db()
    
    messages = conn.execute('''
        SELECT m.*, u.profile_pic 
        FROM messages m
        JOIN users u ON m.user_id = u.id
        WHERE m.deleted = 0 AND m.message LIKE ?
        ORDER BY m.timestamp DESC
        LIMIT 50
    ''', (f'%{query}%',)).fetchall()
    
    result = [dict(msg) for msg in messages]
    conn.close()
    
    return jsonify({'messages': result})

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
