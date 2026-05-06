"""
Chinese Chess (Xiangqi) - GUI
Tkinter-based graphical interface with human vs AI gameplay.
"""

import tkinter as tk
from tkinter import messagebox, ttk
import subprocess
import threading
import time
from game import Game, RED, BLACK, ROWS, COLS
from ai import AI

CELL_SIZE = 64
MARGIN = 50
BOARD_W = (COLS - 1) * CELL_SIZE
BOARD_H = (ROWS - 1) * CELL_SIZE
CANVAS_W = BOARD_W + MARGIN * 2
CANVAS_H = BOARD_H + MARGIN * 2 + 30

BG_COLOR = '#F5DEB3'
LINE_COLOR = '#4A3728'
RED_COLOR = '#CC0000'
BLACK_COLOR = '#1A1A1A'
HIGHLIGHT_COLOR = '#FFD700'
LEGAL_MOVE_COLOR = '#90EE90'

BOARD_THEMES = {
    '经典 Classic': {'bg': '#F5DEB3', 'line': '#4A3728'},
    '木纹 Wood':   {'bg': '#DEB887', 'line': '#5C3317'},
    '青玉 Jade':   {'bg': '#C8E6C9', 'line': '#2E7D32'},
    '墨韵 Ink':    {'bg': '#EFEBE0', 'line': '#2C2C2C'},
}

PIECE_THEMES = {
    '经典 Classic': {'bg': '#FFF8DC', 'outline': '#8B7355'},
    '白玉 White Jade': {'bg': '#F5F5F0', 'outline': '#999999'},
    '红木 Rosewood':   {'bg': '#F4E4D0', 'outline': '#8B4513'},
}


class ChessGUI:
    def __init__(self):
        self.game = Game()
        self.ai = AI(color=BLACK, difficulty=3)
        self.player_color = RED
        self.ai_color = BLACK

        self.selected = None  # (row, col) of selected piece
        self.legal_moves = []
        self.ai_thinking = False

        self.last_move = None  # (from_r, from_c, to_r, to_c, piece, was_captured)

        self.board_theme = '经典 Classic'
        self.piece_theme = '经典 Classic'

        self.root = tk.Tk()
        self.root.title('中国象棋 Chinese Chess')
        self.root.geometry(f'{CANVAS_W + 30}x{CANVAS_H + 100}')

        # Scrollbar
        scrollbar = tk.Scrollbar(self.root)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # Scrollable canvas
        self.scroll_canvas = tk.Canvas(self.root, yscrollcommand=scrollbar.set,
                                       highlightthickness=0)
        self.scroll_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.scroll_canvas.yview)

        # Main frame inside scrollable canvas
        main_frame = tk.Frame(self.scroll_canvas)
        self.scroll_canvas.create_window((0, 0), window=main_frame, anchor=tk.NW)

        def on_frame_configure(event):
            self.scroll_canvas.configure(scrollregion=self.scroll_canvas.bbox('all'))
        main_frame.bind('<Configure>', on_frame_configure)

        def on_mousewheel(event):
            # Route scroll to notation text if cursor is over it
            widget = self.root.winfo_containing(event.x_root, event.y_root)
            if (self.notation_visible and widget is not None
                    and widget.winfo_toplevel() == self.notation_text.winfo_toplevel()
                    and str(widget) == str(self.notation_text)):
                target = self.notation_text
            else:
                target = self.scroll_canvas

            if event.num == 4:
                target.yview_scroll(-1, 'units')
            elif event.num == 5:
                target.yview_scroll(1, 'units')
            else:
                delta = event.delta
                if abs(delta) >= 120:
                    delta = delta / 120
                elif delta:
                    delta = delta / abs(delta)
                else:
                    return
                target.yview_scroll(int(-1 * delta), 'units')
        self.root.bind_all('<MouseWheel>', on_mousewheel)
        self.root.bind_all('<Button-4>', on_mousewheel)
        self.root.bind_all('<Button-5>', on_mousewheel)

        # Canvas for board
        self.canvas = tk.Canvas(main_frame, width=CANVAS_W, height=CANVAS_H,
                                bg=BG_COLOR, highlightthickness=0)
        self.canvas.pack(padx=10, pady=10)
        self.canvas.bind('<Button-1>', self.on_click)

        # Info bar
        self.info_frame = tk.Frame(main_frame)
        self.info_frame.pack(fill=tk.X, pady=5)

        self.status_label = tk.Label(self.info_frame, text='红方先行 (Red moves first)',
                                     font=('Arial', 14))
        self.status_label.pack(side=tk.LEFT, padx=10)

        # Buttons
        btn_frame = tk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=5)

        tk.Button(btn_frame, text='新游戏 (New Game)', command=self.new_game,
                  font=('Arial', 12), padx=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text='悔棋 (Undo)', command=self.undo_move,
                  font=('Arial', 12), padx=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text='换边 (Switch Side)', command=self.switch_side,
                  font=('Arial', 12), padx=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text='棋谱 (Record)', command=self.toggle_notation_panel,
                  font=('Arial', 12), padx=10).pack(side=tk.LEFT, padx=5)
        tk.Button(btn_frame, text='棋子棋盘 (Style)', command=self.show_style_dialog,
                  font=('Arial', 12), padx=10).pack(side=tk.LEFT, padx=5)

        # Difficulty selector
        tk.Label(btn_frame, text='  难度:', font=('Arial', 12)).pack(side=tk.LEFT)
        self.diff_var = tk.IntVar(value=3)
        diff_combo = ttk.Combobox(btn_frame, textvariable=self.diff_var,
                                  values=[1, 2, 3, 4, 5], width=3, state='readonly')
        diff_combo.pack(side=tk.LEFT, padx=5)
        diff_combo.bind('<<ComboboxSelected>>', self.on_difficulty_change)

        # Notation panel (hidden by default)
        self.notation_visible = False
        notation_frame = tk.Frame(main_frame)
        notation_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        notation_frame.pack_forget()

        tk.Label(notation_frame, text='棋谱 Game Record',
                 font=('楷体', 13, 'bold'), fg='#4A3728').pack(anchor=tk.W, padx=5)

        text_frame = tk.Frame(notation_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)

        self.notation_text = tk.Text(text_frame, font=('楷体', 13),
                                      fg='#333', bg='#FFFEF5', wrap=tk.WORD,
                                      padx=8, pady=5, height=10)
        self.notation_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        notation_scroll = tk.Scrollbar(text_frame, command=self.notation_text.yview)
        notation_scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.notation_text.config(yscrollcommand=notation_scroll.set)

        self.notation_frame = notation_frame

        self.draw_board()
        self.update_status()

        self.root.mainloop()

    @property
    def flipped(self):
        return self.player_color == BLACK

    def _to_display(self, r, c):
        if self.flipped:
            return 9 - r, 8 - c
        return r, c

    def _from_display(self, dr, dc):
        return self._to_display(dr, dc)

    def draw_board(self):
        self.canvas.delete('all')

        theme = BOARD_THEMES[self.board_theme]
        self.canvas.config(bg=theme['bg'])

        # Draw grid lines (board lines don't change with flip)
        for r in range(ROWS):
            y = MARGIN + r * CELL_SIZE
            self.canvas.create_line(MARGIN, y, MARGIN + BOARD_W, y,
                                    fill=theme['line'], width=1)

        for c in range(COLS):
            x = MARGIN + c * CELL_SIZE
            if c == 0 or c == COLS - 1:
                self.canvas.create_line(x, MARGIN, x, MARGIN + BOARD_H,
                                        fill=theme['line'], width=1)
            else:
                self.canvas.create_line(x, MARGIN, x, MARGIN + 4 * CELL_SIZE,
                                        fill=theme['line'], width=1)
                self.canvas.create_line(x, MARGIN + 5 * CELL_SIZE, x, MARGIN + BOARD_H,
                                        fill=theme['line'], width=1)

        # Draw palace diagonals (at logical positions, unchanged)
        x1, y1 = MARGIN + 3 * CELL_SIZE, MARGIN
        x2, y2 = MARGIN + 5 * CELL_SIZE, MARGIN + 2 * CELL_SIZE
        self.canvas.create_line(x1, y1, x2, y2, fill=theme['line'], width=1)
        self.canvas.create_line(x2, y1, x1, y2, fill=theme['line'], width=1)

        x1, y1 = MARGIN + 3 * CELL_SIZE, MARGIN + 7 * CELL_SIZE
        x2, y2 = MARGIN + 5 * CELL_SIZE, MARGIN + 9 * CELL_SIZE
        self.canvas.create_line(x1, y1, x2, y2, fill=theme['line'], width=1)
        self.canvas.create_line(x2, y1, x1, y2, fill=theme['line'], width=1)

        # River text
        river_y = MARGIN + 4.5 * CELL_SIZE
        self.canvas.create_text(MARGIN + BOARD_W * 0.25, river_y,
                                text='楚  河', font=('楷体', 22, 'bold'),
                                fill=theme['line'])
        self.canvas.create_text(MARGIN + BOARD_W * 0.75, river_y,
                                text='汉  界', font=('楷体', 22, 'bold'),
                                fill=theme['line'])

        # Column labels
        self._draw_column_labels()

        # Draw pieces at display positions
        for r in range(ROWS):
            for c in range(COLS):
                piece = self.game.board[r][c]
                if piece is not None:
                    dr, dc = self._to_display(r, c)
                    x = MARGIN + dc * CELL_SIZE
                    y = MARGIN + dr * CELL_SIZE
                    self._draw_piece(x, y, piece)

        # Highlight last move
        if self.last_move is not None:
            fr, fc, tr, tc, _, was_captured = self.last_move
            dfr, dfc = self._to_display(fr, fc)
            dtr, dtc = self._to_display(tr, tc)
            fx = MARGIN + dfc * CELL_SIZE
            fy = MARGIN + dfr * CELL_SIZE
            tx = MARGIN + dtc * CELL_SIZE
            ty = MARGIN + dtr * CELL_SIZE
            self.canvas.create_rectangle(fx - 28, fy - 28, fx + 28, fy + 28,
                                         fill='', outline='#4682B4', width=3)
            outline_color = '#DC143C' if was_captured else '#228B22'
            self.canvas.create_rectangle(tx - 28, ty - 28, tx + 28, ty + 28,
                                         fill='', outline=outline_color, width=3)

        # Highlight selected piece
        if self.selected is not None:
            sr, sc = self.selected
            dsr, dsc = self._to_display(sr, sc)
            x = MARGIN + dsc * CELL_SIZE
            y = MARGIN + dsr * CELL_SIZE
            self.canvas.create_rectangle(x - 28, y - 28, x + 28, y + 28,
                                         outline=HIGHLIGHT_COLOR, width=3)

        # Show legal move indicators at display positions
        for mr, mc in self.legal_moves:
            dmr, dmc = self._to_display(mr, mc)
            x = MARGIN + dmc * CELL_SIZE
            y = MARGIN + dmr * CELL_SIZE
            piece = self.game.board[mr][mc]
            if piece is not None:
                self.canvas.create_oval(x - 28, y - 28, x + 28, y + 28,
                                        outline='red', width=2, dash=(5, 3))
            else:
                rad = 8
                self.canvas.create_oval(x - rad, y - rad, x + rad, y + rad,
                                        fill=LEGAL_MOVE_COLOR, outline='')

    def _draw_piece(self, x, y, piece):
        """Draw a single piece on the canvas."""
        ptheme = PIECE_THEMES[self.piece_theme]
        # Piece circle
        r = 26
        self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                fill=ptheme['bg'], outline=ptheme['outline'], width=2)
        # Inner circle
        self.canvas.create_oval(x - r + 4, y - r + 4, x + r - 4, y + r - 4,
                                outline=ptheme['outline'], width=1)
        # Character
        color = RED_COLOR if piece.color == RED else BLACK_COLOR
        self.canvas.create_text(x, y, text=piece.char(),
                                font=('楷体', 24, 'bold'), fill=color)

    def _draw_column_labels(self):
        """Draw column numbers at top and bottom of the board."""
        red_nums = ['', '一', '二', '三', '四', '五', '六', '七', '八', '九']
        theme = BOARD_THEMES[self.board_theme]
        label_font = ('楷体', 13, 'bold')

        top_is_red = self.flipped
        top_y = 13
        bottom_y = MARGIN + BOARD_H + 38

        for dc in range(COLS):
            x = MARGIN + dc * CELL_SIZE

            # Top labels (for the player sitting at the top)
            if top_is_red:
                # Red at top: Chinese 一～九 from Red's right (screen left) to left
                text = red_nums[dc + 1]
            else:
                # Black at top: Arabic 1～9 from Black's right (screen left) to left
                text = str(dc + 1)
            self.canvas.create_text(x, top_y, text=text,
                                    font=label_font, fill=theme['line'])

            # Bottom labels (for the player sitting at the bottom)
            if top_is_red:
                # Black at bottom: Arabic 1～9 from Black's right (screen right) to left
                text = str(9 - dc)
            else:
                # Red at bottom: Chinese 一～九 from Red's right (screen right) to left
                text = red_nums[9 - dc]
            self.canvas.create_text(x, bottom_y, text=text,
                                    font=label_font, fill=theme['line'])

    def on_click(self, event):
        if self.ai_thinking:
            return
        if self.game.game_over:
            return
        if self.game.current_player != self.player_color:
            return

        # Convert click to display coordinates first
        dcol = round((event.x - MARGIN) / CELL_SIZE)
        drow = round((event.y - MARGIN) / CELL_SIZE)

        # Convert display coordinates to logical coordinates
        row, col = self._from_display(drow, dcol)

        if not self.game.in_bounds(row, col):
            return

        clicked_piece = self.game.board[row][col]

        if self.selected is None:
            # Select a piece
            if clicked_piece is not None and clicked_piece.color == self.player_color:
                self.selected = (row, col)
                self.legal_moves = self.game.get_legal_moves(row, col)
                self._play_sfx('Tink')
            else:
                self.selected = None
                self.legal_moves = []
        else:
            # Try to move the selected piece
            if (row, col) in self.legal_moves:
                sr, sc = self.selected
                self._execute_player_move(sr, sc, row, col)
                return
            elif clicked_piece is not None and clicked_piece.color == self.player_color:
                # Select a different piece
                self.selected = (row, col)
                self.legal_moves = self.game.get_legal_moves(row, col)
            else:
                self.selected = None
                self.legal_moves = []

        self.draw_board()
        self.update_status()

    def _execute_player_move(self, from_r, from_c, to_r, to_c):
        """Execute a player move and trigger AI response."""
        success = self.game.make_move(from_r, from_c, to_r, to_c)
        if not success:
            return

        self._play_sfx('Pop')

        # Record last move
        fr, fc, tr, tc, piece, captured = self.game.move_history[-1]
        self.last_move = (fr, fc, tr, tc, piece, captured is not None)

        # Record position for AI learning
        self.ai.record_position(self.game, self.ai.evaluate(self.game))

        self.selected = None
        self.legal_moves = []
        self.draw_board()
        self._trigger_effects()
        self._update_notation_panel()
        self.update_status()

        if self.game.game_over:
            self._handle_game_end()
            return

        # Trigger AI move
        if self.game.current_player == self.ai_color:
            self._schedule_ai_move()

    def _schedule_ai_move(self):
        """Schedule the AI to make a move (runs in a thread to avoid freezing GUI)."""
        self.ai_thinking = True
        self.ai_start_time = time.time()
        self.status_label.config(text='电脑思考中... (AI thinking...)')
        thread = threading.Thread(target=self._ai_move_thread, daemon=True)
        thread.start()
        # Poll for completion
        self.root.after(80, self._check_ai_thread, thread)

    def _ai_move_thread(self):
        """Thread function for AI move computation."""
        self.ai_best_move = None
        game_copy = self.game.clone()
        self.ai_best_move = self.ai.get_move(game_copy)

    def _check_ai_thread(self, thread):
        """Check if AI thread has finished, with minimum think time for consistency."""
        if thread.is_alive():
            self.root.after(80, self._check_ai_thread, thread)
            return

        elapsed = time.time() - self.ai_start_time
        min_think = 0.65
        if elapsed < min_think:
            self.root.after(int((min_think - elapsed) * 1000), self._execute_ai_move)
        else:
            self._execute_ai_move()

    def _execute_ai_move(self):
        """Execute the AI's chosen move."""
        self.ai_thinking = False

        if self.ai_best_move is None:
            self.update_status()
            return

        fr, fc, tr, tc = self.ai_best_move

        # Record position for learning
        self.ai.record_position(self.game, self.ai.evaluate(self.game))

        self.game.make_move(fr, fc, tr, tc)

        self._play_sfx('Pop')

        # Record last move
        fr2, fc2, tr2, tc2, piece, captured = self.game.move_history[-1]
        self.last_move = (fr2, fc2, tr2, tc2, piece, captured is not None)

        self.draw_board()
        self._trigger_effects()
        self._update_notation_panel()
        self.update_status()

        if self.game.game_over:
            self._handle_game_end()

    def _handle_game_end(self):
        """Handle end of game: declare winner and trigger AI learning."""
        if self.game.winner == self.player_color:
            result = '你赢了！(You win!)'
            self.ai.learn_from_game('loss')
        elif self.game.winner == self.ai_color:
            result = '电脑赢了！(AI wins!)'
            self.ai.learn_from_game('win')
        else:
            result = '平局！(Draw!)'
            self.ai.learn_from_game('draw')

        self.status_label.config(text=result)
        self.root.after(900, lambda: messagebox.showinfo('游戏结束 Game Over', result))

    def new_game(self):
        """Start a new game."""
        self.game = Game()
        self.ai.reset_game()
        self.selected = None
        self.legal_moves = []
        self.last_move = None
        self.ai_thinking = False
        self.draw_board()
        self._update_notation_panel()
        self.update_status()

        # If AI goes first (player is black)
        if self.player_color == BLACK:
            self._schedule_ai_move()

    def undo_move(self):
        """Undo the last move (undo both player and AI move)."""
        if self.ai_thinking:
            return
        if self.game.game_over:
            self.game.undo_move()
        elif len(self.game.move_history) >= 2:
            self.game.undo_move()
            self.game.undo_move()
        elif len(self.game.move_history) == 1 and self.player_color == BLACK:
            self.game.undo_move()

        # Update last_move from remaining history
        if self.game.move_history:
            fr, fc, tr, tc, piece, captured = self.game.move_history[-1]
            self.last_move = (fr, fc, tr, tc, piece, captured is not None)
        else:
            self.last_move = None

        self.selected = None
        self.legal_moves = []
        self.draw_board()
        self._update_notation_panel()
        self.update_status()

    def switch_side(self):
        """Switch the player's color and flip the board."""
        if self.ai_thinking:
            return
        if self.game.move_history:
            if not messagebox.askyesno('换边 Switch Side',
                                       '换边将开始新游戏，确定吗？\nSwitching sides will start a new game. Continue?'):
                return

        self.player_color = BLACK if self.player_color == RED else RED
        self.ai_color = RED if self.ai_color == BLACK else BLACK
        self.ai.color = self.ai_color

        if self.game.move_history:
            self.new_game()
            return

        self.selected = None
        self.legal_moves = []
        self.draw_board()
        self.update_status()

        if self.player_color == BLACK:
            self._schedule_ai_move()

    def _move_to_notation(self, fr, fc, tr, tc, piece):
        """Convert a move to Chinese chess notation."""
        red_nums = ['零', '一', '二', '三', '四', '五', '六', '七', '八', '九']
        piece_char = piece.char()

        if piece.color == RED:
            col_name = red_nums[9 - fc]
            target_col = red_nums[9 - tc]
            steps = fr - tr
            num_str = lambda n: red_nums[n]
        else:
            col_name = str(fc + 1)
            target_col = str(tc + 1)
            steps = tr - fr
            num_str = lambda n: str(n)

        if tr == fr:
            action = '平'
            suffix = target_col
        elif steps > 0:
            action = '进'
            if piece.piece_type in ('horse', 'advisor', 'elephant'):
                suffix = target_col
            else:
                suffix = num_str(abs(steps))
        else:
            action = '退'
            if piece.piece_type in ('horse', 'advisor', 'elephant'):
                suffix = target_col
            else:
                suffix = num_str(abs(steps))

        return f'{piece_char}{col_name}{action}{suffix}'

    def toggle_notation_panel(self):
        """Toggle the real-time notation panel."""
        if self.notation_visible:
            self.notation_frame.pack_forget()
            self.notation_visible = False
        else:
            self.notation_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0),
                                     before=self.info_frame)
            self.notation_visible = True
            self._update_notation_panel()

    def _update_notation_panel(self):
        """Refresh the notation panel content."""
        if not self.notation_visible:
            return

        self.notation_text.config(state=tk.NORMAL)
        self.notation_text.delete('1.0', tk.END)

        history = self.game.move_history
        if not history:
            self.notation_text.insert('1.0', '暂无走子记录。')
            self.notation_text.config(state=tk.DISABLED)
            return

        lines = []
        move_num = 1
        i = 0
        while i < len(history):
            fr1, fc1, tr1, tc1, p1, cap1 = history[i]
            move1 = self._move_to_notation(fr1, fc1, tr1, tc1, p1)
            if cap1:
                move1 += ' 吃'
            if i + 1 < len(history):
                fr2, fc2, tr2, tc2, p2, cap2 = history[i + 1]
                move2 = self._move_to_notation(fr2, fc2, tr2, tc2, p2)
                if cap2:
                    move2 += ' 吃'
                lines.append(f'{move_num:3d}.  {move1:<10s}  {move2}')
                i += 2
            else:
                lines.append(f'{move_num:3d}.  {move1}')
                i += 1
            move_num += 1

        self.notation_text.insert('1.0', '\n'.join(lines))
        self.notation_text.config(state=tk.DISABLED)
        self.notation_text.see(tk.END)

    def on_difficulty_change(self, event=None):
        """Handle difficulty level change."""
        level = self.diff_var.get()
        self.ai.set_difficulty(level)
        labels = {1: '入门', 2: '初级', 3: '中级', 4: '高级', 5: '大师'}
        self.status_label.config(text=f'难度已设为 {labels.get(level, level)} '
                                      f'(Difficulty: {level})')
        self.root.after(2000, self.update_status)

    def show_style_dialog(self):
        """Show a dialog for selecting board and piece styles."""
        win = tk.Toplevel(self.root)
        win.title('棋子棋盘样式 Style')
        win.geometry('520x420')
        win.configure(bg='#FFFEF5')
        win.resizable(False, False)

        tk.Label(win, text='选择棋子棋盘样式', font=('楷体', 18, 'bold'),
                 bg='#FFFEF5', fg='#4A3728').pack(pady=(15, 5))
        tk.Label(win, text='Choose Board & Piece Style', font=('Arial', 11),
                 bg='#FFFEF5', fg='#888').pack(pady=(0, 15))

        # Notebook for tabs
        notebook = ttk.Notebook(win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=20)

        # === Board theme tab ===
        board_frame = tk.Frame(notebook, bg='#FFFEF5')
        notebook.add(board_frame, text='棋盘 Board')

        tk.Label(board_frame, text='选择棋盘主题', font=('Arial', 12, 'bold'),
                 bg='#FFFEF5').pack(anchor=tk.W, padx=15, pady=(15, 10))

        self._board_var = tk.StringVar(value=self.board_theme)
        for name, colors in BOARD_THEMES.items():
            f = tk.Frame(board_frame, bg='#FFFEF5')
            f.pack(fill=tk.X, padx=20, pady=3)
            rb = tk.Radiobutton(f, text=name, variable=self._board_var,
                                value=name, font=('Arial', 12),
                                bg='#FFFEF5', anchor=tk.W,
                                command=self._preview_board)
            rb.pack(side=tk.LEFT)
            preview = tk.Canvas(f, width=50, height=24,
                                bg=colors['bg'], highlightthickness=1,
                                highlightbackground=colors['line'])
            preview.pack(side=tk.RIGHT, padx=5)

        # === Piece theme tab ===
        piece_frame = tk.Frame(notebook, bg='#FFFEF5')
        notebook.add(piece_frame, text='棋子 Pieces')

        tk.Label(piece_frame, text='选择棋子样式', font=('Arial', 12, 'bold'),
                 bg='#FFFEF5').pack(anchor=tk.W, padx=15, pady=(15, 10))

        self._piece_var = tk.StringVar(value=self.piece_theme)
        for name, colors in PIECE_THEMES.items():
            f = tk.Frame(piece_frame, bg='#FFFEF5')
            f.pack(fill=tk.X, padx=20, pady=3)
            rb = tk.Radiobutton(f, text=name, variable=self._piece_var,
                                value=name, font=('Arial', 12),
                                bg='#FFFEF5', anchor=tk.W)
            rb.pack(side=tk.LEFT)
            preview = tk.Canvas(f, width=40, height=40,
                                bg='#FFFEF5', highlightthickness=0)
            preview.create_oval(5, 7, 35, 37,
                                fill=colors['bg'], outline=colors['outline'], width=2)
            preview.create_oval(9, 11, 31, 33,
                                outline=colors['outline'], width=1)
            preview.create_text(20, 20, text='車',
                                font=('楷体', 16, 'bold'), fill=RED_COLOR)
            preview.pack(side=tk.RIGHT, padx=5)

        # === Buttons ===
        btn_f = tk.Frame(win, bg='#FFFEF5')
        btn_f.pack(fill=tk.X, padx=20, pady=15)

        def apply_style():
            self.board_theme = self._board_var.get()
            self.piece_theme = self._piece_var.get()
            self.draw_board()
            win.destroy()

        tk.Button(btn_f, text='确定 Apply', command=apply_style,
                  font=('Arial', 12, 'bold'), padx=20, bg='#E8D5B0').pack(side=tk.RIGHT, padx=5)
        tk.Button(btn_f, text='取消 Cancel', command=win.destroy,
                  font=('Arial', 12), padx=20).pack(side=tk.RIGHT, padx=5)

    def _preview_board(self):
        """Live preview of board theme change."""
        self.board_theme = self._board_var.get()
        self.draw_board()

    def _play_sound(self, text):
        """Play a spoken sound effect using macOS Mandarin voice."""
        try:
            subprocess.Popen(['say', '-v', 'Tingting', '-r', '170', text],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _play_sfx(self, sound):
        """Play a system sound effect (Tink.aiff or Pop.aiff)."""
        path = f'/System/Library/Sounds/{sound}.aiff'
        try:
            subprocess.Popen(['afplay', path],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _show_animation(self, text, color='#CC0000'):
        """Show a zooming text animation at the center of the board."""
        cx = MARGIN + BOARD_W / 2
        cy = MARGIN + BOARD_H / 2
        tag = 'anim_text'

        self.canvas.delete(tag)
        self.canvas.create_text(cx, cy, text=text, font=('楷体', 50, 'bold'),
                                fill=color, tags=tag)

        def grow(size, step):
            def _step():
                try:
                    self.canvas.itemconfig(tag, font=('楷体', size, 'bold'))
                except tk.TclError:
                    return
                if step < 3:
                    self.root.after(150, grow(size + 15, step + 1))
                else:
                    self.root.after(200, lambda: self.canvas.delete(tag))
            return _step

        self.root.after(150, grow(65, 1))

    def _trigger_effects(self):
        """Trigger animation and sound for checkmate, checks, or captures."""
        if self.last_move is None:
            return

        was_captured = self.last_move[5]
        loser = self.game.current_player
        is_game_over_win = (self.game.game_over and self.game.winner is not None)
        in_check = self.game.is_check(loser) if not is_game_over_win else False

        if is_game_over_win:
            self._show_animation('绝杀', '#8B00FF')
            self._play_sound('绝杀！')
        elif in_check:
            self._show_animation('将军', '#DC143C')
            self._play_sound('将军！')
        elif was_captured:
            self._show_animation('吃', '#FF6600')
            self._play_sound('吃！')

    def update_status(self):
        """Update the status label."""
        if self.game.game_over:
            return
        if self.game.current_player == RED:
            turn_text = '红方 (Red)'
        else:
            turn_text = '黑方 (Black)'

        player_side = '红方' if self.player_color == RED else '黑方'
        check_text = ''
        if self.game.is_check():
            check_text = ' - 将军！(Check!)'

        self.status_label.config(text=f'{turn_text}走棋  |  你是{player_side}{check_text}')


if __name__ == '__main__':
    ChessGUI()
