# app.py
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
import random
import time
import string

app = Flask(__name__)
socketio = SocketIO(app, cors_allowed_origins="*")

# ---------------------------
# Helpers & AI
# ---------------------------
def check_winner(board, player):
    for i in range(3):
        if board[i][0] == board[i][1] == board[i][2] == player:
            return True
        if board[0][i] == board[1][i] == board[2][i] == player:
            return True
    if board[0][0] == board[1][1] == board[2][2] == player:
        return True
    if board[0][2] == board[1][1] == board[2][0] == player:
        return True
    return False

def is_full(board):
    return all(cell != " " for row in board for cell in row)

def all_empty_cells(board):
    return [(i, j) for i in range(3) for j in range(3) if board[i][j] == " "]

def find_best_move(board, player, difficulty):
    opponent = "O" if player == "X" else "X"
    empty = all_empty_cells(board)
    if not empty:
        return None

    # Hard: try winning, then block, else first empty
    if difficulty == "hard":
        for i, j in empty:
            board[i][j] = player
            if check_winner(board, player):
                board[i][j] = " "
                return (i, j)
            board[i][j] = " "
        for i, j in empty:
            board[i][j] = opponent
            if check_winner(board, opponent):
                board[i][j] = " "
                return (i, j)
            board[i][j] = " "
        return empty[0]

    # Medium: sometimes smart, sometimes random
    if difficulty == "medium":
        if random.random() < 0.5:
            return find_best_move(board, player, "hard")
        return random.choice(empty)

    # Easy: mostly random, occasional smart
    if difficulty == "easy":
        if random.random() < 0.2:
            return find_best_move(board, player, "hard")
        return random.choice(empty)

# ---------------------------
# Local (non-online) game state
# ---------------------------
local_game = {
    'board': [[" "]*3 for _ in range(3)],
    'current_player': 'X',
    'ai_mode': False,
    'difficulty': 'easy',
}

def reset_local_game(ai_mode=False, difficulty='easy'):
    local_game['board'] = [[" "]*3 for _ in range(3)]
    local_game['current_player'] = 'X'
    local_game['ai_mode'] = ai_mode
    local_game['difficulty'] = difficulty
    # If AI hard and AI starts first (optional behavior), make first move:
    if ai_mode and difficulty == 'hard':
        r, c = find_best_move(local_game['board'], 'O', difficulty)
        if r is not None:
            local_game['board'][r][c] = 'O'
            local_game['current_player'] = 'X'

# ---------------------------
# Online games store (room-based)
# ---------------------------
# games[room_id] = {
#   'board': [[...]],
#   'current_player': 'X',
#   'players': [sid1, sid2],
#   'sid_to_symbol': {sid1:'X', sid2:'O'}
# }
games = {}

def new_room_id(n=6):
    return ''.join(random.choice(string.ascii_lowercase+string.digits) for _ in range(n))

# ---------------------------
# Routes: HTML + REST endpoints
# ---------------------------
@app.route('/')
def index():
    return render_template('game.html')

@app.route('/start', methods=['POST'])
def start_game():
    data = request.get_json() or {}
    ai_mode = bool(data.get('ai_mode', False))
    difficulty = data.get('difficulty', 'easy')
    reset_local_game(ai_mode, difficulty)
    return jsonify({
        'board': local_game['board'],
        'current_player': local_game['current_player'],
        'ai_mode': local_game['ai_mode'],
        'difficulty': local_game['difficulty']
    })

@app.route('/reset', methods=['POST'])
def reset_route():
    reset_local_game(local_game['ai_mode'], local_game['difficulty'])
    return jsonify({'board': local_game['board'], 'current_player': local_game['current_player']})

@app.route('/move', methods=['POST'])
def move_route():
    """Handle local (non-online) moves.
       Accepts row,col. If row==-1 and col==-1 -> timer-triggered AI move (if appropriate).
    """
    data = request.get_json() or {}
    row = data.get('row')
    col = data.get('col')

    # Timer-triggered AI move
    if row == -1 and col == -1:
        if local_game['ai_mode'] and local_game['current_player'] == 'O':
            # simulate thinking delay on server side (short)
            time.sleep(1.2)
            mv = find_best_move(local_game['board'], 'O', local_game['difficulty'])
            if mv:
                r, c = mv
                local_game['board'][r][c] = 'O'
                # check winner
                if check_winner(local_game['board'], 'O'):
                    return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': 'O'})
                if is_full(local_game['board']):
                    return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': 'Draw'})
                local_game['current_player'] = 'X'
            return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': None})
        return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': None})

    # normal local human move
    if row is None or col is None:
        return jsonify({'error': 'Invalid move'}), 400

    if not (0 <= row < 3 and 0 <= col < 3):
        return jsonify({'error': 'Out of range'}), 400

    if local_game['board'][row][col] != " ":
        return jsonify({'error': 'Cell occupied'}), 400

    local_game['board'][row][col] = local_game['current_player']
    # check winner
    if check_winner(local_game['board'], local_game['current_player']):
        winner = local_game['current_player']
        return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': winner})
    if is_full(local_game['board']):
        return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': 'Draw'})

    # switch turn
    local_game['current_player'] = 'O' if local_game['current_player'] == 'X' else 'X'

    # If AI mode and it's now AI's turn -> make AI move immediately (client usually calls /move with row=-1 via timer)
    if local_game['ai_mode'] and local_game['current_player'] == 'O':
        # do nothing here — let client trigger timer AI move (or you can perform AI here)
        pass

    return jsonify({'board': local_game['board'], 'current_player': local_game['current_player'], 'winner': None})

# ---------------------------
# Socket.IO (online multiplayer)
# ---------------------------
@socketio.on('create_room')
def handle_create_room(data):
    room = new_room_id()
    sid = request.sid
    join_room(room)
    games[room] = {
        'board': [[" "]*3 for _ in range(3)],
        'current_player': 'X',
        'players': [sid],
        'sid_to_symbol': {sid: 'X'}
    }
    emit('room_created', {'room': room, 'symbol': 'X'})

@socketio.on('join_room')
def handle_join_room(data):
    room = data.get('room')
    sid = request.sid
    if room not in games:
        emit('join_error', {'error': 'Room not found'})
        return
    game = games[room]
    if len(game['players']) >= 2:
        emit('join_error', {'error': 'Room full'})
        return
    # add second player
    join_room(room)
    game['players'].append(sid)
    game['sid_to_symbol'][sid] = 'O'
    # start game: broadcast board and assign roles
    emit('room_joined', {'room': room, 'symbol': 'O', 'board': game['board']})
    if len(game['players']) == 2:
        socketio.emit('start_game', {
            'room': room,
            'board': game['board'],
            'current_player': game['current_player']
        }, room=room)

@socketio.on('socket_move')
def handle_socket_move(data):
    room = data.get('room')
    row = data.get('row')
    col = data.get('col')
    sid = request.sid

    if room not in games:
        emit('move_error', {'error': 'Room not found'})
        return

    game = games[room]
    board = game['board']
    current_player = game['current_player']
    symbol = game['sid_to_symbol'].get(sid)

    # Validate move
    if symbol != current_player or board[row][col] != " ":
        emit('move_error', {'error': 'Invalid move'})
        return

    board[row][col] = symbol

    # Check for winner or draw
    winner = None
    if check_winner(board, symbol):
        winner = symbol
    elif is_full(board):
        winner = "draw"

    # Switch turn if game not over
    if not winner:
        game['current_player'] = 'O' if current_player == 'X' else 'X'

    # Emit update to both players
    socketio.emit('update_board', {
        'board': board,
        'current_player': game['current_player'],
        'winner': winner
    }, room=room)

@socketio.on('leave_room')
def handle_leave(data):
    room = data.get('room')
    sid = request.sid
    if room in games:
        game = games[room]
        if sid in game['players']:
            leave_room(room)
            game['players'].remove(sid)
            game['sid_to_symbol'].pop(sid, None)
        # if no players remain, delete room
        if not game['players']:
            del games[room]

if __name__ == '__main__':
    socketio.run(app, debug=True)
