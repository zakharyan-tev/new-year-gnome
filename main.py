"""Новогодний гномик: зимний платформер с квизом. Запуск: python main.py"""
import asyncio
import json
import math
import random
import sys
from pathlib import Path

import pygame

W, H, FPS, GROUND = 960, 540, 60, 470
QUESTION_COUNT, SWEETS_PER_QUESTION, WIN_SCORE = 10, 10, 6
ITEM_COUNT = QUESTION_COUNT * SWEETS_PER_QUESTION
TREE_X = 400 + (ITEM_COUNT - 1) * 170 + 700
LEVEL_W = TREE_X + 300
BASE = Path(__file__).parent
WHITE, DARK, RED, GREEN = (255, 250, 238), (28, 44, 57), (182, 62, 73), (38, 104, 87)
PAPER, BORDER, MUTED = (249, 241, 221), (221, 204, 172), (70, 91, 97)
ICE, TEAL = (220, 237, 233), (46, 106, 108)
GOLD, SKIN = (255, 210, 60), (255, 215, 180)
LIGHTS = [RED, GOLD, (60, 160, 255), (240, 80, 220), (80, 255, 140)]


# --- Свои ресурсы: положите файлы в папку assets/ рядом с main.py ---
def load_image(name, size):
    """gnome.png, gift.png, cookie.png, cane.png, tree.png (если файла нет, рисуем сами)."""
    path = BASE / "assets" / name
    if path.exists():
        return pygame.transform.smoothscale(pygame.image.load(str(path)).convert_alpha(), size)
    return None


def play(name):
    """Звуки: jump.wav, collect.wav, right.wav, wrong.wav."""
    path = BASE / "assets" / name
    if pygame.mixer.get_init() and path.exists():
        pygame.mixer.Sound(str(path)).play()


class GameFont:
    """Подставляет системный шрифт для символов, которых нет в Janda."""

    def __init__(self, size):
        self.fallback = pygame.font.SysFont("segoeui,arial,dejavusans", size, bold=True)
        try:
            self.custom = pygame.font.Font(str(BASE / "JandaSillyMonkey.ttf"), size)
        except (OSError, pygame.error):
            self.custom = None

    def select(self, message):
        if self.custom and all(metric is not None for metric in self.custom.metrics(message)):
            return self.custom
        return self.fallback

    def render(self, message, antialias, color):
        return self.select(message).render(message, antialias, color)

    def size(self, message):
        return self.select(message).size(message)


def text(surf, msg, font, color, **pos):
    img = font.render(msg, True, color)
    surf.blit(img, img.get_rect(**pos))


def panel(surf, rect, color=PAPER, edge=BORDER, radius=18):
    rect = pygame.Rect(rect)
    shadow = pygame.Surface((rect.w + 20, rect.h + 22), pygame.SRCALPHA)
    for pad, alpha in ((8, 12), (5, 20), (2, 35)):
        pygame.draw.rect(shadow, (13, 27, 42, alpha),
                         pygame.Rect(10, 10, rect.w, rect.h).inflate(pad * 2, pad * 2),
                         border_radius=radius + pad)
    surf.blit(shadow, (rect.x - 10, rect.y - 5))
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    pygame.draw.rect(surf, edge, rect, width=1, border_radius=radius)


def button(surf, rect, label, font):
    hovered = rect.collidepoint(pygame.mouse.get_pos())
    panel(surf, rect, (58, 126, 108) if hovered else GREEN, (91, 147, 119), 13)
    text(surf, label, font, WHITE, center=rect.center)


def caption(surf, message, font, rect, color=DARK, gap=2):
    lines = wrap(message, font, rect.w)
    heights = [font.size(line)[1] for line in lines]
    y = rect.centery - (sum(heights) + gap * (len(lines) - 1)) // 2
    for line, height in zip(lines, heights):
        text(surf, line, font, color, midtop=(rect.centerx, y))
        y += height + gap


def star(surf, position, radius, color):
    x, y = position
    points = [
        (x + math.sin(i * math.pi / 5) * radius * scale,
         y - math.cos(i * math.pi / 5) * radius * scale)
        for i, scale in enumerate((1, .47) * 5)
    ]
    pygame.draw.polygon(surf, color, points)


def pine(surf, x, y, height, color, snow=None):
    for offset, width in ((0, .19), (.22, .25), (.43, .31)):
        top = y - height + offset * height
        bottom = min(y, top + height * .57)
        half = height * width
        pygame.draw.polygon(surf, color, [(x, top), (x - half, bottom),
                                         (x - half * .22, bottom - 3), (x, bottom + 2),
                                         (x + half, bottom)])
        if snow:
            pygame.draw.lines(surf, snow, False, [(x - half * .66, bottom - 9),
                                                  (x - half * .25, bottom - 13),
                                                  (x + half * .28, bottom - 9)], 2)


class WinterSky:
    def __init__(self):
        self.sky = pygame.Surface((W, H)).convert()
        for y in range(H):
            ratio = y / H
            color = tuple(round(a + (b - a) * ratio)
                          for a, b in zip((21, 39, 70), (112, 165, 168)))
            pygame.draw.line(self.sky, color, (0, y), (W, y))
        moon = (761, 124)
        for radius in (69, 59, 50):
            halo = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.circle(halo, (255, 236, 179, 11), moon, radius)
            self.sky.blit(halo, (0, 0))
        pygame.draw.circle(self.sky, (248, 232, 184), moon, 35)
        pygame.draw.circle(self.sky, (235, 217, 170), (751, 129), 7)
        pygame.draw.circle(self.sky, (237, 222, 177), (772, 114), 5)
        rng = random.Random(21)
        for _ in range(42):
            x, y = rng.randrange(W), rng.randrange(190)
            if math.hypot(x - moon[0], y - moon[1]) > 72:
                pygame.draw.circle(self.sky, (178, 194, 200), (x, y), rng.choice((1, 1, 2)))
        self.layers = []
        for speed, color, base, low, high, step in (
            (.13, (74, 119, 139), 400, 78, 153, 46),
            (.30, (56, 103, 116), 446, 100, 191, 62),
            (.59, (34, 78, 88), 488, 98, 188, 85),
        ):
            width = step * 18
            layer = pygame.Surface((width, H), pygame.SRCALPHA)
            pygame.draw.rect(layer, color, (0, base - 6, width, H - base + 6))
            for slot in range(18):
                x = slot * step + rng.randrange(0, step)
                height = rng.randint(low, high)
                for offset in (-width, 0, width):
                    pine(layer, x + offset, base, height, color,
                         (62, 109, 118) if speed == .59 else None)
            self.layers.append((speed, layer))
        self.snow = [(rng.randrange(W), rng.randrange(H), rng.uniform(11, 29),
                      rng.choice((1, 1, 2)), rng.uniform(0, math.tau)) for _ in range(38)]

    def draw(self, surf, cam, t):
        surf.blit(self.sky, (0, 0))
        for speed, layer in self.layers:
            width = layer.get_width()
            x = -int(cam * speed) % width - width
            for left in range(x, W, width):
                surf.blit(layer, (left, 0))

    def flakes(self, surf, t):
        for x, y, speed, radius, phase in self.snow:
            drift = math.sin(t * .8 + phase) * 10 + t * 4
            pygame.draw.circle(surf, (218, 238, 237),
                               ((x + drift) % W, (y + t * speed) % H), radius)


def wrap(msg, font, width):
    lines, line = [], ""
    for word in msg.split():
        test = (line + " " + word).strip()
        if font.size(test)[0] > width and line:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


class Platform:
    def __init__(self, x, y, w, h, solid=True):
        self.rect = pygame.Rect(x, y, w, h)
        self.solid = solid  # False: можно запрыгнуть снизу

    def draw(self, surf, cam):
        r = self.rect.move(-cam, 0)
        if r.right < 0 or r.left > W:
            return
        visible = r.clip(surf.get_rect())
        ground = self.rect.y == GROUND
        pygame.draw.rect(surf, (48, 87, 100) if ground else (76, 110, 115), r, border_radius=7)
        pygame.draw.rect(surf, (161, 200, 208), (r.x, r.y + 5, r.w, 14), border_radius=6)
        pygame.draw.rect(surf, (226, 241, 238), (r.x, r.y, r.w, 9), border_radius=5)
        for x in range(visible.left - (visible.left - r.left) % 46, visible.right, 46):
            pygame.draw.line(surf, (132, 174, 184), (x + 7, r.y + 14), (x + 22, r.y + 14), 2)
            if ground and visible.left <= x and x + 16 < visible.right:
                pygame.draw.line(surf, (65, 107, 119), (x + 5, r.y + 36), (x + 15, r.y + 34), 2)


class Player:
    def __init__(self):
        self.x, self.y, self.w, self.h = 153.0, GROUND - 56.0, 34, 56
        self.vx = self.vy = 0.0
        self.on_ground, self.coyote, self.face = True, 0, 1
        self.image = load_image("gnome.png", (self.w, self.h))
        self.art = pygame.Surface((120, 162), pygame.SRCALPHA)

    @property
    def rect(self):
        return pygame.Rect(round(self.x), round(self.y), self.w, self.h)

    def jump(self):
        if self.coyote > 0:
            self.vy, self.coyote = -15, 0
            play("jump.wav")

    def update(self, direction, platforms):
        self.vx += (direction * 5.5 - self.vx) * 0.2  # плавный разгон и торможение
        if direction:
            self.face = direction
        self.x = max(20, min(LEVEL_W - self.w, self.x + self.vx))
        for p in platforms:
            if p.solid and self.rect.colliderect(p.rect):
                self.x = p.rect.left - self.w if self.vx > 0 else p.rect.right
                self.vx = 0
        old_bottom = self.y + self.h
        self.vy = min(self.vy + 0.7, 15)
        self.y += self.vy
        self.on_ground = False
        for p in platforms:
            if not self.rect.colliderect(p.rect):
                continue
            if self.vy > 0 and old_bottom <= p.rect.top + 1:
                self.y, self.vy, self.on_ground = p.rect.top - self.h, 0, True
            elif p.solid and self.vy < 0:
                self.y, self.vy = p.rect.bottom, 0
        self.coyote = 6 if self.on_ground else self.coyote - 1

    def draw(self, surf, cam, sad=False):
        rect = self.rect.move(-cam, 0)
        if self.image:
            surf.blit(pygame.transform.flip(self.image, self.face < 0, False), rect)
            return

        art = self.art
        art.fill((0, 0, 0, 0))
        stride = round(math.sin(self.x / 9) * 10) if abs(self.vx) > .5 else 0
        bob = abs(stride) // 5
        y = 5 - bob
        ink = (58, 42, 53)
        velvet, rose = (151, 47, 68), (216, 88, 95)
        fur, fur_shadow = (255, 244, 220), (209, 219, 217)

        for x in (45 + stride, 77 - stride):
            pygame.draw.rect(art, (45, 64, 68), (x - 8, 133, 19, 21), border_radius=7)
            pygame.draw.ellipse(art, ink, (x - 9, 146, 26, 15))
            pygame.draw.arc(art, (122, 89, 78), (x - 6, 147, 20, 9), .2, 2.8, 2)

        pygame.draw.polygon(art, (113, 45, 63),
                            [(54, 99 + y), (28, 112 + y), (18, 138 + y), (42, 133 + y)])
        pygame.draw.line(art, rose, (25, 135 + y), (36, 129 + y), 4)
        pygame.draw.rect(art, (24, 67, 64), (31, 94 + y, 62, 51), border_radius=17)
        pygame.draw.rect(art, (47, 111, 91), (36, 95 + y, 51, 45), border_radius=15)
        pygame.draw.arc(art, (111, 160, 127), (37, 97 + y, 50, 42), 2.1, 4.1, 3)
        pygame.draw.line(art, (39, 60, 57), (36, 134 + y), (86, 134 + y), 5)
        pygame.draw.rect(art, (230, 179, 94), (56, 129 + y, 13, 10), width=3, border_radius=3)
        pygame.draw.ellipse(art, (29, 77, 71), (76, 103 + y, 22, 28))
        pygame.draw.line(art, fur_shadow, (81, 118 + y), (95, 118 + y), 5)
        pygame.draw.ellipse(art, velvet, (80, 121 + y, 17, 13))
        pygame.draw.circle(art, (230, 179, 94), (66, 124 + y), 2)

        pygame.draw.ellipse(art, (190, 122, 96), (34, 54 + y, 58, 54))
        pygame.draw.ellipse(art, SKIN, (40, 57 + y, 49, 44))
        pygame.draw.ellipse(art, (231, 161, 126), (31, 71 + y, 14, 16))
        pygame.draw.ellipse(art, (242, 163, 142), (43, 79 + y, 12, 8))
        pygame.draw.ellipse(art, (242, 163, 142), (79, 78 + y, 10, 8))

        beard = [(38, 83 + y), (49, 87 + y), (59, 83 + y), (91, 84 + y),
                 (94, 98 + y), (85, 108 + y), (74, 109 + y), (70, 119 + y),
                 (57, 114 + y), (50, 116 + y), (38, 105 + y), (33, 94 + y)]
        pygame.draw.polygon(art, (169, 190, 193), [(x, dy + 2) for x, dy in beard])
        pygame.draw.polygon(art, fur_shadow, beard)
        pygame.draw.ellipse(art, fur, (40, 85 + y, 48, 22))
        pygame.draw.arc(art, (236, 235, 218), (46, 96 + y, 32, 18), 3.4, 5.4, 2)

        blink = pygame.time.get_ticks() % 3400 < 105
        for x in (53, 75):
            if blink:
                pygame.draw.line(art, ink, (x - 3, 74 + y), (x + 3, 74 + y), 2)
            else:
                pygame.draw.ellipse(art, ink, (x - 3, 70 + y, 6, 8))
                pygame.draw.circle(art, WHITE, (x + 1, 72 + y), 1)
            pygame.draw.arc(art, (132, 75, 67), (x - 6, 66 + y, 10, 6), .4, 2.7, 2)
        pygame.draw.ellipse(art, (206, 126, 107), (61, 78 + y, 17, 12))
        pygame.draw.ellipse(art, (244, 166, 132), (63, 77 + y, 13, 9))
        if sad:
            pygame.draw.arc(art, ink, (62, 92 + y, 13, 9), .3, 2.85, 2)
            tear = pygame.time.get_ticks() // 32 % 17
            pygame.draw.ellipse(art, (133, 210, 239), (76, 80 + y + tear, 5, 7))
        else:
            pygame.draw.arc(art, ink, (63, 89 + y, 15, 10), 3.5, 5.9, 2)

        hat = [(27, 61 + y), (31, 46 + y), (42, 31 + y), (55, 15 + y),
               (70, 9 + y), (83, 14 + y), (94, 27 + y), (79, 23 + y),
               (80, 35 + y), (93, 57 + y), (94, 64 + y)]
        pygame.draw.polygon(art, (105, 39, 58), [(x, dy + 2) for x, dy in hat])
        pygame.draw.polygon(art, velvet, hat)
        pygame.draw.polygon(art, rose, [(34, 53 + y), (46, 33 + y), (58, 18 + y),
                                       (70, 13 + y), (78, 16 + y), (64, 20 + y),
                                       (49, 47 + y)])
        pygame.draw.rect(art, fur_shadow, (24, 54 + y, 72, 14), border_radius=7)
        pygame.draw.rect(art, fur, (25, 53 + y, 69, 11), border_radius=5)
        pygame.draw.circle(art, fur_shadow, (94, 29 + y), 10)
        pygame.draw.circle(art, fur, (92, 26 + y), 8)
        pygame.draw.circle(art, WHITE, (89, 24 + y), 3)
        for x in range(32, 89, 9):
            pygame.draw.circle(art, (221, 213, 189), (x, 59 + y), 1)

        sprite = pygame.transform.smoothscale(art, (69, 89))
        if self.face < 0:
            sprite = pygame.transform.flip(sprite, True, False)
        pygame.draw.ellipse(surf, (77, 120, 130), (rect.centerx - 23, rect.bottom - 4, 46, 8))
        surf.blit(sprite, sprite.get_rect(midbottom=(rect.centerx, rect.bottom + 1)))


class Collectible:
    KINDS = ("gift", "cookie", "cane")

    def __init__(self, x, y, kind):
        self.rect = pygame.Rect(x - 16, y - 16, 32, 32)
        self.kind = kind
        self.image = load_image(kind + ".png", (32, 32))

    def draw(self, surf, cam, t):
        r = self.rect.move(-cam, math.sin(t * 4 + self.rect.x) * 4)
        if r.right < 0 or r.left > W:
            return
        x, y = r.center
        if self.image:
            surf.blit(self.image, r)
        else:
            sweet_icon(surf, self.kind, x, y)


def sweet_icon(surf, kind, x, y):
    if kind == "gift":
        pygame.draw.rect(surf, (112, 44, 62), (x - 12, y - 7, 25, 20), border_radius=5)
        pygame.draw.rect(surf, (198, 66, 82), (x - 11, y - 9, 23, 19), border_radius=4)
        pygame.draw.rect(surf, (233, 103, 106), (x - 14, y - 9, 28, 7), border_radius=3)
        pygame.draw.rect(surf, GOLD, (x - 2, y - 9, 5, 21), border_radius=2)
        for dx in (-5, 5):
            pygame.draw.ellipse(surf, GOLD, (x + dx - 5, y - 16, 10, 7), 2)
    elif kind == "cookie":
        pygame.draw.circle(surf, (117, 67, 50), (x, y + 1), 14)
        pygame.draw.circle(surf, (201, 134, 76), (x, y - 1), 13)
        pygame.draw.arc(surf, (247, 195, 128), (x - 11, y - 12, 23, 23), .6, 2.5, 2)
        for dx, dy in ((-5, -4), (5, -5), (1, 3), (-6, 5), (6, 6)):
            pygame.draw.circle(surf, (111, 63, 53), (x + dx, y + dy), 2)
    else:
        pygame.draw.line(surf, (167, 88, 106), (x + 5, y - 8), (x + 5, y + 13), 9)
        pygame.draw.line(surf, WHITE, (x + 4, y - 8), (x + 4, y + 13), 7)
        pygame.draw.circle(surf, WHITE, (x + 4, y + 13), 3)
        pygame.draw.arc(surf, WHITE, (x - 13, y - 17, 22, 20), 0, math.pi, 6)
        for dy in (-5, 3, 11):
            pygame.draw.line(surf, RED, (x + 1, y + dy + 2), (x + 7, y + dy - 2), 3)


class QuizModal:
    ENTER_MS = 320

    def __init__(self, data, number, fonts):
        self.data, self.number, self.fonts = data, number, fonts
        self.options = [data["answer"]] + data["wrong"]
        random.shuffle(self.options)
        self.chosen = None
        self.buttons = [pygame.Rect(132, 194 + i * 53, 696, 45) for i in range(len(self.options))]
        self.opened_at = pygame.time.get_ticks()
        self.card = pygame.Surface((W, H), pygame.SRCALPHA)
        self.shade = pygame.Surface((W, H), pygame.SRCALPHA)
        self.shade.fill((12, 26, 48, 150))

    @property
    def correct(self):
        return self.chosen == self.data["answer"]

    def handle(self, event):
        """Возвращает True, когда окно пора закрыть."""
        if pygame.time.get_ticks() - self.opened_at < self.ENTER_MS:
            return False
        index = None
        if event.type == pygame.KEYDOWN:
            if self.chosen and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                return True
            if pygame.K_1 <= event.key <= pygame.K_4:
                index = event.key - pygame.K_1
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.chosen:
                return True
            index = next((i for i, b in enumerate(self.buttons) if b.collidepoint(event.pos)), None)
        if index is not None and not self.chosen:
            self.chosen = self.options[index]
            play("right.wav" if self.correct else "wrong.wav")
        return False

    def draw(self, target):
        _, mid, small = self.fonts
        fraction = min(1, (pygame.time.get_ticks() - self.opened_at) / self.ENTER_MS)
        ease = 1 - (1 - fraction) ** 3
        self.shade.set_alpha(round(255 * ease))
        target.blit(self.shade, (0, 0))
        surf = self.card
        surf.fill((0, 0, 0, 0))
        panel(surf, (94, 34, 772, 472), radius=24)
        pygame.draw.rect(surf, ICE, (392, 53, 176, 35), border_radius=17)
        text(surf, f"Вопрос {self.number} из {QUESTION_COUNT}", small, DARK, center=(480, 70))
        caption(surf, self.data["question"], mid, pygame.Rect(134, 91, 692, 97))
        mouse = pygame.mouse.get_pos()
        for i, (rect, option) in enumerate(zip(self.buttons, self.options)):
            fill, ink = (227, 234, 222), DARK
            if self.chosen and option == self.data["answer"]:
                fill, ink = GREEN, WHITE
            elif self.chosen == option:
                fill, ink = RED, WHITE
            elif not self.chosen and rect.collidepoint(mouse):
                fill = (207, 223, 209)
            pygame.draw.rect(surf, fill, rect, border_radius=12)
            pygame.draw.circle(surf, WHITE, (rect.x + 27, rect.centery), 13)
            text(surf, str(i + 1), small, DARK, center=(rect.x + 27, rect.centery))
            text(surf, option, small, ink, midleft=(rect.x + 51, rect.centery))
        if self.chosen:
            verdict = "Верно! " if self.correct else "Неверно. "
            caption(surf, verdict + self.data["fact"], small, pygame.Rect(130, 405, 700, 62))
        hint = "Enter или клик — дальше" if self.chosen else "Клавиши 1–4 или мышь"
        text(surf, hint, small, MUTED, center=(W // 2, 483))
        surf.set_alpha(round(255 * ease))
        target.blit(surf, (0, round(17 * (1 - ease))))


class ChristmasTree:
    def __init__(self):
        self.image = load_image("tree.png", (260, 360))
        self.balls = []
        for y, half, count in ((204, 34, 4), (268, 61, 5), (333, 89, 7), (407, 115, 9)):
            for i in range(count):
                dx = round((2 * i / (count - 1) - 1) * half)
                self.balls.append((dx, y - round(abs(dx) * .16)))
        self.particles = []  # [x, y, vx, vy, жизнь, цвет, радиус]

    def emit(self, x, y, vx, vy, life, color, radius):
        self.particles.append([x, y, vx, vy, life, color, radius])

    def update(self, mode, cam):
        x = TREE_X - cam
        if mode == "win" and random.random() < 0.06:  # салют
            cx, cy, color = random.randint(80, W - 80), random.randint(60, 220), random.choice(LIGHTS)
            for i in range(30):
                a = i * math.tau / 30
                self.emit(cx, cy, math.cos(a) * 3, math.sin(a) * 3, 50, color, 3)
        if mode == "burn":
            for _ in range(7):
                color = random.choice([(255, 80, 0), (255, 160, 0), (255, 230, 80)])
                self.emit(x + random.randint(-90, 90), random.randint(220, 460), 0, -2.5, 35, color, random.randint(5, 13))
        if mode in ("burn", "ash") and random.random() < 0.35:
            self.emit(x + random.randint(-30, 30), 300, 0.4, -1.5, 110, (90, 90, 95), random.randint(8, 18))
        for p in self.particles:
            p[0] += p[2]
            p[1] += p[3]
            p[4] -= 1
        self.particles = [p for p in self.particles if p[4] > 0]

    def draw(self, surf, cam, mode, t):
        x = TREE_X - cam
        if x < -160 or x > W + 160:
            return
        pygame.draw.ellipse(surf, (159, 196, 204), (x - 151, GROUND - 8, 302, 20))
        if mode == "ash":
            charcoal = (50, 42, 48)
            pygame.draw.polygon(surf, charcoal,
                                [(x - 24, GROUND), (x - 11, 271), (x + 1, 296),
                                 (x + 12, 250), (x + 21, GROUND)])
            for dx, y in ((-56, 318), (54, 354), (-42, 390)):
                pygame.draw.line(surf, charcoal, (x, y + 34), (x + dx, y), 8)
                pygame.draw.line(surf, (115, 69, 62), (x + dx, y), (x + dx // 2, y + 14), 3)
        else:
            if self.image:
                surf.blit(self.image, self.image.get_rect(midbottom=(x, GROUND)))
            else:
                pygame.draw.rect(surf, (108, 70, 55), (x - 19, 406, 38, 64), border_radius=8)
                pygame.draw.rect(surf, (150, 98, 65), (x - 13, 431, 9, 34), border_radius=4)
                for top, bottom, half in ((275, 437, 144), (217, 369, 117),
                                          (162, 303, 89), (124, 245, 64)):
                    pygame.draw.polygon(surf, (21, 62, 65),
                                        [(x, top), (x - half, bottom - 9),
                                         (x - half // 3, bottom + 3), (x + half // 3, bottom),
                                         (x + half, bottom - 9)])
                    pygame.draw.polygon(surf, (41, 107, 91),
                                        [(x, top), (x - half + 5, bottom - 14),
                                         (x - half // 4, bottom - 3), (x + half - 8, bottom - 14)])
                    pygame.draw.lines(surf, (112, 164, 151), False,
                                      [(x - half + 13, bottom - 17), (x - half // 2, bottom - 21),
                                       (x - half // 5, bottom - 15), (x + half // 8, bottom - 18)], 3)
            for i, (dx, y) in enumerate(self.balls):
                color = LIGHTS[i % len(LIGHTS)] if mode == "win" else (122, 78, 81)
                if mode == "win":
                    radius = 10 + round(math.sin(t * 5 + i) * 2)
                    pygame.draw.circle(surf, color, (x + dx, y), radius, 1)
                pygame.draw.circle(surf, color, (x + dx, y), 5)
                pygame.draw.circle(surf, WHITE if mode == "win" else (173, 125, 111),
                                   (x + dx - 2, y - 2), 1)
            star(surf, (x, 126), 27 if mode == "win" else 23, GOLD if mode == "win" else (185, 157, 102))
            if mode == "win":
                star(surf, (x, 126), 16, (255, 241, 177))
        for px, py, _, _, life, color, r in self.particles:
            pygame.draw.circle(surf, color, (px, py), max(1, r * min(1, life / 14)))


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Новогодний гномик")
        self.clock = pygame.time.Clock()
        self.fonts = [GameFont(size) for size in (43, 24, 17)]
        self.label_font = GameFont(15)
        self.hud_font = GameFont(20)
        self.scenery = WinterSky()
        self.world = pygame.Surface((W, H)).convert()
        self.final_scene = pygame.Surface((W, 409)).convert()
        self.bank = json.loads((BASE / "questions.json").read_text(encoding="utf-8"))
        self.start_button = pygame.Rect(369, 334, 222, 53)
        self.restart_button = pygame.Rect(683, 446, 222, 53)
        self.reset()
        self.state = "menu"
        self.menu_press = False

    def reset(self):
        self.player, self.tree = Player(), ChristmasTree()
        self.questions = random.sample(self.bank, QUESTION_COUNT)  # без повторов
        self.state, self.timer, self.cam = "play", 0.0, 0
        self.collected = self.answered = self.score = 0
        self.modal = None
        self.question_star = None
        self.build_level()

    def build_level(self):
        self.platforms, self.items, self.pits = [], [], []
        for i in range(ITEM_COUNT):
            x, k = 400 + i * 170, i % 5
            high = k in (2, 3)
            self.items.append(Collectible(x, 340 if high else 442, Collectible.KINDS[i % 3]))
            if k == 2:
                self.platforms.append(Platform(x - 55, 370, 280, 22, solid=False))
            if k == 0 and i:
                self.platforms.append(Platform(x + 65, GROUND - 45, 40, 45))  # сугроб
            if k == 4 and i % 10 == 4 and i < ITEM_COUNT - 1:
                self.pits.append((x + 45, x + 135))
        start = 0
        for left, right in self.pits + [(LEVEL_W, LEVEL_W)]:
            self.platforms.append(Platform(start, GROUND, left - start, H - GROUND))
            start = right

    def spawn_question_star(self):
        x = min(round(self.player.x) + 125, TREE_X - 230)
        for left, right in self.pits:
            if left - 22 < x < right + 22:
                x = right + 26
                break
        self.question_star = pygame.Rect(x - 18, GROUND - 121, 36, 36)

    def handle(self, event):
        if self.state == "menu":
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                self.menu_press = self.start_button.collidepoint(event.pos)
            clicked = (event.type == pygame.MOUSEBUTTONUP and event.button == 1
                       and self.menu_press and self.start_button.collidepoint(event.pos))
            start_key = pygame.K_SPACE if sys.platform == "emscripten" else pygame.K_RETURN
            enter = event.type == pygame.KEYDOWN and event.key in (start_key, pygame.K_KP_ENTER)
            if clicked or enter:
                self.state = "play"
        elif self.state == "quiz":
            if self.modal.handle(event):
                self.answered += 1
                self.score += self.modal.correct
                self.state = "run" if self.answered == QUESTION_COUNT else "play"
                if self.state == "run":
                    self.player.x = max(self.player.x, TREE_X - 500)
                    self.player.y, self.player.vy = GROUND - self.player.h, 0
        elif self.state == "play" and event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                self.player.jump()
        elif self.state in ("win", "burn", "ash"):
            clicked = (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                       and self.restart_button.collidepoint(event.pos))
            if clicked or (event.type == pygame.KEYDOWN and event.key == pygame.K_r):
                self.reset()

    def update(self, dt):
        p = self.player
        if self.state in ("menu", "quiz"):
            return
        self.timer += dt
        if self.state == "play":
            keys = pygame.key.get_pressed()
            direction = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
            p.update(direction, self.platforms)
            p.x = min(p.x, TREE_X - 170)
            if p.y > H + 50:  # упал в яму: возвращаем перед ней
                left = max(a for a, _ in self.pits if a < p.x + p.w)
                p.x, p.y, p.vx, p.vy = left - 90, 300, 0, 0
            for item in self.items[:]:
                if p.rect.colliderect(item.rect):
                    self.items.remove(item)
                    self.collected += 1
                    play("collect.wav")
            if self.question_star is None and self.collected >= (self.answered + 1) * SWEETS_PER_QUESTION:
                self.spawn_question_star()
            if self.question_star is not None and p.rect.colliderect(self.question_star):
                self.question_star = None
                play("collect.wav")
                question = self.questions[self.answered]
                self.modal = QuizModal(question, self.answered + 1, self.fonts)
                self.state = "quiz"
        elif self.state == "run":
            p.update(1 if p.x < TREE_X - 190 else 0, self.platforms)
            if p.x >= TREE_X - 190:
                p.vx, self.timer = 0, 0
                self.state = "count" if self.score >= WIN_SCORE else "burn"
        elif self.state == "count" and self.timer > 4:
            self.state, self.timer = "win", 0
        elif self.state == "burn" and self.timer > 5:
            self.state, self.timer = "ash", 0
        self.cam = int(max(0, min(LEVEL_W - W, p.x - W * 0.4)))
        self.tree.update(self.state, self.cam)

    def draw_hud(self, surf):
        panel(surf, (19, 18, 260, 132), radius=18)
        sweets = min(self.collected - self.answered * SWEETS_PER_QUESTION, SWEETS_PER_QUESTION)
        if self.answered == QUESTION_COUNT:
            sweets = SWEETS_PER_QUESTION
        rows = (
            ("Сладости", f"{sweets}/{SWEETS_PER_QUESTION}", (244, 222, 168)),
            ("Вопрос", f"{min(self.answered + 1, QUESTION_COUNT)}/{QUESTION_COUNT}", (215, 229, 233)),
            ("Верные ответы", str(self.score), (211, 231, 208)),
        )
        for i, (label, value, fill) in enumerate(rows):
            y = 42 + i * 41
            pygame.draw.rect(surf, fill, (31, y - 15, 32, 30), border_radius=9)
            if i == 0:
                sweet_icon(surf, "cookie", 47, y)
            elif i == 1:
                text(surf, "?", self.hud_font, TEAL, center=(47, y))
            else:
                pygame.draw.lines(surf, GREEN, False, [(40, y), (45, y + 5), (54, y - 6)], 3)
            text(surf, label, self.label_font, DARK, midleft=(74, y))
            text(surf, value, self.hud_font, DARK, midright=(264, y))
            if i < len(rows) - 1:
                pygame.draw.line(surf, BORDER, (74, y + 20), (264, y + 20))

    def draw_menu(self, surf):
        big, mid, small = self.fonts
        panel(surf, (216, 87, 528, 354), radius=29)
        star(surf, (480, 152), 17, (198, 140, 63))
        text(surf, "Новогодний гномик", big, DARK, center=(480, 206))
        caption(surf, "Помоги гномику успеть на церемонию зажжения ёлочки!",
                mid, pygame.Rect(263, 226, 434, 67))
        text(surf, "Собери 10 сладостей и поймай звезду.", small, MUTED, center=(480, 315))
        button(surf, self.start_button, "Старт", mid)
        text(surf, "Бег — стрелки или A/D  •  Прыжок — пробел или W",
             small, MUTED, center=(480, 413))

    def draw_bubble(self, surf, message):
        _, mid, _ = self.fonts
        scene_ratio = self.final_scene.get_height() / H
        gnome = self.player.rect.move(-self.cam, 0)
        anchor_x = gnome.centerx
        anchor_y = round((gnome.top - 30) * scene_ratio)
        rect = pygame.Rect(0, anchor_y - 91, 318, 72)
        rect.centerx = anchor_x - 42
        rect.clamp_ip(pygame.Rect(16, 16, W - 32, H - 32))
        tail = [(anchor_x - 22, rect.bottom - 6),
                (anchor_x + 2, rect.bottom - 6), (anchor_x, anchor_y)]
        pygame.draw.polygon(surf, BORDER, tail)
        panel(surf, rect, WHITE, BORDER)
        inner = [(anchor_x - 19, rect.bottom - 5),
                 (anchor_x - 1, rect.bottom - 5), (anchor_x - 1, anchor_y - 3)]
        pygame.draw.polygon(surf, WHITE, inner)
        caption(surf, message, mid, rect.inflate(-26, -8))

    def draw_result(self, surf):
        _, mid, small = self.fonts
        won = self.state == "win"
        paper = (246, 239, 216) if won else (246, 230, 219)
        panel(surf, (19, 418, 922, 108), paper, BORDER)
        title = (f"Правильных ответов {self.score} из {QUESTION_COUNT}"
                 f"  •  Нужно минимум {WIN_SCORE}")
        text(surf, title, mid, DARK, topleft=(43, 436))
        reason = ("Ты набрал нужное число правильных ответов, и огни на ёлке зажглись."
                  if won else "Правильных ответов оказалось меньше шести, и ёлка сгорела.")
        for i, line in enumerate(wrap(reason, small, 605)):
            text(surf, line, small, MUTED, topleft=(44, 472 + i * 19))
        button(surf, self.restart_button, "Сыграть снова (R)", small)

    def draw(self):
        surf, world = self.screen, self.world
        t, cam = pygame.time.get_ticks() / 1000, self.cam
        self.scenery.draw(world, cam, t)
        for platform in self.platforms:
            platform.draw(world, cam)
        for item in self.items:
            item.draw(world, cam, t)
        if self.question_star is not None:
            x, y = self.question_star.move(-cam, 0).center
            y += round(math.sin(t * 4) * 4)
            halo = pygame.Surface((64, 64), pygame.SRCALPHA)
            pygame.draw.circle(halo, (255, 216, 111, 35), (32, 32), 29)
            pygame.draw.circle(halo, (255, 216, 111, 60), (32, 32), 23)
            world.blit(halo, (x - 32, y - 32))
            star(world, (x, y + 2), 20, (169, 113, 61))
            star(world, (x, y), 19, GOLD)
            star(world, (x, y - 1), 12, (255, 238, 171))
            star(world, (x + 20, y - 16), 3 + math.sin(t * 6), WHITE)
        self.tree.draw(world, cam, self.state, t)
        self.player.draw(world, cam, sad=self.state in ("burn", "ash"))
        self.scenery.flakes(world, t)

        if self.state == "menu":
            surf.blit(world, (0, 0))
            self.draw_menu(surf)
        else:
            finale = self.state in ("count", "win", "burn", "ash")
            if finale:
                surf.fill((30, 61, 73))
                pygame.transform.smoothscale(world, self.final_scene.get_size(), self.final_scene)
                surf.blit(self.final_scene, (0, 0))
            else:
                surf.blit(world, (0, 0))
            self.draw_hud(surf)

            if self.state == "play" and self.question_star is not None:
                panel(surf, (312, 25, 336, 49), radius=14)
                direction = "справа" if self.question_star.centerx > self.player.rect.centerx else "слева"
                text(surf, f"Звезда {direction}  •  Прыгни к ней", self.fonts[2], DARK, center=(480, 49))
            elif self.state == "play" and self.player.x > TREE_X - 450:
                panel(surf, (312, 25, 408, 49), radius=14)
                message = f"Осталось сладостей: {len(self.items)}. Вернись за ними!"
                text(surf, message, self.fonts[2], DARK, center=(516, 49))
            if finale:
                if self.state == "count":
                    words = ("Раз...", "Два...", "Три...", "Ёлочка, гори!")
                    self.draw_bubble(surf, words[min(int(self.timer), 3)])
                else:
                    message = ("Ура! Ёлочка горит! С Новым годом!" if self.state == "win"
                               else "О нет! Ёлка сгорела...")
                    self.draw_bubble(surf, message)
                    self.draw_result(surf)
            if self.state == "quiz":
                self.modal.draw(surf)
        pygame.display.flip()

    async def run(self):
        web = sys.platform == "emscripten"
        step = 1 / FPS
        elapsed = 0.0
        while True:
            dt = self.clock.tick(0 if web else FPS) / 1000
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    return
                self.handle(event)
            elapsed += min(dt, 0.05)
            while elapsed >= step:
                self.update(step)
                elapsed -= step
            self.draw()
            await asyncio.sleep(0)


if __name__ == "__main__":
    asyncio.run(Game().run())
