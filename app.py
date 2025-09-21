from flask import Flask, render_template, request, jsonify
import random

app = Flask(__name__)

# ---------- Helper Functions ----------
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
    for row in board:
        if " " in row:
            return False
    return True

def all_empty_cells(board):
    return [(i, j) for i in range(3) for j in range(3) if board[i][j] == " "]

# ---------- AI Logic ----------
def find_best_move(board, player, difficulty):
    opponent = "O" if player == "X" else "X"

    if difficulty == "hard":
        for i, j in all_empty_cells(board):
            board[i][j] = player
            if check_winner(board, player):
                board[i][j] = " "
                return (i, j)
            board[i][j] = " "
        for i, j in all_empty_cells(board):
            board[i][j] = opponent
            if check_winner(board, opponent):
                board[i][j] = " "
                return (i, j)
            board[i][j] = " "
        return all_empty_cells(board)[0]
    elif difficulty == "medium":
        if random.random() < 0.5:
            for i, j in all_empty_cells(board):
                board[i][j] = player
                if check_winner(board, player):
                    board[i][j] = " "
                    return (i, j)
                board[i][j] = " "
            for i, j in all_empty_cells(board):
                board[i][j] = opponent
                if check_winner(board, opponent):
                    board[i][j] = " "
                    return (i, j)
                board[i][j] = " "
        return random.choice(all_empty_cells(board))
    elif difficulty == "easy":
        if random.random() < 0.2:
            for i, j in all_empty_cells(board):
                board[i][j] = player
                if check_winner(board, player):
                    board[i][j] = " "
                    return (i, j)
                board[i][j] = " "
            for i, j in all_empty_cells(board):
                board[i][j] = opponent
                if check_winner(board, opponent):
                    board[i][j] = " "
                    return (i, j)
                board[i][j] = " "
        return random.choice(all_empty_cells(board))

# ---------- Global Game State ----------
game_state = {
    'board': [[" "]*3 for _ in range(3)],
    'current_player': 'X',
    'ai_mode': False,
    'difficulty': 'easy',
}

# ---------- Routes ----------
@app.route('/')
def index():
    return render_template('game.html')

@app.route('/start', methods=['POST'])
def start_game():
    data = request.get_json()
    ai_mode = data.get('ai_mode', False)
    difficulty = data.get('difficulty', 'easy')
    game_state['board'] = [[" "]*3 for _ in range(3)]
    game_state['current_player'] = 'X'
    game_state['ai_mode'] = ai_mode
    game_state['difficulty'] = difficulty

    # If AI is hard and should start first
    if ai_mode and difficulty == 'hard':
        row, col = find_best_move(game_state['board'], 'O', difficulty)
        game_state['board'][row][col] = 'O'
        game_state['current_player'] = 'X'

    return jsonify({
        'board': game_state['board'],
        'current_player': game_state['current_player']
    })

@app.route('/move', methods=['POST'])
def make_move():
    data = request.get_json()
    row = data.get('row')
    col = data.get('col')

    # Timer-triggered AI move
    if row == -1 and col == -1:
        if game_state['ai_mode'] and game_state['current_player'] == 'O':
            row, col = find_best_move(game_state['board'], 'O', game_state['difficulty'])
            game_state['board'][row][col] = 'O'
            game_state['current_player'] = 'X'
    else:
        # Normal player move
        if game_state['board'][row][col] != " ":
            return jsonify({'error': 'Cell already occupied!'})
        game_state['board'][row][col] = game_state['current_player']
        # Switch turn
        game_state['current_player'] = 'O' if game_state['current_player'] == 'X' else 'X'

        # If AI mode and it's AI's turn
        if game_state['ai_mode'] and game_state['current_player'] == 'O':
            row_ai, col_ai = find_best_move(game_state['board'], 'O', game_state['difficulty'])
            game_state['board'][row_ai][col_ai] = 'O'
            game_state['current_player'] = 'X'

    # Check winner
    winner = None
    if check_winner(game_state['board'], 'X'):
        winner = 'X'
    elif check_winner(game_state['board'], 'O'):
        winner = 'O'
    elif is_full(game_state['board']):
        winner = 'Draw'

    return jsonify({
        'board': game_state['board'],
        'current_player': game_state['current_player'],
        'winner': winner
    })

@app.route('/favicon.ico')
def favicon():
    return app.send_static_file('favicon.ico')

if __name__ == '__main__':
    app.run(debug=True)
