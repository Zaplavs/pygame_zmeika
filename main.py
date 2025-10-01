import pygame
import random
from collections import deque

# 1. Инициализация Pygame
pygame.init()

# 2. Определение констант
SCREEN_WIDTH = 640
SCREEN_HEIGHT = 480
BLOCK_SIZE = 20

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (255, 0, 0)
GREEN = (0, 128, 0)
DARK_GREEN = (0, 100, 0)
GRAY = (128, 128, 128)
LIGHT_GRAY = (200, 200, 200)
BLUE = (0, 0, 255)

FONT_STYLE = pygame.font.SysFont('bahnschrift', 25)
SMALL_FONT = pygame.font.SysFont('bahnschrift', 18)

# 3. Создание игрового окна и настройка FPS
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
pygame.display.set_caption('Змейка на Pygame - AI Mode')
clock = pygame.time.Clock()

# --- Класс для чекбокса ---
class Checkbox:
    def __init__(self, x, y, text, checked=False):
        self.rect = pygame.Rect(x, y, 20, 20)
        self.checked = checked
        self.text = text
        self.text_surface = SMALL_FONT.render(text, True, WHITE)
    
    def draw(self, screen):
        pygame.draw.rect(screen, WHITE, self.rect, 2)
        if self.checked:
            pygame.draw.line(screen, WHITE, 
                           (self.rect.x + 3, self.rect.y + 10),
                           (self.rect.x + 8, self.rect.y + 15), 2)
            pygame.draw.line(screen, WHITE,
                           (self.rect.x + 8, self.rect.y + 15),
                           (self.rect.x + 17, self.rect.y + 3), 2)
        screen.blit(self.text_surface, (self.rect.x + 25, self.rect.y))
    
    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN:
            if self.rect.collidepoint(event.pos):
                self.checked = not self.checked
                return True
        return False

# --- Вспомогательные функции ---

def show_score(current_score):
    score_text = FONT_STYLE.render("Счет: " + str(current_score), True, WHITE)
    screen.blit(score_text, [10, 10])

def manhattan_distance(pos1, pos2):
    return abs(pos1[0] - pos2[0]) + abs(pos1[1] - pos2[1])

def is_safe_move(new_pos, snake_body):
    if (new_pos[0] < 0 or new_pos[0] >= SCREEN_WIDTH or
        new_pos[1] < 0 or new_pos[1] >= SCREEN_HEIGHT):
        return False
    for segment in snake_body[:-1]:
        if new_pos[0] == segment[0] and new_pos[1] == segment[1]:
            return False
    return True

# ------- Улучшенные AI helper функции --------

def neighbors(pos):
    x, y = pos
    return [
        (x, y - BLOCK_SIZE),
        (x, y + BLOCK_SIZE),
        (x - BLOCK_SIZE, y),
        (x + BLOCK_SIZE, y)
    ]

def in_bounds(pos):
    x, y = pos
    return 0 <= x < SCREEN_WIDTH and 0 <= y < SCREEN_HEIGHT

def bfs_path(start, goal, body, allow_tail=True):
    """
    BFS для кратчайшего пути от start к goal.
    body — список позиций тела змейки (tuples), body[0] — голова, body[-1] — хвост.
    allow_tail — если True, хвост считается свободным (он сдвинется).
    Возвращает путь как список позиций [start, ..., goal] или None.
    """
    if not in_bounds(start) or not in_bounds(goal):
        return None

    blocked = set(body[:-1]) if allow_tail and len(body) > 0 else set(body)
    # Разрешаем вход в goal
    if goal in blocked:
        blocked.remove(goal)

    q = deque([start])
    parents = {start: None}

    while q:
        cur = q.popleft()
        if cur == goal:
            path = []
            node = cur
            while node is not None:
                path.append(node)
                node = parents[node]
            path.reverse()
            return path
        for nxt in neighbors(cur):
            if not in_bounds(nxt):
                continue
            if nxt in blocked:
                continue
            if nxt not in parents:
                parents[nxt] = cur
                q.append(nxt)
    return None

def simulate_path(body, path_positions, food_pos):
    """
    Симулирует движение змейки по path_positions (список позиций без стартовой).
    Возвращает новое тело змейки (список tuples), учитывая рост при поедании еды на последнем шаге.
    """
    new_body = list(body)
    for i, step_pos in enumerate(path_positions):
        new_body.insert(0, step_pos)
        is_last_step = (i == len(path_positions) - 1)
        if is_last_step and step_pos == food_pos:
            # Съедаем еду: хвост не двигается
            pass
        else:
            # Обычный шаг: хвост сдвигается
            new_body.pop()
    return new_body

def flood_fill_area(start, body):
    """
    Оценивает размер свободной области, доступной из start,
    считая клетки тела (кроме хвоста) как занятые.
    """
    blocked = set(body[:-1]) if len(body) > 0 else set()
    q = deque([start])
    seen = {start}
    area = 0
    while q:
        cur = q.popleft()
        area += 1
        for nxt in neighbors(cur):
            if not in_bounds(nxt):
                continue
            if nxt in blocked:
                continue
            if nxt not in seen:
                seen.add(nxt)
                q.append(nxt)
    return area

def direction_from_step(head, next_pos):
    dx = next_pos[0] - head[0]
    dy = next_pos[1] - head[1]
    if dx == BLOCK_SIZE and dy == 0:
        return 'RIGHT'
    if dx == -BLOCK_SIZE and dy == 0:
        return 'LEFT'
    if dy == -BLOCK_SIZE and dx == 0:
        return 'UP'
    if dy == BLOCK_SIZE and dx == 0:
        return 'DOWN'
    return None

def get_ai_direction(snake_pos, snake_body, food_pos, current_direction):
    """
    Улучшенный AI:
    1) Пытается найти кратчайший путь к еде (BFS).
    2) Симулирует поедание и проверяет, что после этого есть путь от головы к хвосту.
    3) Если поесть небезопасно, следует к хвосту (держит путь открытым).
    4) Если пути нет, выбирает самый безопасный ход по flood-fill площади.
    """
    opposite = {
        'UP': 'DOWN',
        'DOWN': 'UP',
        'LEFT': 'RIGHT',
        'RIGHT': 'LEFT'
    }

    head = (snake_pos[0], snake_pos[1])
    body = [tuple(p) for p in snake_body]
    food = (food_pos[0], food_pos[1])

    # 1) Ищем путь к еде, разрешая вход в хвост (он сдвинется)
    path_to_food = bfs_path(head, food, body, allow_tail=True)

    if path_to_food and len(path_to_food) >= 2:
        # 2) Симуляция: двигаемся по пути к еде и проверяем, не попадем ли в ловушку
        simulated_body = simulate_path(body, path_to_food[1:], food)
        new_head = simulated_body[0]
        new_tail = simulated_body[-1]

        # После поедания должен существовать путь от головы к хвосту
        path_head_to_tail = bfs_path(new_head, new_tail, simulated_body, allow_tail=True)
        if path_head_to_tail:
            next_step = path_to_food[1]
            move_dir = direction_from_step(head, next_step)
            if move_dir and move_dir != opposite.get(current_direction):
                return move_dir

    # 3) Если есть путь к хвосту, идем к хвосту (обычно безопасно)
    path_to_tail = bfs_path(head, body[-1], body, allow_tail=True)
    if path_to_tail and len(path_to_tail) >= 2:
        next_step = path_to_tail[1]
        move_dir = direction_from_step(head, next_step)
        if move_dir and move_dir != opposite.get(current_direction):
            return move_dir

    # 4) Выбор самого безопасного хода по площади доступной области после шага
    directions = {
        'UP': (0, -BLOCK_SIZE),
        'DOWN': (0, BLOCK_SIZE),
        'LEFT': (-BLOCK_SIZE, 0),
        'RIGHT': (BLOCK_SIZE, 0)
    }

    candidates = []
    for dname, (dx, dy) in directions.items():
        if dname == opposite.get(current_direction):
            continue
        new_pos = (head[0] + dx, head[1] + dy)
        if not in_bounds(new_pos):
            continue

        # Разрешаем вход в хвост, если не едим на этом шаге
        occupied = set(body[:-1])
        eats_now = (new_pos == food)
        if eats_now:
            occupied = set(body)  # растем: хвост не освободится на этом шаге

        if new_pos in occupied:
            continue

        # Смоделируем состояние тела после хода
        candidate_body = list(body)
        candidate_body.insert(0, new_pos)
        if eats_now:
            pass
        else:
            candidate_body.pop()

        area = flood_fill_area(new_pos, candidate_body)
        dist_food = manhattan_distance(new_pos, food_pos)
        candidates.append((dname, area, dist_food))

    if candidates:
        candidates.sort(key=lambda x: (-x[1], x[2]))  # макс площадь, мин дистанция
        return candidates[0][0]

    # Если вообще нет ходов, остаемся (вернем текущее направление)
    return current_direction

# --- Начальные состояния игровых объектов ---

snake_pos = [100, 60]
snake_body = [[100, 60], [80, 60], [60, 60]]
snake_direction = 'RIGHT'

food_pos = [random.randrange(0, SCREEN_WIDTH // BLOCK_SIZE) * BLOCK_SIZE,
            random.randrange(0, SCREEN_HEIGHT // BLOCK_SIZE) * BLOCK_SIZE]

# --- Переменные состояния игры ---
score = 0
game_over = False
ai_mode = False

# Создание чекбокса для AI режима
ai_checkbox = Checkbox(SCREEN_WIDTH - 150, 10, "AI Mode", False)

# --- Главный игровой цикл ---
while not game_over:
    # 1. ОБРАБОТКА ВВОДА (СОБЫТИЙ)
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            game_over = True
        
        # Обработка чекбокса
        if ai_checkbox.handle_event(event):
            ai_mode = ai_checkbox.checked
        
        # Управление игроком (только если AI выключен)
        if not ai_mode and event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP and snake_direction != 'DOWN':
                snake_direction = 'UP'
            elif event.key == pygame.K_DOWN and snake_direction != 'UP':
                snake_direction = 'DOWN'
            elif event.key == pygame.K_LEFT and snake_direction != 'RIGHT':
                snake_direction = 'LEFT'
            elif event.key == pygame.K_RIGHT and snake_direction != 'LEFT':
                snake_direction = 'RIGHT'
        
        # Клавиша R для перезапуска
        if event.type == pygame.KEYDOWN and event.key == pygame.K_r and game_over:
            snake_pos = [100, 60]
            snake_body = [[100, 60], [80, 60], [60, 60]]
            snake_direction = 'RIGHT'
            food_pos = [random.randrange(0, SCREEN_WIDTH // BLOCK_SIZE) * BLOCK_SIZE,
                       random.randrange(0, SCREEN_HEIGHT // BLOCK_SIZE) * BLOCK_SIZE]
            score = 0
            game_over = False

    # 2. ОБНОВЛЕНИЕ СОСТОЯНИЯ ИГРЫ (ИГРОВАЯ ЛОГИКА)
    
    # AI управление
    if ai_mode and not game_over:
        snake_direction = get_ai_direction(snake_pos, snake_body, food_pos, snake_direction)

    # Движение головы змейки
    if snake_direction == 'UP':
        snake_pos[1] -= BLOCK_SIZE
    elif snake_direction == 'DOWN':
        snake_pos[1] += BLOCK_SIZE
    elif snake_direction == 'LEFT':
        snake_pos[0] -= BLOCK_SIZE
    elif snake_direction == 'RIGHT':
        snake_pos[0] += BLOCK_SIZE

    # Логика роста и движения тела
    snake_body.insert(0, list(snake_pos))

    if snake_pos[0] == food_pos[0] and snake_pos[1] == food_pos[1]:
        score += 1
        food_spawned = False
        while not food_spawned:
            new_food_pos = [random.randrange(0, SCREEN_WIDTH // BLOCK_SIZE) * BLOCK_SIZE,
                            random.randrange(0, SCREEN_HEIGHT // BLOCK_SIZE) * BLOCK_SIZE]
            if new_food_pos not in snake_body:
                food_pos = new_food_pos
                food_spawned = True
    else:
        snake_body.pop()

    # Проверка на столкновения (условия проигрыша)
    if (snake_pos[0] < 0 or snake_pos[0] >= SCREEN_WIDTH or
            snake_pos[1] < 0 or snake_pos[1] >= SCREEN_HEIGHT):
        game_over = True

    for block in snake_body[1:]:
        if snake_pos[0] == block[0] and snake_pos[1] == block[1]:
            game_over = True
            break

    # 3. ОТРИСОВКА (РЕНДЕРИНГ)
    screen.fill(BLACK)

    # Рисуем змейку (разный цвет для AI режима)
    snake_color = BLUE if ai_mode else GREEN
    head_color = LIGHT_GRAY if ai_mode else DARK_GREEN
    
    # Рисуем голову змейки
    pygame.draw.rect(screen, head_color, pygame.Rect(snake_body[0][0], snake_body[0][1], BLOCK_SIZE, BLOCK_SIZE))
    
    # Рисуем тело змейки
    for pos in snake_body[1:]:
        pygame.draw.rect(screen, snake_color, pygame.Rect(pos[0], pos[1], BLOCK_SIZE, BLOCK_SIZE))

    # Рисуем еду
    pygame.draw.rect(screen, RED, pygame.Rect(food_pos[0], food_pos[1], BLOCK_SIZE, BLOCK_SIZE))

    # Отображаем счет
    show_score(score)
    
    # Отображаем чекбокс
    ai_checkbox.draw(screen)
    
    # Отображаем статус AI
    if ai_mode:
        ai_text = SMALL_FONT.render("AI Playing", True, BLUE)
        screen.blit(ai_text, [SCREEN_WIDTH // 2 - 40, 10])
    
    # Сообщение о проигрыше
    if game_over:
        game_over_text = FONT_STYLE.render("GAME OVER! Press R to restart", True, RED)
        text_rect = game_over_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        screen.blit(game_over_text, text_rect)
        
        final_score_text = FONT_STYLE.render(f"Final Score: {score}", True, WHITE)
        score_rect = final_score_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40))
        screen.blit(final_score_text, score_rect)

    # Обновляем экран
    pygame.display.flip()

    # Устанавливаем FPS (быстрее для AI)
    if ai_mode:
        clock.tick(20)
    else:
        clock.tick(10)

# Корректное завершение работы
pygame.quit()
quit()
