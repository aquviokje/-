"""
Chinese Chess (Xiangqi) - Game Logic
Complete rules implementation including all piece movements,
check/checkmate detection, and the flying general rule.
"""

from copy import deepcopy

ROWS = 10
COLS = 9

GENERAL = 'general'
ADVISOR = 'advisor'
ELEPHANT = 'elephant'
HORSE = 'horse'
ROOK = 'rook'
CANNON = 'cannon'
PAWN = 'pawn'

RED = 'red'
BLACK = 'black'


class Piece:
    def __init__(self, piece_type, color):
        self.piece_type = piece_type
        self.color = color

    def __eq__(self, other):
        if not isinstance(other, Piece):
            return False
        return self.piece_type == other.piece_type and self.color == other.color

    def __repr__(self):
        return f"{self.color}_{self.piece_type}"

    def char(self):
        red_chars = {
            GENERAL: '帥', ADVISOR: '仕', ELEPHANT: '相',
            HORSE: '馬', ROOK: '車', CANNON: '炮', PAWN: '兵'
        }
        black_chars = {
            GENERAL: '將', ADVISOR: '士', ELEPHANT: '象',
            HORSE: '馬', ROOK: '車', CANNON: '砲', PAWN: '卒'
        }
        return red_chars[self.piece_type] if self.color == RED else black_chars[self.piece_type]


class Game:
    def __init__(self):
        self.board = [[None for _ in range(COLS)] for _ in range(ROWS)]
        self.current_player = RED
        self.move_history = []
        self.game_over = False
        self.winner = None
        self.half_moves_since_capture = 0
        self._init_board()

    def _init_board(self):
        black_setup = [
            (0, 0, ROOK), (0, 1, HORSE), (0, 2, ELEPHANT),
            (0, 3, ADVISOR), (0, 4, GENERAL), (0, 5, ADVISOR),
            (0, 6, ELEPHANT), (0, 7, HORSE), (0, 8, ROOK),
            (2, 1, CANNON), (2, 7, CANNON),
            (3, 0, PAWN), (3, 2, PAWN), (3, 4, PAWN),
            (3, 6, PAWN), (3, 8, PAWN),
        ]
        for r, c, pt in black_setup:
            self.board[r][c] = Piece(pt, BLACK)

        red_setup = [
            (9, 0, ROOK), (9, 1, HORSE), (9, 2, ELEPHANT),
            (9, 3, ADVISOR), (9, 4, GENERAL), (9, 5, ADVISOR),
            (9, 6, ELEPHANT), (9, 7, HORSE), (9, 8, ROOK),
            (7, 1, CANNON), (7, 7, CANNON),
            (6, 0, PAWN), (6, 2, PAWN), (6, 4, PAWN),
            (6, 6, PAWN), (6, 8, PAWN),
        ]
        for r, c, pt in red_setup:
            self.board[r][c] = Piece(pt, RED)

    def in_bounds(self, r, c):
        return 0 <= r < ROWS and 0 <= c < COLS

    def _find_general(self, color):
        for r in range(ROWS):
            for c in range(COLS):
                p = self.board[r][c]
                if p and p.piece_type == GENERAL and p.color == color:
                    return (r, c)
        return None

    def _is_in_palace(self, r, c, color):
        if color == RED:
            return 7 <= r <= 9 and 3 <= c <= 5
        return 0 <= r <= 2 and 3 <= c <= 5

    def _get_raw_moves(self, r, c):
        piece = self.board[r][c]
        if piece is None:
            return []
        if piece.piece_type == GENERAL:
            return self._general_moves(r, c, piece)
        elif piece.piece_type == ADVISOR:
            return self._advisor_moves(r, c, piece)
        elif piece.piece_type == ELEPHANT:
            return self._elephant_moves(r, c, piece)
        elif piece.piece_type == HORSE:
            return self._horse_moves(r, c, piece)
        elif piece.piece_type == ROOK:
            return self._rook_moves(r, c, piece)
        elif piece.piece_type == CANNON:
            return self._cannon_moves(r, c, piece)
        elif piece.piece_type == PAWN:
            return self._pawn_moves(r, c, piece)
        return []

    def _general_moves(self, r, c, piece):
        moves = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if not self.in_bounds(nr, nc):
                continue
            if not self._is_in_palace(nr, nc, piece.color):
                continue
            target = self.board[nr][nc]
            if target is None or target.color != piece.color:
                moves.append((nr, nc))
        return moves

    def _advisor_moves(self, r, c, piece):
        moves = []
        for dr, dc in [(-1, -1), (-1, 1), (1, -1), (1, 1)]:
            nr, nc = r + dr, c + dc
            if not self.in_bounds(nr, nc):
                continue
            if not self._is_in_palace(nr, nc, piece.color):
                continue
            target = self.board[nr][nc]
            if target is None or target.color != piece.color:
                moves.append((nr, nc))
        return moves

    def _elephant_moves(self, r, c, piece):
        moves = []
        dirs = [(-2, -2, -1, -1), (-2, 2, -1, 1),
                (2, -2, 1, -1), (2, 2, 1, 1)]
        for dr, dc, er, ec in dirs:
            nr, nc = r + dr, c + dc
            eye_r, eye_c = r + er, c + ec
            if not self.in_bounds(nr, nc):
                continue
            if piece.color == RED and nr < 5:
                continue
            if piece.color == BLACK and nr > 4:
                continue
            if self.board[eye_r][eye_c] is not None:
                continue
            target = self.board[nr][nc]
            if target is None or target.color != piece.color:
                moves.append((nr, nc))
        return moves

    def _horse_moves(self, r, c, piece):
        moves = []
        jumps = [
            (-2, -1, -1, 0), (-2, 1, -1, 0),
            (2, -1, 1, 0), (2, 1, 1, 0),
            (-1, -2, 0, -1), (-1, 2, 0, 1),
            (1, -2, 0, -1), (1, 2, 0, 1),
        ]
        for dr, dc, leg_r, leg_c in jumps:
            nr, nc = r + dr, c + dc
            lr, lc = r + leg_r, c + leg_c
            if not self.in_bounds(nr, nc):
                continue
            if self.board[lr][lc] is not None:
                continue
            target = self.board[nr][nc]
            if target is None or target.color != piece.color:
                moves.append((nr, nc))
        return moves

    def _rook_moves(self, r, c, piece):
        moves = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            while self.in_bounds(nr, nc):
                target = self.board[nr][nc]
                if target is None:
                    moves.append((nr, nc))
                else:
                    if target.color != piece.color:
                        moves.append((nr, nc))
                    break
                nr += dr
                nc += dc
        return moves

    def _cannon_moves(self, r, c, piece):
        moves = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            # Non-capture: move like rook until blocked
            while self.in_bounds(nr, nc):
                target = self.board[nr][nc]
                if target is None:
                    moves.append((nr, nc))
                    nr += dr
                    nc += dc
                else:
                    break
            # Capture: jump over first piece (screen), capture next enemy
            if self.in_bounds(nr, nc):
                # nr, nc is the screen position
                nr += dr
                nc += dc
                while self.in_bounds(nr, nc):
                    target = self.board[nr][nc]
                    if target is not None:
                        if target.color != piece.color:
                            moves.append((nr, nc))
                        break
                    nr += dr
                    nc += dc
        return moves

    def _pawn_moves(self, r, c, piece):
        moves = []
        if piece.color == RED:
            forward = -1
        else:
            forward = 1

        # Forward move
        nr, nc = r + forward, c
        if self.in_bounds(nr, nc):
            target = self.board[nr][nc]
            if target is None or target.color != piece.color:
                moves.append((nr, nc))

        # Sideways (only after crossing river)
        has_crossed = (piece.color == RED and r <= 4) or (piece.color == BLACK and r >= 5)
        if has_crossed:
            for dc in [-1, 1]:
                nr, nc = r, c + dc
                if self.in_bounds(nr, nc):
                    target = self.board[nr][nc]
                    if target is None or target.color != piece.color:
                        moves.append((nr, nc))
        return moves

    def _flying_general_check(self):
        """Check if the two generals are facing each other on an open file."""
        red_gen = self._find_general(RED)
        black_gen = self._find_general(BLACK)
        if red_gen is None or black_gen is None:
            return False
        rr, rc = red_gen
        br, bc = black_gen
        if rc != bc:
            return False
        # Check if any piece between them
        min_r, max_r = min(rr, br), max(rr, br)
        for r in range(min_r + 1, max_r):
            if self.board[r][rc] is not None:
                return False
        return True

    def _would_be_in_check(self, from_r, from_c, to_r, to_c, color):
        """Check if making this move would leave the player's general in check or
        cause a flying general situation."""
        # Simulate the move
        piece = self.board[from_r][from_c]
        captured = self.board[to_r][to_c]
        self.board[to_r][to_c] = piece
        self.board[from_r][from_c] = None

        in_check = self._is_in_check(color)

        # Restore
        self.board[from_r][from_c] = piece
        self.board[to_r][to_c] = captured

        return in_check

    def _is_in_check(self, color):
        """Check if the general of the given color is under attack."""
        gen_pos = self._find_general(color)
        if gen_pos is None:
            return False
        gr, gc = gen_pos
        opponent = BLACK if color == RED else RED

        # Check if any opponent piece can capture the general
        for r in range(ROWS):
            for c in range(COLS):
                piece = self.board[r][c]
                if piece is None or piece.color != opponent:
                    continue
                raw_moves = self._get_raw_moves(r, c)
                if (gr, gc) in raw_moves:
                    return True

        # Check flying general
        if self._flying_general_check():
            return True

        return False

    def get_legal_moves(self, r, c, color=None):
        """Get all legal moves for a piece at (r, c).
        If color is not specified, uses the current player."""
        if color is None:
            color = self.current_player
        piece = self.board[r][c]
        if piece is None or piece.color != color:
            return []
        raw_moves = self._get_raw_moves(r, c)
        legal = []
        for mr, mc in raw_moves:
            if not self._would_be_in_check(r, c, mr, mc, piece.color):
                legal.append((mr, mc))
        return legal

    def get_all_legal_moves(self, color=None):
        """Get all legal moves for the given color (default: current player)."""
        if color is None:
            color = self.current_player
        all_moves = []
        for r in range(ROWS):
            for c in range(COLS):
                piece = self.board[r][c]
                if piece is None or piece.color != color:
                    continue
                for mr, mc in self.get_legal_moves(r, c, color):
                    all_moves.append((r, c, mr, mc))
        return all_moves

    def make_move(self, from_r, from_c, to_r, to_c):
        """Execute a move. Returns True if successful."""
        piece = self.board[from_r][from_c]
        if piece is None or piece.color != self.current_player:
            return False
        legal = self.get_legal_moves(from_r, from_c)
        if (to_r, to_c) not in legal:
            return False

        captured = self.board[to_r][to_c]
        self.board[to_r][to_c] = piece
        self.board[from_r][from_c] = None
        self.move_history.append((from_r, from_c, to_r, to_c, piece, captured))

        # Track half-moves since last capture
        if captured is not None:
            self.half_moves_since_capture = 0
        else:
            self.half_moves_since_capture += 1

        # Check draw conditions
        if self._check_draw():
            self.game_over = True
            self.winner = None  # Draw
            self.current_player = BLACK if self.current_player == RED else RED
            return True

        # Check game end
        opponent = BLACK if self.current_player == RED else RED
        if not self.get_all_legal_moves(opponent):
            self.game_over = True
            if self._is_in_check(opponent):
                self.winner = self.current_player  # Checkmate
            else:
                self.winner = self.current_player  # Stalemate = loss in Chinese Chess

        self.current_player = opponent
        return True

    def _check_draw(self):
        """Check for automatic draw: insufficient material or 120 half-moves without capture."""
        if self.half_moves_since_capture >= 120:
            return True
        if self._insufficient_material():
            return True
        return False

    def _insufficient_material(self):
        """Check if neither side has attacking pieces (Rook, Horse, Cannon, Pawn)."""
        attacking = {ROOK, HORSE, CANNON, PAWN}
        red_has = False
        black_has = False
        for r in range(ROWS):
            for c in range(COLS):
                p = self.board[r][c]
                if p is None or p.piece_type not in attacking:
                    continue
                if p.color == RED:
                    red_has = True
                else:
                    black_has = True
        return not red_has and not black_has

    def undo_move(self):
        """Undo the last move. Returns True if successful."""
        if not self.move_history:
            return False
        from_r, from_c, to_r, to_c, piece, captured = self.move_history.pop()
        piece = self.board[to_r][to_c]
        self.board[from_r][from_c] = piece
        self.board[to_r][to_c] = captured
        self.current_player = RED if self.current_player == BLACK else BLACK
        self.game_over = False
        self.winner = None
        self.half_moves_since_capture = 0
        for i in range(len(self.move_history) - 1, -1, -1):
            if self.move_history[i][5] is not None:
                break
            self.half_moves_since_capture += 1
        return True

    def clone(self):
        """Create a deep copy of the game state."""
        return deepcopy(self)

    def is_check(self, color=None):
        """Check if the given color's general is in check."""
        if color is None:
            color = self.current_player
        return self._is_in_check(color)

    def is_checkmate(self, color=None):
        """Check if the given color is checkmated."""
        if color is None:
            color = self.current_player
        return self._is_in_check(color) and len(self.get_all_legal_moves(color)) == 0
