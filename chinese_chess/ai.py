"""
Chinese Chess AI with Learning Capability
Uses minimax with alpha-beta pruning and a learnable evaluation function.
The AI learns from game results by adjusting piece-square tables and material values.
"""

import json
import os
import random
import time
from game import Game, RED, BLACK, ROWS, COLS, GENERAL, ADVISOR, ELEPHANT, HORSE, ROOK, CANNON, PAWN

LEARNING_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'learning_data.json')

BASE_VALUES = {
    GENERAL: 100000,
    ROOK: 900,
    CANNON: 450,
    HORSE: 400,
    ELEPHANT: 200,
    ADVISOR: 200,
    PAWN: 100,
}


def create_default_pst():
    """Create default piece-square tables for each piece type and color."""
    pst = {}
    for color in [RED, BLACK]:
        pst[color] = {}
        for pt in [GENERAL, ADVISOR, ELEPHANT, HORSE, ROOK, CANNON, PAWN]:
            pst[color][pt] = [[0.0 for _ in range(COLS)] for _ in range(ROWS)]

    for color in [RED, BLACK]:
        palace_rows = [7, 8, 9] if color == RED else [0, 1, 2]
        for r in palace_rows:
            for c in [3, 4, 5]:
                pst[color][GENERAL][r][c] = 10 - abs(c - 4) * 3

    for color in [RED, BLACK]:
        if color == RED:
            for r, c, b in [(7, 4, 10), (8, 3, 5), (8, 5, 5), (9, 4, 5)]:
                pst[color][ADVISOR][r][c] = b
        else:
            for r, c, b in [(0, 4, 5), (1, 3, 5), (1, 5, 5), (2, 4, 10)]:
                pst[color][ADVISOR][r][c] = b

    for color in [RED, BLACK]:
        positions = ([(9, 2, 8), (9, 6, 8), (7, 0, 5), (7, 4, 10), (7, 8, 5),
                      (5, 2, 8), (5, 6, 8)] if color == RED else
                     [(0, 2, 8), (0, 6, 8), (2, 0, 5), (2, 4, 10), (2, 8, 5),
                      (4, 2, 8), (4, 6, 8)])
        for r, c, bonus in positions:
            pst[color][ELEPHANT][r][c] = bonus

    for color in [RED, BLACK]:
        for r in range(ROWS):
            for c in range(COLS):
                pst[color][HORSE][r][c] = max(0, 15 - abs(c - 4) * 3)

    for color in [RED, BLACK]:
        for r in range(ROWS):
            for c in range(COLS):
                if c in (0, 8):
                    pst[color][ROOK][r][c] = -3
                crossed = (color == RED and r <= 4) or (color == BLACK and r >= 5)
                if crossed:
                    pst[color][ROOK][r][c] += 10

    for color in [RED, BLACK]:
        for r in range(ROWS):
            for c in range(COLS):
                if 2 <= c <= 6:
                    pst[color][CANNON][r][c] = 5
                crossed = (color == RED and r <= 4) or (color == BLACK and r >= 5)
                if crossed:
                    pst[color][CANNON][r][c] += 8

    for color in [RED, BLACK]:
        for r in range(ROWS):
            for c in range(COLS):
                if color == RED:
                    progress = max(0, 9 - r)
                    base = progress * 8 + 10 if r <= 4 else progress * 3
                else:
                    progress = max(0, r)
                    base = progress * 8 + 10 if r >= 5 else progress * 3
                pst[color][PAWN][r][c] = base + (5 if 2 <= c <= 6 else 0)

    return pst


class AI:
    def __init__(self, color=BLACK, difficulty=3):
        self.color = color
        self.difficulty = difficulty
        self.search_depth = {1: 1, 2: 2, 3: 3, 4: 3, 5: 4}.get(difficulty, 3)
        self.time_limit = {1: 1, 2: 2, 3: 5, 4: 3, 5: 8}.get(difficulty, 5)
        self.nodes_searched = 0
        self.start_time = 0
        self.timeout = False

        self.piece_values = dict(BASE_VALUES)
        self.pst = create_default_pst()

        self.learning_rate = 0.1
        self.game_count = 0
        self.move_history = []

        self.load_learning_data()

    def load_learning_data(self):
        if not os.path.exists(LEARNING_FILE):
            return
        try:
            with open(LEARNING_FILE, 'r') as f:
                data = json.load(f)
            if 'piece_values' in data:
                for k, v in data['piece_values'].items():
                    if k in self.piece_values:
                        self.piece_values[k] = v
            if 'pst' in data:
                for color in [RED, BLACK]:
                    if color in data['pst']:
                        for pt in data['pst'][color]:
                            if pt in self.pst[color]:
                                stored = data['pst'][color][pt]
                                for r in range(min(ROWS, len(stored))):
                                    for c in range(min(COLS, len(stored[r]))):
                                        self.pst[color][pt][r][c] = stored[r][c]
            if 'game_count' in data:
                self.game_count = data['game_count']
            if 'learning_rate' in data:
                self.learning_rate = data['learning_rate']
        except (json.JSONDecodeError, KeyError):
            pass

    def save_learning_data(self):
        data = {
            'piece_values': self.piece_values,
            'pst': self.pst,
            'game_count': self.game_count,
            'learning_rate': self.learning_rate,
        }
        with open(LEARNING_FILE, 'w') as f:
            json.dump(data, f, indent=2)

    def evaluate(self, game):
        """Fast evaluation of the board position."""
        if game.game_over:
            if game.winner == self.color:
                return 1000000
            elif game.winner is not None:
                return -1000000
            return 0

        score = 0.0
        ai_color = self.color
        opp_color = BLACK if ai_color == RED else RED

        for r in range(ROWS):
            for c in range(COLS):
                piece = game.board[r][c]
                if piece is None:
                    continue
                value = self.piece_values.get(piece.piece_type, 0)
                pos_bonus = self.pst[piece.color][piece.piece_type][r][c]
                if piece.color == ai_color:
                    score += value + pos_bonus
                else:
                    score -= value + pos_bonus

        # Lightweight mobility: count raw move count approximation
        ai_activity = self._count_raw_moves(game, ai_color)
        opp_activity = self._count_raw_moves(game, opp_color)
        score += (ai_activity - opp_activity) * 1.5

        return score

    def _count_raw_moves(self, game, color):
        """Fast approximate count of available moves."""
        count = 0
        for r in range(ROWS):
            for c in range(COLS):
                piece = game.board[r][c]
                if piece is None or piece.color != color:
                    continue
                count += len(game._get_raw_moves(r, c))
        return count

    def _minimax(self, game, depth, alpha, beta, maximizing):
        """Minimax with alpha-beta pruning and time limit."""
        self.nodes_searched += 1

        # Check time limit every 1000 nodes
        if self.nodes_searched % 1000 == 0:
            if time.time() - self.start_time > self.time_limit:
                self.timeout = True
                return self.evaluate(game), None

        if depth == 0 or game.game_over or self.timeout:
            return self.evaluate(game), None

        color = self.color if maximizing else (BLACK if self.color == RED else RED)
        moves = game.get_all_legal_moves(color)

        if not moves:
            return self.evaluate(game), None

        # Move ordering for better pruning
        if depth >= 2:
            moves.sort(key=lambda m: (
                game.board[m[2]][m[3]] is not None,
                self.piece_values.get(game.board[m[2]][m[3]].piece_type, 0)
                if game.board[m[2]][m[3]] else 0
            ), reverse=True)

        best_move = moves[0]

        if maximizing:
            max_eval = -float('inf')
            for fr, fc, tr, tc in moves:
                game.make_move(fr, fc, tr, tc)
                eval_score, _ = self._minimax(game, depth - 1, alpha, beta, False)
                game.undo_move()
                if eval_score > max_eval:
                    max_eval = eval_score
                    best_move = (fr, fc, tr, tc)
                alpha = max(alpha, eval_score)
                if beta <= alpha:
                    break
            return max_eval, best_move
        else:
            min_eval = float('inf')
            for fr, fc, tr, tc in moves:
                game.make_move(fr, fc, tr, tc)
                eval_score, _ = self._minimax(game, depth - 1, alpha, beta, True)
                game.undo_move()
                if eval_score < min_eval:
                    min_eval = eval_score
                    best_move = (fr, fc, tr, tc)
                beta = min(beta, eval_score)
                if beta <= alpha:
                    break
            return min_eval, best_move

    def _iterative_deepening(self, game, max_depth):
        """Iterative deepening search with time control."""
        self.start_time = time.time()
        self.timeout = False
        best_move = None

        for depth in range(1, max_depth + 1):
            if self.timeout:
                break
            self.nodes_searched = 0
            _, move = self._minimax(game, depth, -float('inf'), float('inf'), True)
            if not self.timeout and move is not None:
                best_move = move

        return best_move

    def get_move(self, game):
        """Get the best move for the AI."""
        if game.current_player != self.color:
            return None

        moves = game.get_all_legal_moves(self.color)
        if not moves:
            return None

        if self.difficulty >= 4:
            best_move = self._iterative_deepening(game, self.search_depth)
        else:
            self.start_time = time.time()
            self.timeout = False
            self.nodes_searched = 0
            _, best_move = self._minimax(game, self.search_depth,
                                         -float('inf'), float('inf'), True)

        if best_move is None:
            best_move = random.choice(moves)

        return best_move

    def record_position(self, game, eval_score):
        state = []
        for r in range(ROWS):
            for c in range(COLS):
                p = game.board[r][c]
                if p:
                    state.append((p.piece_type, p.color, r, c))
        self.move_history.append((state, eval_score))

    def learn_from_game(self, game_result):
        """Learn from game result: 'win', 'loss', or 'draw'."""
        self.game_count += 1
        self.learning_rate = max(0.005, 0.2 / (1 + self.game_count * 0.01))

        target = {'win': 1.0, 'loss': -1.0, 'draw': 0.0}.get(game_result, 0.0)

        for state, _ in self.move_history:
            for piece_type, color, r, c in state:
                if color == self.color:
                    self.pst[color][piece_type][r][c] += self.learning_rate * target * 0.3

        for color in [RED, BLACK]:
            for pt in self.pst[color]:
                for r in range(ROWS):
                    for c in range(COLS):
                        self.pst[color][pt][r][c] = max(-50, min(50, self.pst[color][pt][r][c]))

        self.move_history = []
        self.save_learning_data()

    def reset_game(self):
        self.move_history = []

    def set_difficulty(self, level):
        self.difficulty = max(1, min(5, level))
        self.search_depth = {1: 1, 2: 2, 3: 3, 4: 3, 5: 4}.get(self.difficulty, 3)
        self.time_limit = {1: 1, 2: 2, 3: 5, 4: 3, 5: 8}.get(self.difficulty, 5)
