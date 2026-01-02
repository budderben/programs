from flask import Flask, render_template, Markup
from flask_socketio import SocketIO, emit
from datetime import datetime
import html

app = Flask(__name__)
app.config['SECRET_KEY'] = 'cyberpunk_secret'
socketio = SocketIO(app, cors_allowed_origins='*')

messages = []

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def handle_connect():
    emit('load_messages', messages[-100:])

@socketio.on('send_message')
def handle_message(data):
    username = html.escape(data.get('username', 'Anonymous'))
    text = html.escape(data.get('message', ''))
    timestamp = datetime.now().strftime('%H:%M:%S')
    msg = {'username': username, 'message': text, 'timestamp': timestamp}
    messages.append(msg)
    emit('new_message', msg, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
