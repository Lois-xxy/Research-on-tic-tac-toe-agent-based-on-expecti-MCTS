#速度优化
#300-124s胜率9
import math
import random
import time

# --- 全局金字塔物理偏移定义 ---
GRID_OFFSETS = {
    0: (0, 0),  # 底层左 (Level 3)
    1: (4, 0),  # 底层中 (Level 3)
    2: (8, 0),  # 底层右 (Level 3)
    3: (2, 4),  # 中层左 (Level 2)
    4: (6, 4),  # 中层右 (Level 2)
    5: (4, 8)   # 顶层 (Level 1)
}

# 物理棋格的存在图
VALID_PHYSICAL_CELLS = {}
for gid, (x_off, y_off) in GRID_OFFSETS.items():
    for r in range(4):
        for c in range(4):
            px = x_off + c
            py = y_off + (3 - r)
            VALID_PHYSICAL_CELLS[(px, py)] = (gid, r, c)


class PyramidBoard:
    def __init__(self):
        # 【极致优化 1】采用原生 Python 二维列表，彻底消除 NumPy 在小切片上的巨大开销
        self.grid = [[0] * 13 for _ in range(13)]
        self.current_player = 1
        self.total_moves = 0
        self.winner_cache = 0  
        self.history = []  # 记录格式: (player, action, (px, py), success, old_cache)

    def clone(self):
        new_board = PyramidBoard()
        new_board.grid = [row[:] for row in self.grid] # 原生快速拷贝
        new_board.current_player = self.current_player
        new_board.total_moves = self.total_moves
        new_board.winner_cache = self.winner_cache
        new_board.history = list(self.history)
        return new_board

    def get_valid_moves(self, prune=True):
        valid_moves = []
        for (px, py), (gid, r, c) in VALID_PHYSICAL_CELLS.items():
            if self.grid[px][py] == 0:
                valid_moves.append((gid, r, c))
                
        if prune and self.total_moves > 0:
            # 寻找非 0 的坐标
            occupied = []
            for x in range(13):
                for y in range(13):
                    if self.grid[x][y] != 0:
                        occupied.append((x, y))
            
            mask = set()
            for px, py in occupied:
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        if 0 <= px+dx < 13 and 0 <= py+dy < 13:
                            mask.add((px+dx, py+dy))
            
            pruned_moves = []
            for m in valid_moves:
                gid, r, c = m
                px = GRID_OFFSETS[gid][0] + c
                py = GRID_OFFSETS[gid][1] + (3 - r)
                if (px, py) in mask:
                    pruned_moves.append(m)
            if pruned_moves: 
                return pruned_moves
        return valid_moves

    def make_move(self, action, stochastic=True):
        gid, r, c = action
        x_off, y_off = GRID_OFFSETS[gid]
        px_intent = x_off + c
        py_intent = y_off + (3 - r)
        px_target, py_target = px_intent, py_intent
        
        if stochastic and random.random() < 0.5:
            offsets = [(-1,-1), (-1,0), (-1,1), (0,-1), (0,1), (1,-1), (1,0), (1,1)]
            dx, dy = random.choice(offsets)
            px_target = px_intent + dx
            py_target = py_intent + dy

        success = False
        old_cache = self.winner_cache
        
        if (px_target, py_target) in VALID_PHYSICAL_CELLS:
            if self.grid[px_target][py_target] == 0:
                self.grid[px_target][py_target] = self.current_player
                self.total_moves += 1
                success = True
                self.winner_cache = self.check_win_fast(px_target, py_target)

        self.history.append((self.current_player, action, (px_target, py_target), success, old_cache))
        self.current_player *= -1
        return success

    def undo_move(self):
        if not self.history: return
        player, action, (px_target, py_target), success, old_cache = self.history.pop()
        self.current_player = player
        self.winner_cache = old_cache
        if success:
            self.grid[px_target][py_target] = 0
            self.total_moves -= 1

    def check_win_fast(self, last_x, last_y, player_to_check=None):
        """【极致优化 1】纯原生 Python 列表比较，比 NumPy 效率高出数倍"""
        p = player_to_check if player_to_check is not None else self.grid[last_x][last_y]
        if p == 0: return 0

        # 1. 行 4 连
        for start_x in range(max(0, last_x - 3), min(10, last_x + 1)):
            # 临时修改用于探测
            if player_to_check is not None:
                original = self.grid[last_x][last_y]
                self.grid[last_x][last_y] = p
                is_win = (self.grid[start_x][last_y] == p and 
                          self.grid[start_x+1][last_y] == p and 
                          self.grid[start_x+2][last_y] == p and 
                          self.grid[start_x+3][last_y] == p)
                self.grid[last_x][last_y] = original
                if is_win: return p
            else:
                if (self.grid[start_x][last_y] == p and 
                    self.grid[start_x+1][last_y] == p and 
                    self.grid[start_x+2][last_y] == p and 
                    self.grid[start_x+3][last_y] == p):
                    return p

        # 2. 列 4 连跨界
        for start_y in range(max(0, last_y - 3), min(10, last_y + 1)):
            if player_to_check is not None:
                original = self.grid[last_x][last_y]
                self.grid[last_x][last_y] = p
                is_win = (self.grid[last_x][start_y] == p and 
                          self.grid[last_x][start_y+1] == p and 
                          self.grid[last_x][start_y+2] == p and 
                          self.grid[last_x][start_y+3] == p)
                self.grid[last_x][last_y] = original
            else:
                is_win = (self.grid[last_x][start_y] == p and 
                          self.grid[last_x][start_y+1] == p and 
                          self.grid[last_x][start_y+2] == p and 
                          self.grid[last_x][start_y+3] == p)
                
            if is_win:
                y_indices = set(range(start_y, start_y+4))
                if (3 in y_indices and 4 in y_indices) or (7 in y_indices and 8 in y_indices):
                    return p

        # 3. 斜率 1 (5 连)
        for i in range(5):
            start_x, start_y = last_x - i, last_y - i
            if 0 <= start_x <= 8 and 0 <= start_y <= 8:
                if player_to_check is not None:
                    original = self.grid[last_x][last_y]
                    self.grid[last_x][last_y] = p
                    is_win = all(self.grid[start_x+k][start_y+k] == p for k in range(5))
                    self.grid[last_x][last_y] = original
                    if is_win: return p
                else:
                    if all(self.grid[start_x+k][start_y+k] == p for k in range(5)):
                        return p

        # 4. 斜率 -1 (5 连)
        for i in range(5):
            start_x, start_y = last_x - i, last_y + i
            if 0 <= start_x <= 8 and 4 <= start_y <= 12:
                if player_to_check is not None:
                    original = self.grid[last_x][last_y]
                    self.grid[last_x][last_y] = p
                    is_win = all(self.grid[start_x+k][start_y-k] == p for k in range(5))
                    self.grid[last_x][last_y] = original
                    if is_win: return p
                else:
                    if all(self.grid[start_x+k][start_y-k] == p for k in range(5)):
                        return p

        return 0

    def check_win(self):
        return self.winner_cache

    def get_critical_moves(self):
        win_moves, block_moves = [], []
        p = self.current_player
        
        empty_cells = []
        for (px, py), (gid, r, c) in VALID_PHYSICAL_CELLS.items():
            if self.grid[px][py] == 0:
                empty_cells.append((px, py, gid, r, c))
                
        if self.total_moves > 0:
            neighborhood = set()
            for x in range(13):
                for y in range(13):
                    if self.grid[x][y] != 0:
                        for dx in range(-4, 5):
                            for dy in range(-4, 5):
                                neighborhood.add((x+dx, y+dy))
            empty_cells = [item for item in empty_cells if (item[0], item[1]) in neighborhood]

        for px, py, gid, r, c in empty_cells:
            if self.check_win_fast(px, py, player_to_check=p) == p: win_moves.append((gid, r, c))
            if self.check_win_fast(px, py, player_to_check=-p) == -p: block_moves.append((gid, r, c))

        return win_moves, block_moves

    def heuristic_eval(self):
        win = self.winner_cache
        if win != 0: return float(win)
        win_m, block_m = self.get_critical_moves()
        score = 0.0
        if win_m: score += 0.7
        if block_m: score -= 0.7
        return max(-0.9, min(0.9, score))


class MCTSNode:
    def __init__(self, state, parent=None, move=None):
        self.state = state
        self.parent = parent
        self.move = move
        self.children = {}
        self.visits = 0
        self.value_sum = 0.0
        self.rave_visits = 0
        self.rave_value_sum = 0.0
        self.h_score = state.heuristic_eval() * state.current_player * -1
        self.untried_moves = state.get_valid_moves(prune=True)
        random.shuffle(self.untried_moves)
        
        # 【极致优化 2】缓存 UCB 计算值，并记录最后一次计算时的 visits 快照
        self.ucb_score_cache = float('inf')
        self.last_parent_visits = -1
        self.last_self_visits = -1

    def get_ucb_rave_score(self, b=80):
        if self.visits == 0: return float('inf')
        
        # 【极致优化 2】如果父子访问次数没有更新，直接读取缓存，省去高频 log 和 sqrt 计算
        if self.parent and self.parent.visits == self.last_parent_visits and self.visits == self.last_self_visits:
            return self.ucb_score_cache
            
        q_val = self.value_sum / self.visits
        uct = q_val + 1.41 * math.sqrt(math.log(self.parent.visits) / self.visits)
        rave_val = self.rave_value_sum / self.rave_visits if self.rave_visits > 0 else q_val
        beta = math.sqrt(b / (3 * self.parent.visits + b))
        prog_bias = self.h_score / (self.visits + 1)
        
        self.ucb_score_cache = (1 - beta) * uct + beta * rave_val + prog_bias
        self.last_parent_visits = self.parent.visits
        self.last_self_visits = self.visits
        
        return self.ucb_score_cache


class ExpectiMCTS:
    def __init__(self, sims=300, depth=10):
        self.sims = sims
        self.depth = depth

    def search(self, root_state):
        win_m, block_m = root_state.get_critical_moves()
        if win_m: return win_m[0]
        if block_m: return block_m[0]

        root = MCTSNode(root_state.clone())
        for _ in range(self.sims):
            node = root
            while not node.untried_moves and node.children:
                node = max(node.children.values(), key=lambda c: c.get_ucb_rave_score())
            if node.untried_moves:
                move = node.untried_moves.pop()
                st = node.state.clone()
                st.make_move(move, stochastic=True)
                child = MCTSNode(st, parent=node, move=move)
                node.children[move] = child
                node = child
            
            val, rollout_moves = self.rollout(node.state)
            self.backpropagate(node, val, rollout_moves)
            
        return max(root.children.items(), key=lambda x: x[1].visits)[0]

    def rollout(self, board):
        p = board.current_player
        move_history = set()
        moves_made = 0
        
        for _ in range(self.depth):
            if board.check_win() != 0: break
            
            m = board.get_valid_moves(prune=True)
            if not m: break
            
            move = random.choice(m)
            if random.random() < 0.2:
                for test_m in m:
                    gid, r, c = test_m
                    px = GRID_OFFSETS[gid][0] + c
                    py = GRID_OFFSETS[gid][1] + (3 - r)
                    if board.check_win_fast(px, py, player_to_check=board.current_player) == board.current_player:
                        move = test_m
                        break
                        
            success = board.make_move(move, stochastic=True)
            moves_made += 1
            if success:
                last_actual = board.history[-1][2]
                move_history.add((last_actual, board.current_player * -1))
                
        res = board.heuristic_eval()
        
        for _ in range(moves_made):
            board.undo_move()
            
        return (res if p == 1 else -res), move_history

    def backpropagate(self, node, result, rollout_moves):
        curr = node
        while curr:
            curr.visits += 1
            curr.value_sum += result
            if curr.parent:
                player_who_moved = curr.state.current_player * -1
                for sibling in curr.parent.children.values():
                    gid, r, c = sibling.move
                    x_off, y_off = GRID_OFFSETS[gid]
                    sibling_phy = (x_off + c, y_off + (3 - r))
                    if (sibling_phy, player_who_moved) in rollout_moves:
                        sibling.rave_visits += 1
                        sibling.rave_value_sum += result
            result = -result
            curr = curr.parent


# --- 后台模拟 10 局测试程序 ---
def run_benchmark_10_rounds():
    total_rounds = 10
    ai_wins = 0
    opponent_wins = 0
    draws = 0
    total_start_time = time.time()
    
    print("=" * 60)
    print("  Expecti-MCTS vs RANDOM ")
    print("=" * 60)
    
    for round_idx in range(1, total_rounds + 1):
        round_start = time.time()
        board = PyramidBoard()
        mcts = ExpectiMCTS(sims=500, depth=10)
        
        mcts_is_p1 = random.choice([True, False])
        ai_color = "red(1)" if mcts_is_p1 else "blue(-1)"
        
        while board.check_win() == 0 and board.total_moves < 96:
            current_turn_mcts = (board.current_player == 1 and mcts_is_p1) or (board.current_player == -1 and not mcts_is_p1)
            
            if current_turn_mcts:
                move = mcts.search(board)
            else:
                # 随机落子
                move = random.choice(board.get_valid_moves(prune=False))
                
            board.make_move(move, stochastic=True)
            
        winner = board.check_win()
        ai_won = (winner == 1 and mcts_is_p1) or (winner == -1 and not mcts_is_p1)
        
        if winner == 0:
            result_str = "平局"
            draws += 1
        elif ai_won:
            result_str = "AI win"
            ai_wins += 1
        else:
            result_str = "random defend win"
            opponent_wins += 1
            
        round_duration = time.time() - round_start
        print(f" 局数 {round_idx:02d}/{total_rounds:02d} | AI 执: {ai_color} | 结果: {result_str:<10} | total times: {len(board.history):<3} | time per round: {round_duration:.2f} 秒")
        
    total_duration = time.time() - total_start_time
    print("=" * 60)
    print("summary")
    print(f" total time: {total_duration:.2f} 秒 (average time per round {total_duration/total_rounds:.2f} seconds)")
    print(f" AI result: win {ai_wins} | lost {opponent_wins} | 平 {draws} | win rate: {ai_wins/total_rounds * 100:.1f}%")
    print("=" * 60)


if __name__ == "__main__":
    run_benchmark_10_rounds()