import numpy as np
import pygame
import time # not needed but maybe at some point
import os
import tkinter as tk
from tkinter import filedialog
import sys

#vars
view_w = 64
view_h = 36
grid_w = view_w * 3
grid_h = view_h * 3
bg_color = (10, 10, 10)
grid_color = (60, 60, 60)
alive_color = (255, 255, 255)
dying_color = alive_color - np.array([55, 55, 55]) 
cell_size = 1280/view_w

enemy_ships = {
    "glider": np.array([[0, 1, 0],[0, 0, 1],[1, 1, 1]]).T,
    "lwss": np.array([[0, 1, 0, 0, 1], [1, 0, 0, 0, 0], [1, 0, 0, 0, 1], [1, 1, 1, 1, 0]]).T,
    "mwss": np.array([[0, 0, 1, 0, 0, 0], [1, 0, 0, 0, 1, 0], [0, 0, 0, 0, 0, 1], [1, 0, 0, 0, 0, 1], [0, 1, 1, 1, 1, 1]]).T, 
    "bullet": np.array([[1,1]]).T,
}

def resource_path(relative_path): # for exe
    base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)

def count_neighbours(mask):
    grid = mask.astype(int) 
    p = np.pad(grid, 1) # stop the wrap around hard border
    neighbours = (
        p[:-2, :-2] + p[:-2, 1:-1] + p[:-2, 2:] + p[1:-1, :-2] + p[1:-1, 2:] + p[2:, :-2] + p[2:, 1:-1] + p[2:, 2:]
    )
    return neighbours
    
def update_board(board, decay, generation):
    player = (board == 1)
    reinforced = board == 2
    wall = board == 3
    swarmer = board == 4
    tank = board == 5
    bullet = board == 6

    work = board.copy()
    obstacles = (work > 0) & (~bullet)
    near_obs = count_neighbours(obstacles) >= 1
    work[bullet & near_obs] = 4
    swarmer = (work == 4)

    n_player = count_neighbours(player | reinforced)
    n_basic = count_neighbours(player)
    n_reinforced = count_neighbours(reinforced)
    n_tank = count_neighbours(tank)
    n_swarmer = count_neighbours(swarmer)
    n_enemy = count_neighbours(swarmer | tank)
    n_total = n_player + n_enemy

    next_board = np.zeros_like(board) # adding all values to next frame   
    safe_bullet = bullet & (~near_obs)
    n_bullet = count_neighbours(safe_bullet)
    births = (n_total == 3) & (work == 0) # actual rules of conways gol
    player_births = births & (n_player > n_enemy)
    enemy_births = births & (n_player < n_enemy)
    
    next_board[(work ==0) & (n_bullet == 2)] = 6
    next_board[wall] = 3
    next_board[player & ((n_total == 2) | (n_total == 3))] = 1
    next_board[swarmer & ((n_total == 2) | (n_total == 3))] = 4
    next_board[player_births & (n_basic >= n_reinforced)] = 1

    if generation % 2 ==1:
        next_board[tank] = 5
        next_board[reinforced] = 2
    else:
        next_board[tank & ((n_total == 2) | (n_total == 3))] = 5
        next_board[reinforced & ((n_total == 2) | (n_total == 3))] = 2
        next_board[enemy_births & (n_tank > n_swarmer)] = 5
        next_board[player_births & (n_reinforced > n_basic)] = 2

    next_board[enemy_births & (n_swarmer >= n_tank)] = 4

    enemies = (next_board == 4) | (next_board == 5) | (next_board == 6)
    triggered = (count_neighbours((board ==1) | (board ==2) | (board == 3)) >= 1) | ( count_neighbours(decay >0)>=1) | (enemies & ((board == 4) | (board ==5) | (board ==6)))
    next_decay = np.zeros_like(decay)
    active = enemies & (decay >1)
    next_decay[active] = decay[active] - 1

    new_hit = enemies & (decay == 0) & triggered
    next_decay[new_hit] = 12
    spread = enemies & (next_decay == 0) & (decay == 0) & (count_neighbours(next_decay > 0) >= 1)
    next_decay[spread] = 12
    next_board[enemies & (decay ==1)] = 0
    return next_board, next_decay

def clamp_cam(cam_x, cam_y, zoom): # stops u zooming out of playable area
    min_zoom = 1280/(grid_w * cell_size)
    zoom = max(min_zoom, min(4.0, zoom))
    current_cell_size = cell_size * zoom
    board_pixel_width = grid_w * current_cell_size
    board_pixel_height = grid_h * current_cell_size
    cam_x = min(0, max(1280 - board_pixel_width, cam_x))
    cam_y = min(0, max(720 - board_pixel_height, cam_y))
    return cam_x, cam_y, zoom

def open_file_dialog(): # opens window to load boards
    os.makedirs("boards", exist_ok=True)
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.askopenfilename(
        initialdir="boards",
        title = "Load Game Of Life Board",
        filetypes=[("Numpy Board Files", "*.npy")],
    )
    root.destroy()
    return file_path

def save_file_dialog(): # opens window to save boards
    os.makedirs("boards", exist_ok=True)
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    file_path = filedialog.asksaveasfilename(
        initialdir="boards",
        title = "Save Game Of Life Board",
        filetypes=[("Numpy Board Files", "*.npy")],
        defaultextension=".npy",
    )
    root.destroy()
    return file_path

def get_next_save_path(folder="boards", prefix="board_"): # autoname next board so no overwriting
    os.makedirs(folder, exist_ok=True)
    index =1
    while os.path.exists(os.path.join(folder, f"{prefix}{index}.npy")):
        index+=1
    return os.path.join(folder, f"{prefix}{index}.npy") 

def spawn_core(board, cx, cy):
    board[cx -1 : cx +2, cy ] = 1
    return board

def load_hud_icons(theme_folder):
    names = ["coin_pouch", "bomb", "shield", "lock", "upgrade", "slot", "slot_selected", "slot_reinforced", "block", "tub", "beehive", "glider", "wall"]
    icons = {}
    for name in names:
        path = resource_path(os.path.join("assets", theme_folder, f"{name}.png"))
        img = pygame.image.load(path).convert_alpha()
        scale = 6 if name in ("coin_pouch") else 3
        icons[name] = pygame.transform.scale_by(img, scale)
    return icons

def spawn_enemy(board, ship_name, sx, sy, rot=0, enemy_state=4):
    pat = np.rot90(enemy_ships[ship_name], rot)
    w, h, = pat.shape
    if 0 <= sx + w <= grid_w and 0 <= sy + h <= grid_h:
        board[sx:sx + w, sy:sy + h][pat > 0] = enemy_state

def spawn_wave(baord, cx, cy, wave_list):
    for ship_name, dx, dy, rot, enemy_state in wave_list:
        spawn_enemy(baord, ship_name, cx + dx, cy + dy, rot, enemy_state)

def main():
    pygame.init() # setup pygame and some vars
    screen = pygame.display.set_mode((1280, 720)) 
    pygame.display.set_caption("Game of Life")
    running = True
    clock = pygame.time.Clock()
    menu_hitbox = pygame.Rect(1236, 15, 32, 25)
    menu_bg_surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    erase_icon = pygame.transform.invert(pygame.transform.scale_by(pygame.image.load("eraser.png").convert_alpha(), 0.05))
    cx, cy = grid_w // 2, grid_h // 2
    board = np.zeros((grid_w, grid_h), dtype=int)
    board = spawn_core(board, cx, cy)
    max_r = 16
    min_r = 4
    inner_sq = (min_r - 0.5)**2
    outer_sq = (max_r + 0.5)**2
    bx, by = np.ogrid[:grid_w, :grid_h]
    arena_mask = ((bx - cx) ** 2 + (by - cy) ** 2) <= outer_sq
    donut_mask = (((bx-cx)**2 + (by-cy)**2) >= inner_sq) & arena_mask
    zone_rgba = np.zeros((grid_w, grid_h, 4), dtype = np.uint8)
    zone_rgba[donut_mask] = (100, 149, 237, 45)
    zone_surf = pygame.image.frombuffer(zone_rgba.transpose(1, 0, 2).tobytes(), (grid_w, grid_h), "RGBA").convert_alpha()
    decay = np.zeros((grid_w, grid_h), dtype=int)
    title_font = pygame.font.Font(("Pixel.ttf"), 84)
    desc_font = pygame.font.Font(("Pixel.ttf"), 24)
    hud_font = pygame.font.Font(("Pixel.ttf"), 24)
    price_font = pygame.font.Font(("Pixel.ttf"), 18)

    themes = [
            ("Field", (96, 158, 100), (235, 245, 215), (180, 225, 160), (42, 74, 46)),
            ("Space", (8, 10, 22), (225, 240, 255), (110, 155, 215), (24, 30, 56)),
        ]
   
    history = []

    blueprints = [
        ("Block", 3, np.array([[1,1], [1,1]])),
        ("Tub", 3, np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])),
        ("Beehive", 5, np.array([[0,1,1,0], [1,0,0,1],[0,1,1,0]])),
        ("Glider", 6, np.array([[0,1,0],[0,0,1], [1,1,1]])),
        ("Wall", 10, np.array([[3, 3, 3]])),
    ]

    level_1_col = (255, 255, 255)
    level_2_col = (255, 210, 60)
    level_3_col = 80, 235, 255

    core_specs = [
        (0, 3, 3, False, (level_1_col)),
        (18, 6, 5, False, (level_2_col)),
        (36, 8, 5, True, (level_3_col) )
    ]
    core_level = 1
    selected_bp = 0
    bp_rot = 0
    reinforced_mode = False
    coins = 6

    bp_keys = { pygame.K_1:0, pygame.K_2:1, pygame.K_3:2, pygame.K_4:3, pygame.K_5:4}

    controls = [
        ("SPACE", "Play Round"),
        ("R", "Restart Game"),
        ("L/R Arrow", "Step Back / Fwd"),
        ("U-Arrow", "Speed Up"),
        ("D-Arrow", "Slow Down"),
        ("P", "Quick Save Board"),
        ("Mouse Wheel", "Zoom In / Out"),
        ("L-Click", "Draw Cells"),
        ("R-Click", "Erase Cells"),
        ("M-Drag", "Pan Camera"),
        ("U", "Upgrade Core"),
        ("C", "BOOOM"),
        ("E", "Reinforce")
    ]
    
    theme_index = 0
    hud_icons = load_hud_icons(themes[theme_index][0].lower())
    _, bg_color, alive_color, dying_color, grid_color = themes[theme_index]
    color_palette = np.array([bg_color, alive_color, dying_color, (110, 125, 145), (255, 75, 75), (255, 165, 40), (255, 235, 60)], dtype=np.uint8)
    SPEED_LEVELS = [0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0]
    speed_index = 2
    load_btn_rect = pygame.Rect(775, 170, 380, 46)
    save_btn_rect = pygame.Rect(775, 250, 380, 46)
    wrap_btn_rect = pygame.Rect(780, 350, 180, 46)
    color_btn_rect = pygame.Rect(1024, 350, 180, 46)

    game_state = "Build"
    frames_remaining = 0
    turn_number =1

    waves = { # test schedule will change for the real one
        1:[("glider", -22, -22, 0, 4)],
        2:[("lwss", -26, -2, 0, 4)],
        3:[("glider", -22, -22, 0, 4), ("glider", 20, -22, 3, 4)],
        4:[("mwss", -28, -2, 0, 5), ("bullet", 24, 0, 2, 6)],
    }
    spawn_wave(board, cx, cy, waves.get(turn_number, []))

    zoom = 0.7 # might change to 0.5
    cam_x = 640 - cx * cell_size * zoom
    cam_y = 320 - cy * cell_size * zoom
    sim_timer = 0
    sim_delay = 12
    menu_open = False
    wrap_borders = False # will prolly remove at some point
    generation = 0
    toast_text = ""
    toast_timer = 0
    bomb_fx_timer = 0
    slot_sz = hud_icons["slot"].get_width()
    gap = 8
    bar_x = (1280-(7*slot_sz + 6*gap))//2
    bar_y = 612
    walls_left = 3

    while running: # main game loop

        _, income, unlocked_bp, reinforce_ok, core_col = core_specs[core_level - 1]
        bp_name, bp_cost, raw_pat = blueprints[selected_bp]
        active_stamp = np.rot90(raw_pat, bp_rot)
        if reinforced_mode and reinforce_ok and bp_name != "Wall":
            active_stamp = np.where(active_stamp == 1, 2, 0)
            bp_cost *= 2
        walls_left = max(0, 3 - (int(np.count_nonzero(board == 3)) // 3))
       
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                return
            if event.type == pygame.KEYDOWN: 

                if game_state == "Build" and not menu_open:
                    if event.key in bp_keys:
                        idx = bp_keys[event.key]
                        if idx < unlocked_bp:
                            selected_bp = idx

                    elif event.key == pygame.K_SPACE:
                        if game_state == "Build":
                            game_state = "Pulse"
                            frames_remaining = 6
                            sim_timer = 0

                    elif event.key == pygame.K_e:
                        reinforced_mode = not reinforced_mode
                        
                    elif event.key == pygame.K_r: 
                        board.fill(0)
                        paused = True
                        cam_x = -view_w * cell_size
                        cam_y = -view_h * cell_size
                        zoom = 1.0
                        zoom_factor = 1.0
                        speed_index = 2
                        sim_delay = 12
                        sim_timer = 0
                        menu_open = False
                        generation = 0
                        decay.fill(0)
                    elif event.key == pygame.K_a:
                        bp_rot += 1
                    elif event.key == pygame.K_d:
                        bp_rot += -1
                    elif event.key == pygame.K_f:
                        active_stamp = np.fliplr(active_stamp)
                    elif event.key == pygame.K_u and core_level < len(core_specs):
                        up_cost = core_specs[core_level][0]
                        if coins >= up_cost:
                            coins -= up_cost
                            core_level += 1
                    elif event.key == pygame.K_c:
                        rep_cost = [8, 16, 36][core_level -1]
                        if coins >= rep_cost:
                            coins -= rep_cost
                            board[arena_mask] = 0
                            decay[arena_mask] = 0
                            spawn_core(board, cx, cy)
                            bomb_fx_timer = 40

                if (event.key == pygame.K_n  or event.key == pygame.K_RIGHT) and paused and not menu_open:
                    history.append(board.copy())
                    if len(history) > 100:
                        history.pop(0)
                    board = update_board(board, wrap_borders) # next frame
                    generation += 1

                elif event.key == pygame.K_s and not menu_open: # random
                    board = np.random.choice([0, 1], size=(grid_w, grid_h), p=[0.8, 0.2])
                    generation = 0

                elif event.key == pygame.K_p: # quick save
                    save_path = get_next_save_path()
                    np.save(save_path, board)
                    toast_text = f"Saved {os.path.basename(save_path)}"
                    toast_timer = 240
                
                elif event.key == pygame.K_DOWN: # speed down
                    speed_index = max(0, speed_index - 1)
                    sim_delay = max(1, round(12 / SPEED_LEVELS[speed_index]))
                 
                elif event.key == pygame.K_UP: # speed up
                    speed_index = min(len(SPEED_LEVELS) - 1, speed_index + 1)
                    sim_delay = max(1, round(12 / SPEED_LEVELS[speed_index]))
                 
                elif event.key == pygame.K_ESCAPE: # general close
                    menu_open = False

                elif event.key == pygame.K_LEFT and paused and not menu_open and history:
                    board = history.pop()
                    generation = max(0, generation - 1)

            if event.type == pygame.MOUSEWHEEL and not menu_open:
                mx, my = pygame.mouse.get_pos() # zooooooom
                old_cell_size = cell_size * zoom 
                world_x = (mx - cam_x) / old_cell_size
                world_y = (my - cam_y) / old_cell_size
                zoom_factor = 1.15 if event.y > 0 else (1/1.15)
                zoom = max(1/3, min(4.0, zoom * zoom_factor))
                new_cell_size = cell_size * zoom
                cam_x = mx - world_x * new_cell_size
                cam_y = my - world_y * new_cell_size

            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1 and menu_hitbox.collidepoint(event.pos):
                    menu_open = not menu_open

                elif event.button == 1 and game_state == "Build" and not menu_open and event.pos[1] >= bar_y:
                    for i in range(5):
                        if pygame.Rect(bar_x + i*(slot_sz + gap), bar_y, slot_sz, slot_sz).collidepoint(event.pos) and i < unlocked_bp:
                            selected_bp = i
                    if pygame.Rect(bar_x + 5*(slot_sz + gap), bar_y, slot_sz, slot_sz).collidepoint(event.pos):
                        reinforced_mode = not reinforced_mode
                    elif pygame.Rect(bar_x + 6*(slot_sz + gap), bar_y, slot_sz, slot_sz).collidepoint(event.pos):
                        up_cost = core_specs[core_level][0]
                        if coins >= up_cost:
                            coins -= up_cost
                            core_level += 1
                    elif pygame.Rect(1280 - slot_sz - 17, bar_y, slot_sz, slot_sz).collidepoint(event.pos):
                        rep_cost = [8, 16, 36][core_level -1]
                        if coins >= rep_cost:
                            coins -= rep_cost
                            board[arena_mask] = 0
                            decay[arena_mask] = 0
                            spawn_core(board, cx, cy)
                            bomb_fx_timer = 40
                elif event.button == 1 and game_state == "Build" and not menu_open and can_place:
                    board[gx:gx+w, gy:gy+h][active_stamp > 0] = active_stamp[active_stamp >0]
                    coins -= bp_cost

                elif menu_open and load_btn_rect.collidepoint(event.pos): # menu collisions
                    path = open_file_dialog()
                    if path:
                        loaded = np.load(path)
                        if loaded.shape == board.shape:
                            board = loaded
                            menu_open = False
                    paused = True
                    generation = 0
                    
                elif menu_open and save_btn_rect.collidepoint(event.pos):
                    path = save_file_dialog()
                    if path:
                        np.save(path, board)
                        menu_open = False
                        toast_text = f"Saved {os.path.basename(path)}"
                        toast_timer = 240
                    paused = True

                elif menu_open and wrap_btn_rect.collidepoint(event.pos):
                    wrap_borders = not wrap_borders

                elif menu_open and color_btn_rect.collidepoint(event.pos):
                    theme_index = (theme_index + 1) % len(themes)
                    hud_icons = load_hud_icons(themes[theme_index][0].lower())
                    _, bg_color, alive_color, dying_color, grid_color = themes[theme_index]
                    color_palette = np.array([bg_color, alive_color, dying_color, (110, 125, 145), (255, 75, 75), (255, 165, 40), (255, 235, 60)], dtype=np.uint8)

                elif event.button == 3 and game_state == "Build" and not menu_open:
                    cs = cell_size * zoom
                    wx = int((event.pos[0] - cam_x) // cs)
                    wy = int((event.pos[1] - cam_y) // cs)
                    if 0 <= wx < grid_w and 0 <= wy < grid_h and board[wx, wy] == 3 and coins >= 2:
                        coins -= 2
                        for dx in range(-2, 3):
                            for dy in range(-2, 3):
                                nx, ny = wx + dx, wy + dy
                                if 0 <= nx < grid_w and 0 <= ny < grid_h and board[nx, ny] == 3 and abs(dx) + abs(dy) <= 2:
                                    board[nx, ny] = 0

        left_click, middle_click, right_click = pygame.mouse.get_pressed() # cam and click controls
        
        dx, dy = pygame.mouse.get_rel()
       
        if middle_click and not menu_open :
            cam_x += dx
            cam_y += dy
        cam_x, cam_y, zoom = clamp_cam(cam_x, cam_y, zoom)
       
        is_erasing = right_click and not left_click
       
        if not menu_open:
            pygame.mouse.set_visible( not is_erasing)

        screen.fill(bg_color) # setup grid#
        current_cell_size = cell_size * zoom
        start_gx = max(0, int(-cam_x // current_cell_size)) # code that draws and aligns grid and cell rects
        start_gy = max(0, int(-cam_y // current_cell_size))
        
        end_gx = min(grid_w, int((-cam_x + 1280) // current_cell_size) + 2)
        end_gy = min(grid_h, int((-cam_y + 720) // current_cell_size) + 2)

        left_px = round(start_gx * current_cell_size + cam_x) # helps lines stay alligned to cells
        top_px = round(start_gy * current_cell_size + cam_y)
        right_px = round(end_gx * current_cell_size + cam_x)
        bottom_px = round(end_gy * current_cell_size + cam_y)
 
        visible_board = board[start_gx:end_gx, start_gy:end_gy]
        rgb_grid = color_palette[visible_board]
        board_surf = pygame.surfarray.make_surface(rgb_grid)

        scaled_surf = pygame.transform.scale(board_surf, (right_px - left_px, bottom_px - top_px))
        screen.blit(scaled_surf, (left_px, top_px))

        for x in range(cx -1 , cx+2):
            for y in range (cy-1, cy+2):
                if board[x, y] == 1:
                    px = round(x * current_cell_size + cam_x)
                    py = round(y * current_cell_size + cam_y)
                    pw = round((x+1) * current_cell_size + cam_x) - px
                    ph = round((y+1) * current_cell_size + cam_y) - py
                    pygame.draw.rect(screen, core_col, (px, py, pw, ph))

        if bomb_fx_timer > 0:
            bomb_fx_timer -= 1
            prog = 1.0 - (bomb_fx_timer / 40.0)
            rad = max(2, int((max_r + 1) * current_cell_size * prog))
            center_px = (round((cx + 0.5) * current_cell_size + cam_x), round((cy + 0.5) * current_cell_size + cam_y))
            pygame.draw.circle(screen, (255, 205, 110), center_px, rad, max(14, int(40*(1.0 - prog))))

        if game_state == "Build":
            zone_crop = zone_surf.subsurface((start_gx, start_gy, end_gx - start_gx, end_gy - start_gy))
            screen.blit(pygame.transform.scale(zone_crop, (right_px - left_px, bottom_px - top_px)), (left_px, top_px))

        if current_cell_size >= 6:
            scaled_w = right_px - left_px
            scaled_h = bottom_px - top_px
            vis_w, vis_h = visible_board.shape

            for line_x in range(start_gx, end_gx + 1):
                x = left_px + round((line_x-start_gx) * (scaled_w / vis_w))
                pygame.draw.line(screen, grid_color, (x, 0), (x, 720))
            for line_y in range(start_gy, end_gy + 1):
                y = top_px + round((line_y-start_gy) * (scaled_h / vis_h))
                pygame.draw.line(screen, grid_color, (0, y), (1280, y))

        for x in range(cx - max_r -1, cx + max_r + 2):
            for y in range(cy - max_r -1, cy + max_r +2):
                d_here = (x -cx)**2 + (y - cy)**2
                in_here = inner_sq <= d_here <= outer_sq
                d_right = (x + 1 - cx) ** 2 + (y - cy) ** 2

                if in_here != (inner_sq <= d_right <= outer_sq) and game_state == "Build":
                    col = (190, 90, 90) if max(d_here, d_right) <= inner_sq + max_r else (210, 210, 210)
                    sx = round((x + 1) * current_cell_size + cam_x)
                    pygame.draw.line(screen, col, (sx, round(y * current_cell_size + cam_y)), (sx, round((y + 1) * current_cell_size + cam_y)), 2)

                d_down = (x - cx) ** 2 + (y + 1 - cy) ** 2
                if in_here != (inner_sq <= d_down <= outer_sq) and game_state == "Build":
                    col = (190, 90, 90) if max(d_here, d_down) <= inner_sq + max_r else (210, 210, 210)
                    sy = round((y + 1) * current_cell_size + cam_y)
                    pygame.draw.line(screen, col, (round(x * current_cell_size + cam_x), sy), (round((x + 1) * current_cell_size + cam_x), sy), 2)
              
        mx, my = pygame.mouse.get_pos()
        w, h = active_stamp.shape
        gx = int((mx - cam_x) // current_cell_size) - w // 2
        gy = int((my - cam_y) // current_cell_size) - h // 2
        
        in_bounds = (0 <= gx) and (gx +w <= grid_w) and (0 <= gy) and (gy + h <= grid_h)
        in_zone = False

        if in_bounds:
            cells = np.argwhere(active_stamp >0)
            dists_sq = (gx + cells[:, 0] - cx) ** 2 + (gy + cells[:, 1] - cy) ** 2
            in_zone = np.all((dists_sq >=  inner_sq) &  ( dists_sq <= outer_sq))
        can_place = in_zone and (coins >= bp_cost) and (bp_name != "Wall" or walls_left > 0) and np.all(board[gx:gx+w, gy:gy+h][active_stamp > 0] == 0)

        if game_state == "Build" and not menu_open and not menu_hitbox.collidepoint(pygame.mouse.get_pos()):
            ghost_col = (100, 215, 140) if can_place else ( 215, 80, 80)
            for sx, sy in np.argwhere(active_stamp > 0):
                tx, ty = gx + sx, gy + sy
                if 0 <= tx < grid_w and 0<= ty < grid_h:
                    px = round(tx * current_cell_size + cam_x)
                    py = round(ty * current_cell_size + cam_y)
                    pw = round((tx+1) * current_cell_size + cam_x) - px
                    ph = round((ty+1) * current_cell_size + cam_y) - py
                    pygame.draw.rect(screen, ghost_col, (px +1, py +1, pw-1, ph-1))

        if (left_click or right_click) and not menu_open and not menu_hitbox.collidepoint(pygame.mouse.get_pos()): # mouse click detection and where it happens
            mx, my = pygame.mouse.get_pos() # pos
            gx = int((mx - cam_x) // current_cell_size)
            gy = int((my - cam_y) // current_cell_size)
        
        if is_erasing and not menu_open: # icon draws
            screen.blit(erase_icon, (mx-12, my-16))

        if game_state == "Pulse": # main next gen loop
            sim_timer += 1
            if sim_timer >= sim_delay:
                history.append(board.copy())
                if len(history) > 100:
                    history.pop(0)
                board, decay = update_board(board, decay, generation)
                generation += 1
                sim_timer = 0
                frames_remaining -= 1
                if frames_remaining <= 0:
                    turn_number += 1
                    coins += income
                    if not np.all(board[cx -1:cx+2, cy] == 1):
                        game_state = "Game Over"
                    else:
                        game_state = "Build"
                        spawn_wave(board, cx, cy, waves.get(turn_number, []))

            pygame.draw.polygon(screen, (dying_color), [(20, 20), (20, 38), (36, 29)])
        else:  
            pygame.draw.rect(screen, (dying_color), (20, 20, 5, 18)) # pause and unpaused symbols
            pygame.draw.rect(screen, (dying_color), (30, 20, 5, 18))

        # hud STUFFFFFFF
        speed_text = hud_font.render(f"{SPEED_LEVELS[speed_index]:.2g}x", False, dying_color) # text for current speed
        screen.blit(speed_text, (16, 50))

        screen.blit(hud_font.render(f"Turn {turn_number}", False, dying_color), (14, 86)) # text for current turn
        screen.blit(hud_font.render(f"{coins}", False, alive_color), (102, 658)) # text for current coins
        screen.blit(hud_icons["coin_pouch"], (12, 605))
        screen.blit(price_font.render(f"+{income}", False, (100, 215, 140)), (135, 658))

        # slots hotbar at the bottom holding stamps and stuff
        reinf_on = reinforced_mode and reinforce_ok
        slots = []
        for i, (name, cost, _) in enumerate(blueprints):
            locked = i >= unlocked_bp
            disp_cost = cost * 2 if (reinf_on and name != "Wall") else cost
            slots.append((name.lower(), f"{disp_cost}c", i == selected_bp, locked, disp_cost))

        slots.append(("shield", "2x [E]" if reinforce_ok else "", reinf_on, not reinforce_ok, 0))
        up_cost = core_specs[core_level][0] if core_level < len(core_specs) else 0
        slots.append(("upgrade", f"{up_cost}c [U]" if up_cost else "MAX", False, False, up_cost))

        sx = bar_x
        for idx, (icon_key, label, selected, locked, cost) in enumerate(slots):
            is_reinf_stamp = reinf_on and idx < 4
            bg_key = "slot_selected" if (selected and not locked) else ("slot_reinforced" if (is_reinf_stamp and not locked)else "slot")
            screen.blit(hud_icons[bg_key], (sx, bar_y))
            img = hud_icons["lock" if locked else icon_key]
            screen.blit(img, (sx + (slot_sz - img.get_width()) // 2, bar_y + (slot_sz - img.get_height()) // 2))
            if idx == 4 and not locked:
                w_txt = price_font.render(f"{walls_left}/3", False, alive_color if walls_left > 0 else (215, 80, 80))
                screen.blit(w_txt, (sx + 6, bar_y + 4))

            if label and not locked:
                col = (215, 80, 80) if cost > coins else alive_color
                txt = price_font.render(label, False, col)
                screen.blit(txt, (sx + (slot_sz - txt.get_width()) // 2, bar_y + slot_sz + 4))
            sx += slot_sz + gap

        rep_x = 1280 - slot_sz - 17
        rep_cost = [8, 16, 36][core_level -1]
        screen.blit(hud_icons["slot"], (rep_x, bar_y))
        screen.blit(hud_icons["bomb"], (rep_x + (slot_sz - hud_icons["bomb"].get_width()) // 2, bar_y + (slot_sz - hud_icons["bomb"].get_height()) // 2))
        r_txt = price_font.render(f"{rep_cost}c [C]", False, (215, 80, 80) if rep_cost > coins else alive_color)
        screen.blit(r_txt, (rep_x + (slot_sz - r_txt.get_width()) // 2, bar_y + slot_sz + 4))

        if toast_timer > 0: # popup message for quick save
            toast_timer -= 1
            toast_surf = hud_font.render(toast_text, False, alive_color)
            screen.blit(toast_surf, (12, 144))

        if not wrap_borders: #only when no wrapping
            pygame.draw.rect(screen, grid_color, (cam_x, cam_y, grid_w * current_cell_size, grid_h * current_cell_size), 5)

        bar = pygame.Rect(1240, 19, 24, 5)
        pygame.draw.rect(screen, (dying_color if not menu_hitbox.collidepoint(pygame.mouse.get_pos()) else alive_color), bar) # menu
        pygame.draw.rect(screen, (dying_color if not menu_hitbox.collidepoint(pygame.mouse.get_pos()) else (alive_color)), bar.move(0, 12))

        if game_state == "Game Over":
            game_over_surf = title_font.render("Game Over", False, (200, 100, 100))
            screen.blit(game_over_surf, (355, 150))
            
        if menu_open: # making everything in menu
            paused = True
            is_light = (theme_index == 3)
            overlay_rgba = (244, 236, 224, 235) if is_light else (20, 20, 20, 240) # so that it changes with lightmode mocha theme
            menu_accent = (62, 39, 25) if is_light else (255, 255, 255)
            pygame.draw.rect(menu_bg_surf, overlay_rgba, (0,0,1280,720))
            screen.blit(menu_bg_surf, (0,0))
            pygame.draw.rect(screen, (dying_color if not menu_hitbox.collidepoint(pygame.mouse.get_pos()) else (alive_color)), bar)
            pygame.draw.rect(screen, (dying_color if not menu_hitbox.collidepoint(pygame.mouse.get_pos()) else (alive_color)), bar.move(0, 12))
            title_surf = title_font.render("MENU", True, menu_accent)
            screen.blit(title_surf, (640 - title_surf.get_width() // 2, 45))
            pygame.draw.line(screen, menu_accent, (640, 160), (640, 670), 1)
            start_y = 160
            row_spacing = 38
            
            for index, (key_label, action_label) in enumerate(controls): # for controls rendering
                y = start_y + index * row_spacing
                key_surf = desc_font.render(key_label, False, alive_color)
                action_surf = desc_font.render(action_label, False, dying_color)
                screen.blit(key_surf, (580 - key_surf.get_width(), y))
                screen.blit(action_surf, (100, y))

            load_hovered = load_btn_rect.collidepoint(pygame.mouse.get_pos()) # buttons on right
            save_hovered = save_btn_rect.collidepoint(pygame.mouse.get_pos())
            wrap_hovered = wrap_btn_rect.collidepoint(pygame.mouse.get_pos())
            color_hovered = color_btn_rect.collidepoint(pygame.mouse.get_pos())
            
            load_btn_color = menu_accent if load_hovered else (dying_color)
            save_btn_color = menu_accent if save_hovered else dying_color
            wrap_btn_color = menu_accent if wrap_hovered else dying_color
            color_btn_color = menu_accent if color_hovered else dying_color

            pygame.draw.rect(screen, load_btn_color, load_btn_rect, width =1)
            pygame.draw.rect(screen, save_btn_color, save_btn_rect, width =1)
           
            load_surf = desc_font.render("Load Board", False, load_btn_color)
            save_surf = desc_font.render("Save Board", False, save_btn_color)
            wrap_surf = desc_font.render(f"Wrap: {'On' if wrap_borders else 'Off'}", False, wrap_btn_color)
            color_surf = desc_font.render(themes[theme_index][0], False, color_btn_color)
            
            screen.blit(color_surf, color_surf.get_rect(center=color_btn_rect.topleft).move(70, 20))
            screen.blit(load_surf, load_surf.get_rect(center=load_btn_rect.center).move(0, 5))
            screen.blit(save_surf, save_surf.get_rect(center=save_btn_rect.center).move(0, 5))
            screen.blit(wrap_surf, wrap_surf.get_rect(center=wrap_btn_rect.topleft).move(70, 20))

        clock.tick(120) # 120 fps so smooth whilst drawing
        pygame.display.update()
        
if __name__ == "__main__":
    main()
