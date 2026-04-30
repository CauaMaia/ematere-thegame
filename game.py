import pygame
import math
import random
from player import Player
from enemy import Enemy


# ═══════════════════════════════════════════════════════════════════════════════
# DOOR
# ═══════════════════════════════════════════════════════════════════════════════
class Door:
    """
    Porta automática: abre quando o player se aproxima.
    Enquanto fechada bloqueia movimento e linha de visão dos inimigos.
    """
    OPEN_DIST = 58   # pixels para auto-abrir

    def __init__(self, cx, cy, horizontal: bool):
        """
        horizontal=True  → porta numa parede HORIZONTAL (gap corre da esquerda p/ direita)
        horizontal=False → porta numa parede VERTICAL   (gap corre de cima p/ baixo)
        """
        self.cx = cx
        self.cy = cy
        self.horizontal = horizontal
        self.open = False

        W = 18  # espessura da parede / da porta
        if horizontal:
            self.rect = pygame.Rect(cx - 40, cy - W // 2, 80, W)
        else:
            self.rect = pygame.Rect(cx - W // 2, cy - 40, W, 80)

    def try_open(self, player_rect: pygame.Rect):
        if not self.open:
            expanded = self.rect.inflate(self.OPEN_DIST * 2, self.OPEN_DIST * 2)
            if expanded.colliderect(player_rect):
                self.open = True

    def get_blocking_rect(self):
        """Retorna o rect de bloqueio (colisão + LOS) se fechada, senão None."""
        return None if self.open else self.rect

    def draw(self, surface):
        if not self.open:
            pygame.draw.rect(surface, (90, 55, 22), self.rect)
            pygame.draw.rect(surface, (65, 38, 12), self.rect, 2)
            # Maçaneta
            pygame.draw.circle(surface, (200, 155, 45),
                               (int(self.cx), int(self.cy)), 4)
        else:
            # Porta aberta: batente pequeno nas bordas
            R = self.rect
            T = 6
            if self.horizontal:
                pygame.draw.rect(surface, (65, 38, 12),
                                 pygame.Rect(R.left, R.top, T, R.height))
                pygame.draw.rect(surface, (65, 38, 12),
                                 pygame.Rect(R.right - T, R.top, T, R.height))
            else:
                pygame.draw.rect(surface, (65, 38, 12),
                                 pygame.Rect(R.left, R.top, R.width, T))
                pygame.draw.rect(surface, (65, 38, 12),
                                 pygame.Rect(R.left, R.bottom - T, R.width, T))


# ═══════════════════════════════════════════════════════════════════════════════
# SCORE
# ═══════════════════════════════════════════════════════════════════════════════
# Pontos base por tipo de morte
KILL_BASE = {
    'shoot':  150,   # tiro — padrão
    'melee':  350,   # soco — mais habilidoso
    'throw':  250,   # arma jogada
    'claude': 100,   # especial — mais fácil
}
# Labels e cores dos tipos de morte
KILL_META = {
    'shoot':  ('TIRO',       (255, 200,  50)),
    'melee':  ('SOCO',       (255,  90,  30)),
    'throw':  ('ARREMESSO',  (100, 220, 255)),
    'claude': ('CLAUDE',     ( 90, 160, 255)),
}
EXPOSURE_MULT = 1.6   # bônus: inimigo estava te atacando quando morreu
STEALTH_MULT  = 1.4   # bônus: inimigo em patrulha, não tinha te visto

# Postos de recarga no mapa (x, y)
RELOAD_STATIONS = [
    (215.0, 200.0),   # Sala A (canto superior)
    (600.0, 360.0),   # Corredor central
    (1110.0, 200.0),  # Suite D (canto superior)
    (870.0, 600.0),   # Estudo H
]


class ScoreSystem:
    COMBO_TIMEOUT = 3.8

    def __init__(self):
        self.score = 0
        self.combo = 0
        self.multiplier = 1
        self.combo_timer = 0.0
        self.popups = []
        self.kill_history = []

    def register_kill(self, x, y, kill_type='shoot', exposed=False, stealth=False):
        self.combo += 1
        self.combo_timer = self.COMBO_TIMEOUT
        self.multiplier = 1 + (self.combo - 1) // 2

        base = KILL_BASE.get(kill_type, 150)
        if exposed:
            bonus = EXPOSURE_MULT
        elif stealth:
            bonus = STEALTH_MULT
        else:
            bonus = 1.0
        pts = int(base * self.multiplier * bonus)
        self.score += pts

        label, col = KILL_META.get(kill_type, ('KILL', (255, 200, 50)))
        if exposed:
            tag = ' EXPOSIÇÃO!'
        elif stealth:
            tag = ' FURTIVO!'
        else:
            tag = ''
        self.popups.append([f"+{pts}  {label}{tag}", float(x), float(y), 1.8, col])

        self.kill_history.append({
            'n':       len(self.kill_history) + 1,
            'pts':     pts,
            'mult':    self.multiplier,
            'combo':   self.combo,
            'type':    label,
            'exposed': exposed,
            'stealth': stealth,
            'running': self.score,
        })

    def update(self, dt):
        self.combo_timer -= dt
        if self.combo_timer <= 0:
            self.combo = 0
            self.multiplier = 1
        for p in self.popups:
            p[2] -= 38 * dt
            p[3] -= dt
        self.popups = [p for p in self.popups if p[3] > 0]

    def draw(self, surface, sw):
        fb = pygame.font.SysFont(None, 42)
        fs = pygame.font.SysFont(None, 26)

        st = fb.render(f"{self.score:06d}pts", True, (255, 215, 70))
        surface.blit(st, (sw - st.get_width() - 12, 10))

        if self.combo > 1:
            ct = fs.render(f"COMBO x{self.multiplier}  ({self.combo} kills)", True, (255, 135, 35))
            surface.blit(ct, (sw - ct.get_width() - 12, 50))
            bw = 140
            fill = max(0, self.combo_timer / self.COMBO_TIMEOUT)
            pygame.draw.rect(surface, (75, 35, 8), (sw - bw - 12, 72, bw, 8))
            pygame.draw.rect(surface, (255, 135, 35), (sw - bw - 12, 72, int(bw * fill), 8))

        for p in self.popups:
            base_col = p[4] if len(p) > 4 else (255, 200, 50)
            fade = p[3] / 1.8
            col = tuple(int(c * fade) for c in base_col)
            txt = fs.render(p[0], True, col)
            surface.blit(txt, txt.get_rect(center=(int(p[1]), int(p[2]))))


# ═══════════════════════════════════════════════════════════════════════════════
# CAMERA
# ═══════════════════════════════════════════════════════════════════════════════
class Camera:
    def __init__(self, sw, sh):
        self.ox = 0
        self.oy = 0
        self.sw = sw
        self.sh = sh

    def update(self, px, py, ww, wh):
        self.ox = max(0, min(int(px - self.sw // 2), ww - self.sw))
        self.oy = max(0, min(int(py - self.sh // 2), wh - self.sh))


# ═══════════════════════════════════════════════════════════════════════════════
# LEVEL BUILDER
# ═══════════════════════════════════════════════════════════════════════════════
#
#  Layout do apartamento (world 1280 × 760):
#
#  x:  180   460   740   1020  1240
#  y:
#  60  +-----+-----+-----+----------+
#      |  A  |  B  |  C  |          |
#      | Sala|Qrt1 |Qrt2 |    D     |
#  300 +--D--+--D--+--D--+  Master  |
#      |         CORREDOR |    D    |
#  420 +--D--+--D--+--D--+----------+
#      |  F  |  G  |  H  |
#      |Coz. |Bnh. |Estudo|
#  720 +-----+-----+------+
#
#  Fora: x=0-180 → calçada + carro
#
T = 18   # espessura padrão das paredes

def _h_wall(x1, x2, y, gap_cx=None, gap_w=82):
    """Parede horizontal de x1 a x2 na altura y, com gap opcional."""
    rects = []
    if gap_cx is None:
        rects.append(pygame.Rect(x1, y - T // 2, x2 - x1, T))
    else:
        gl = gap_cx - gap_w // 2
        gr = gap_cx + gap_w // 2
        if x1 < gl:
            rects.append(pygame.Rect(x1, y - T // 2, gl - x1, T))
        if gr < x2:
            rects.append(pygame.Rect(gr, y - T // 2, x2 - gr, T))
    return rects

def _v_wall(x, y1, y2, gap_cy=None, gap_h=82):
    """Parede vertical de y1 a y2 na posição x, com gap opcional."""
    rects = []
    if gap_cy is None:
        rects.append(pygame.Rect(x - T // 2, y1, T, y2 - y1))
    else:
        gt = gap_cy - gap_h // 2
        gb = gap_cy + gap_h // 2
        if y1 < gt:
            rects.append(pygame.Rect(x - T // 2, y1, T, gt - y1))
        if gb < y2:
            rects.append(pygame.Rect(x - T // 2, gb, T, y2 - gb))
    return rects

WORLD_W = 1280
WORLD_H = 760

# Limites das salas (interior)
BX  = 180    # left da fachada (x do edifício)
BY  = 60     # top do edifício
BR  = 1240   # right do edifício
BB  = 720    # bottom do edifício

MID_Y1 = 300   # horizontal entre top rooms e corredor
MID_Y2 = 420   # horizontal entre corredor e bottom rooms
DIV_B   = 460  # vertical A/B e F/G
DIV_C   = 740  # vertical B/C e G/H
DIV_D   = 1020 # vertical C+/D e H+/D

# Portas (cx, cy) nas paredes
DOOR_FRONT = (BX,  360)          # fachada → corredor
DOOR_A_COR = (320, MID_Y1)       # sala A ↔ corredor
DOOR_B_COR = (600, MID_Y1)       # sala B ↔ corredor
DOOR_C_COR = (880, MID_Y1)       # sala C ↔ corredor
DOOR_D_COR = (DIV_D, 360)        # corredor ↔ master D
DOOR_F_COR = (320, MID_Y2)       # corredor ↔ cozinha F
DOOR_G_COR = (600, MID_Y2)       # corredor ↔ banheiro G
DOOR_H_COR = (880, MID_Y2)       # corredor ↔ estudo H


def build_walls():
    walls = []

    # Paredes externas do edifício
    walls += _h_wall(BX, BR,  BY)          # topo
    walls += _h_wall(BX, BR,  BB)          # base
    walls += _v_wall(BR, BY,  BB)          # direita

    # Fachada esquerda com gap para porta frontal
    walls += _v_wall(BX, BY, BB, gap_cy=DOOR_FRONT[1], gap_h=84)

    # Divisória horizontal y=300 (A,B,C / corredor)
    walls += _h_wall(BX,    DIV_D, MID_Y1, gap_cx=DOOR_A_COR[0])
    walls[-1:]  # já inclui gap A
    # Refaz com os três gaps
    walls = [w for w in walls if not (w.top in range(MID_Y1 - T, MID_Y1 + T)
                                       and w.left >= BX and w.right <= DIV_D)]
    walls += _h_wall(BX, DIV_D, MID_Y1, gap_cx=DOOR_A_COR[0])  # gap A
    # Corrijo: preciso de três gaps separados; uso helper manual
    # Limpa as erradas e reconstrói:
    walls = [w for w in walls
             if not (abs(w.centery - MID_Y1) < T and BX <= w.left and w.right <= DIV_D)]

    # y=300 com três gaps
    seg_y300 = []
    # x= BX → gap_A_left
    gaA_l = DOOR_A_COR[0] - 41;  gaA_r = DOOR_A_COR[0] + 41
    gaB_l = DOOR_B_COR[0] - 41;  gaB_r = DOOR_B_COR[0] + 41
    gaC_l = DOOR_C_COR[0] - 41;  gaC_r = DOOR_C_COR[0] + 41
    for (x1, x2) in [(BX, gaA_l), (gaA_r, gaB_l), (gaB_r, gaC_l), (gaC_r, DIV_D)]:
        if x2 > x1:
            seg_y300.append(pygame.Rect(x1, MID_Y1 - T // 2, x2 - x1, T))
    walls += seg_y300

    # y=420 com três gaps
    gfA_l = DOOR_F_COR[0] - 41;  gfA_r = DOOR_F_COR[0] + 41
    gfB_l = DOOR_G_COR[0] - 41;  gfB_r = DOOR_G_COR[0] + 41
    gfC_l = DOOR_H_COR[0] - 41;  gfC_r = DOOR_H_COR[0] + 41
    for (x1, x2) in [(BX, gfA_l), (gfA_r, gfB_l), (gfB_r, gfC_l), (gfC_r, DIV_D)]:
        if x2 > x1:
            walls.append(pygame.Rect(x1, MID_Y2 - T // 2, x2 - x1, T))

    # Divisórias verticais entre salas top (sem portas – acesso só pelo corredor)
    walls += _v_wall(DIV_B, BY, MID_Y1)
    walls += _v_wall(DIV_C, BY, MID_Y1)

    # Divisórias verticais entre salas bottom
    walls += _v_wall(DIV_B, MID_Y2, BB)
    walls += _v_wall(DIV_C, MID_Y2, BB)

    # Parede vertical x=1020 (divide corredor da suite D), com gap para porta
    gd_t = DOOR_D_COR[1] - 41;  gd_b = DOOR_D_COR[1] + 41
    for (y1, y2) in [(BY, gd_t), (gd_b, BB)]:
        if y2 > y1:
            walls.append(pygame.Rect(DIV_D - T // 2, y1, T, y2 - y1))

    return walls


def build_doors():
    doors = []
    # Frente: porta na fachada VERTICAL → horizontal=False
    doors.append(Door(DOOR_FRONT[0], DOOR_FRONT[1], horizontal=False))
    # Passagens horizontais (parede HORIZONTAL) → horizontal=True
    for cx, cy in [DOOR_A_COR, DOOR_B_COR, DOOR_C_COR,
                   DOOR_F_COR, DOOR_G_COR, DOOR_H_COR]:
        doors.append(Door(cx, cy, horizontal=True))
    # Passagem para suite D (parede VERTICAL) → horizontal=False
    doors.append(Door(DOOR_D_COR[0], DOOR_D_COR[1], horizontal=False))
    return doors


def build_enemies():
    P = lambda pts: pts  # alias legível

    # ── Sala A (x=180-460, y=60-300) ─────────────────────────────────────────
    enemies = [
        Enemy(240, 130, has_gun=True,  start_angle=90,
              patrol_points=P([(215,90),(430,90),(430,270),(215,270)])),
        Enemy(390, 220, has_gun=False, start_angle=180,
              patrol_points=P([(390,90),(390,270)])),

        # ── Sala B (x=460-740, y=60-300) ─────────────────────────────────────
        Enemy(530, 100, has_gun=True,  start_angle=0,
              patrol_points=P([(480,80),(720,80)])),
        Enemy(680, 220, has_gun=True,  start_angle=270,
              patrol_points=P([(480,220),(720,220),(720,80)])),

        # ── Sala C (x=740-1020, y=60-300) ────────────────────────────────────
        Enemy(810, 110, has_gun=True,  start_angle=0,
              patrol_points=P([(760,80),(1000,80),(1000,270)])),
        Enemy(960, 240, has_gun=False, start_angle=180,
              patrol_points=P([(760,270),(1000,270)])),

        # ── Suite D (x=1020-1240, y=60-720) ──────────────────────────────────
        Enemy(1110, 140, has_gun=True,  start_angle=270,
              patrol_points=P([(1040,80),(1220,80),(1220,340)])),
        Enemy(1170, 520, has_gun=True,  start_angle=180,
              patrol_points=P([(1040,420),(1220,420),(1220,700),(1040,700)])),
        Enemy(1060, 650, has_gun=False, start_angle=0,
              patrol_points=P([(1040,620),(1190,620)])),

        # ── Corredor central (x=180-1020, y=300-420) ─────────────────────────
        Enemy(480, 358, has_gun=True,  start_angle=0,
              patrol_points=P([(200,340),(990,340)])),

        # ── Cozinha F (x=180-460, y=420-720) ─────────────────────────────────
        Enemy(260, 490, has_gun=True,  start_angle=90,
              patrol_points=P([(200,450),(430,450),(430,700),(200,700)])),
        Enemy(390, 650, has_gun=False, start_angle=0,
              patrol_points=P([(200,650),(430,650)])),

        # ── Banheiro G (x=460-740, y=420-720) ────────────────────────────────
        Enemy(600, 560, has_gun=False, start_angle=90,
              patrol_points=P([(480,450),(720,450),(720,700),(480,700)])),

        # ── Estudo H (x=740-1020, y=420-720) ─────────────────────────────────
        Enemy(880, 520, has_gun=True,  start_angle=270,
              patrol_points=P([(760,450),(1000,450),(1000,700),(760,700)])),
    ]
    return enemies


# ═══════════════════════════════════════════════════════════════════════════════
# FLOOR SURFACE
# ═══════════════════════════════════════════════════════════════════════════════
def build_floor(walls):
    surf = pygame.Surface((WORLD_W, WORLD_H))
    surf.fill((22, 18, 22))  # fundo padrão

    # Calçada / exterior
    pygame.draw.rect(surf, (38, 38, 42), pygame.Rect(0, 0, BX + 10, WORLD_H))
    # Listra de calçada
    pygame.draw.rect(surf, (52, 52, 58), pygame.Rect(BX - 40, 0, 48, WORLD_H))

    # Pisos das salas
    room_floors = [
        (pygame.Rect(BX, BY,     DIV_B - BX,  MID_Y1 - BY),   (68, 50, 33)),   # A – madeira
        (pygame.Rect(DIV_B, BY,  DIV_C - DIV_B, MID_Y1 - BY), (42, 50, 62)),   # B – carpete azul
        (pygame.Rect(DIV_C, BY,  DIV_D - DIV_C, MID_Y1 - BY), (52, 48, 38)),   # C – bege
        (pygame.Rect(DIV_D, BY,  BR - DIV_D,  BB - BY),        (55, 32, 55)),   # D – roxo
        (pygame.Rect(BX, MID_Y1, DIV_D - BX,  MID_Y2 - MID_Y1), (44, 44, 44)),# Corredor – cinza
        (pygame.Rect(BX, MID_Y2, DIV_B - BX,  BB - MID_Y2),   (36, 56, 44)),   # F – verde
        (pygame.Rect(DIV_B,MID_Y2,DIV_C-DIV_B,BB-MID_Y2),     (56, 56, 62)),   # G – claro
        (pygame.Rect(DIV_C,MID_Y2,DIV_D-DIV_C,BB-MID_Y2),     (36, 40, 58)),   # H – azul
    ]
    for rect, col in room_floors:
        pygame.draw.rect(surf, col, rect)
        # Grade sutil
        r, g, b = col
        grid_col = (max(0, r - 8), max(0, g - 8), max(0, b - 8))
        tile = 32
        for gy in range(rect.top, rect.bottom, tile):
            pygame.draw.line(surf, grid_col, (rect.left, gy), (rect.right, gy))
        for gx in range(rect.left, rect.right, tile):
            pygame.draw.line(surf, grid_col, (gx, rect.top), (gx, rect.bottom))

    # Carro exterior
    car = _car_rect()
    pygame.draw.rect(surf, (40, 80, 150), car)
    pygame.draw.rect(surf, (25, 55, 115), car.inflate(-8, -20))
    pygame.draw.rect(surf, (20, 20, 20), car, 2)
    # Rodas
    for wx, wy in [(car.left + 8, car.top + 10), (car.right - 8, car.top + 10),
                   (car.left + 8, car.bottom - 10), (car.right - 8, car.bottom - 10)]:
        pygame.draw.circle(surf, (15, 15, 15), (wx, wy), 8)

    # Decoração de móveis (sem colisão, visual apenas)
    _draw_furniture(surf)

    # Paredes
    for w in walls:
        pygame.draw.rect(surf, (30, 25, 35), w)
        pygame.draw.rect(surf, (20, 15, 22), w, 2)

    return surf


def _car_rect():
    return pygame.Rect(22, 300, 100, 140)


def _draw_furniture(surf):
    furn = [
        # Sala A: sofá + TV
        ((185, 68, 250, 40), (60, 40, 20)),
        ((340, 68, 80, 16), (20, 20, 20)),
        # Sala B: cama
        ((465, 68, 120, 160), (80, 60, 90)),
        ((465, 68, 120, 30),  (100, 80, 110)),
        # Sala C: escrivaninha
        ((745, 68, 240, 50), (50, 40, 25)),
        # Suite D: cama grande
        ((1025, 68, 200, 200), (75, 50, 75)),
        ((1025, 68, 200, 35),  (95, 70, 95)),
        ((1025, 450, 200, 260), (60, 35, 60)),
        # Corredor: capacho
        ((BX + 10, MID_Y1 + 5, 60, 30), (35, 35, 35)),
        # Cozinha F: balcão
        ((185, MID_Y2 + 5, 260, 35), (45, 35, 20)),
        # Estudo H: mesa
        ((745, MID_Y2 + 10, 160, 60), (40, 35, 22)),
    ]
    for (x, y, w, h), col in furn:
        pygame.draw.rect(surf, col, pygame.Rect(x, y, w, h))
        pygame.draw.rect(surf, (max(0,col[0]-15), max(0,col[1]-15), max(0,col[2]-15)),
                         pygame.Rect(x, y, w, h), 2)


# ═══════════════════════════════════════════════════════════════════════════════
# GAME
# ═══════════════════════════════════════════════════════════════════════════════
MUSIC_GAMEPLAY = "/Users/2423dtidigital/Downloads/Scattle - Knock Knock - Scattle (youtube).mp3"
MUSIC_END      = "/Users/2423dtidigital/Downloads/Miami (Original Mix) - Jasper Byrne (youtube).mp3"

# Intervalo (segundos) entre cada linha aparecer na animação final
END_LINE_INTERVAL = 0.38


class Game:
    STATE_INTRO   = "intro"
    STATE_PLAYING = "playing"
    STATE_WIN     = "win"
    STATE_LOSE    = "lose"

    def __init__(self, screen):
        self.screen   = screen
        self.sw, self.sh = screen.get_size()
        self.state = self.STATE_INTRO
        self._music_state = None   # controla qual faixa está tocando
        self._play_music(MUSIC_GAMEPLAY)
        self._reset()

    def _play_music(self, path):
        if self._music_state == path:
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(0.35)
            pygame.mixer.music.play(-1)
            self._music_state = path
        except Exception:
            pass  # sem mixer ou arquivo não encontrado

    def _reset(self):
        self.walls   = build_walls()
        self.doors   = build_doors()
        self.enemies = build_enemies()
        self.player  = Player(130, 360)   # começa na calçada, perto do carro
        self.score   = ScoreSystem()
        self.camera  = Camera(self.sw, self.sh)
        self.floor   = build_floor(self.walls)
        self.gun_pickups = []
        self.flash_timer = 0.0
        self.return_msg_alpha = 0.0
        self._claude_target = None
        # Estado da animação da tela final
        self._end_timer    = 0.0
        self._end_revealed = 0    # quantas linhas já apareceram
        self._end_score    = 0    # score exibido (conta progressivamente)
        self._end_done     = False
        self._intro_sel    = 0    # item selecionado no menu da intro
        self._shoot_lock   = 0    # frames a ignorar clique após sair do menu

    _INTRO_OPTIONS = ['START GAME', 'EXIT GAME']

    # ── Events ────────────────────────────────────────────────────────────────
    def handle_event(self, event):
        if self.state == self.STATE_INTRO:
            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_UP, pygame.K_w):
                    self._intro_sel = (self._intro_sel - 1) % len(self._INTRO_OPTIONS)
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    self._intro_sel = (self._intro_sel + 1) % len(self._INTRO_OPTIONS)
                elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if self._intro_sel == 0:
                        self.state = self.STATE_PLAYING
                    else:
                        pygame.event.post(pygame.event.Event(pygame.QUIT))
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self.state = self.STATE_PLAYING
                self._shoot_lock = 4   # ignora clique por 4 frames
            return

        if self.state in (self.STATE_WIN, self.STATE_LOSE):
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self._reset()
                self.state = self.STATE_PLAYING
                self._play_music(MUSIC_GAMEPLAY)
            return

        if self.state != self.STATE_PLAYING:
            return

        if event.type == pygame.MOUSEBUTTONDOWN and self._shoot_lock <= 0:
            if event.button == 1:
                # Lê ANTES do update limpar a flag
                self.player.fired_this_frame = False
                self.player.shoot()
                if self.player.fired_this_frame:
                    self._alert_enemies_sound(*self.player.fired_pos)
            elif event.button == 3:
                self.player.throw_weapon()

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_f:
                self._do_melee()
            if event.key == pygame.K_e:
                self._do_special()
            if event.key == pygame.K_g:
                self._try_pickup()

        if event.type == pygame.USEREVENT + 1:
            self._claude_kill_delayed()

    def _alert_enemies_sound(self, gx, gy):
        for e in self.enemies:
            if e.alive:
                e.hear_gunshot(gx, gy)

    def _do_melee(self):
        alive = [e for e in self.enemies if e.alive]
        for e in self.player.melee(alive, self._obstacle_rects()):
            exposed = (e.state == e.STATE_CHASE)
            stealth = (e.state == e.STATE_PATROL)
            e.kill()
            self.score.register_kill(e.x, e.y, kill_type='melee', exposed=exposed, stealth=stealth)
            self.flash_timer = 0.05
            if e.has_gun:
                self._drop_gun(e.x + 14, e.y, ammo=e.ammo)

    def _do_special(self):
        alive = [e for e in self.enemies if e.alive]
        target = self.player.use_special(alive)
        if target:
            self._claude_target = target
            pygame.time.set_timer(pygame.USEREVENT + 1, 1900, 1)

    def _claude_kill_delayed(self):
        t = self._claude_target
        if t and t.alive:
            exposed = (t.state == t.STATE_CHASE)
            stealth = (t.state == t.STATE_PATROL)
            t.kill()
            self.score.register_kill(t.x, t.y, kill_type='claude', exposed=exposed, stealth=stealth)
            self.flash_timer = 0.05
            if t.has_gun:
                self._drop_gun(t.x + 14, t.y, ammo=t.ammo)
        self._claude_target = None

    def _try_pickup(self):
        pr = self.player.get_rect()
        # Pega arma do chão
        for i, pk in enumerate(self.gun_pickups):
            gx, gy, ammo = pk['x'], pk['y'], pk['ammo']
            if pygame.Rect(gx - 18, gy - 18, 36, 36).colliderect(pr):
                self.player.pick_up_gun(ammo)
                self.gun_pickups.pop(i)
                return
        # Recarrega no posto de recarga (se tiver arma)
        if self.player.has_gun and self.player.ammo < self.player.MAX_AMMO:
            for sx, sy in RELOAD_STATIONS:
                if math.hypot(sx - self.player.x, sy - self.player.y) < 42:
                    self.player.ammo = self.player.MAX_AMMO
                    self.score.popups.append(
                        ["RECARREGADO!", float(self.player.x), float(self.player.y) - 20, 1.4,
                         (100, 255, 120)])
                    return

    def _drop_gun(self, x, y, ammo=None):
        """Derruba uma arma no chão com ammo balas."""
        if ammo is None:
            ammo = random.randint(2, 5)
        self.gun_pickups.append({'x': float(x), 'y': float(y), 'ammo': int(ammo)})

    # ── Update ────────────────────────────────────────────────────────────────
    def update(self, dt):
        if self.state == self.STATE_WIN:
            self._update_end_animation(dt)
            return
        if self.state != self.STATE_PLAYING:
            return

        # Watchdog: reinicia a música só se ela parou SEM querer (inimigos ainda vivos)
        all_alive = any(e.alive for e in self.enemies)
        if all_alive and not pygame.mixer.music.get_busy():
            self._music_state = None
            self._play_music(MUSIC_GAMEPLAY)

        # Mouse → coords de mundo
        mx, my = pygame.mouse.get_pos()
        wx = mx + self.camera.ox
        wy = my + self.camera.oy
        self.player.aim_at(wx, wy)

        # Obstacles: paredes + portas fechadas
        obstacles = self._obstacle_rects()

        keys = pygame.key.get_pressed()
        self.player.move(keys, obstacles, dt)

        # Decrementa lock de tiro (proteção contra clique do menu)
        if self._shoot_lock > 0:
            self._shoot_lock -= 1

        # Tiro emitido por hold de botão (não pelo evento, para auto-fire suave)
        if pygame.mouse.get_pressed()[0] and self._shoot_lock <= 0:
            prev = self.player.fired_this_frame
            self.player.shoot()
            if self.player.fired_this_frame and not prev:
                self._alert_enemies_sound(*self.player.fired_pos)

        self.player.update(dt)
        self.score.update(dt)
        self.flash_timer = max(0, self.flash_timer - dt)

        # Portas auto-abrem: player e inimigos em chase/sound podem abrir
        pr = self.player.get_rect()
        for door in self.doors:
            door.try_open(pr)
            for e in self.enemies:
                if e.alive and e.state in (e.STATE_CHASE, e.STATE_SOUND):
                    door.try_open(e.get_rect())

        # Obstáculos recalculados após portas abrirem
        obstacles = self._obstacle_rects()

        for e in self.enemies:
            if e.alive:
                e.update(dt, self.player, obstacles)

        # Inimigos que ficaram sem bala: vão buscar arma no chão ou posto de recarga
        for e in self.enemies:
            if e.alive and e.needs_reload():
                # Verifica se há arma no chão por perto
                nearby = None
                best_d = 220.0
                for pk in self.gun_pickups:
                    d = math.hypot(pk['x'] - e.x, pk['y'] - e.y)
                    if d < best_d:
                        best_d = d
                        nearby = pk
                if nearby:
                    e.set_reload_target(nearby['x'], nearby['y'], seeking_pickup=True)
                else:
                    sx, sy = min(RELOAD_STATIONS, key=lambda s: math.hypot(s[0]-e.x, s[1]-e.y))
                    e.set_reload_target(sx, sy, seeking_pickup=False)

        # Inimigos chegando a pickup de arma no chão
        for e in self.enemies:
            if e.alive and e.state == e.STATE_RELOAD and e._seeking_pickup:
                for i, pk in enumerate(self.gun_pickups):
                    if math.hypot(pk['x']-e.x, pk['y']-e.y) < 30:
                        e.has_gun = True
                        e.ammo    = pk['ammo']
                        e._reload_target  = None
                        e._seeking_pickup = False
                        e.state = e.STATE_PATROL
                        self.gun_pickups.pop(i)
                        break

        # Inimigos sem arma: coleta oportunista de arma próxima no chão
        for e in self.enemies:
            if e.alive and not e.has_gun:
                for i, pk in enumerate(self.gun_pickups):
                    if math.hypot(pk['x']-e.x, pk['y']-e.y) < 28:
                        e.has_gun = True
                        e.ammo    = pk['ammo']
                        self.gun_pickups.pop(i)
                        break

        self._check_bullet_collisions(obstacles)
        self._check_thrown_collisions()
        self._check_enemy_melee()

        self.camera.update(self.player.x, self.player.y, WORLD_W, WORLD_H)

        # HUD de retorno pulsa
        all_dead = all(not e.alive for e in self.enemies)
        if all_dead:
            self.return_msg_alpha = (self.return_msg_alpha + dt * 280) % 510
        else:
            self.return_msg_alpha = 0

        self._check_win_lose()

    def _update_end_animation(self, dt):
        """Atualiza o estado da animação de pontuação na tela de vitória."""
        if self._end_done:
            return
        self._end_timer += dt
        history = self.score.kill_history
        self._end_revealed = min(len(history),
                                 int(self._end_timer / END_LINE_INTERVAL))
        if self._end_revealed > 0:
            target = history[self._end_revealed - 1]['running']
            # score exibido sobe rapidamente até o target da última linha revelada
            diff = target - self._end_score
            self._end_score = min(target, self._end_score + max(1, int(diff * 12 * dt)))
        if self._end_revealed >= len(history) and self._end_score >= self.score.score:
            self._end_score = self.score.score
            self._end_done = True

    def _obstacle_rects(self):
        obs = list(self.walls)
        for door in self.doors:
            dr = door.get_blocking_rect()
            if dr:
                obs.append(dr)
        return obs

    def _check_bullet_collisions(self, obstacles):
        alive = [e for e in self.enemies if e.alive]

        for b in self.player.bullets:
            if not b.alive:
                continue
            if not (0 <= b.x <= WORLD_W and 0 <= b.y <= WORLD_H):
                b.alive = False; continue
            br = b.get_rect()
            if any(br.colliderect(o) for o in obstacles):
                b.alive = False; continue
            for e in alive:
                if br.colliderect(e.get_rect()):
                    b.alive = False
                    exposed = (e.state == e.STATE_CHASE)
                    stealth = (e.state == e.STATE_PATROL)
                    e.kill()
                    self.score.register_kill(e.x, e.y, kill_type='shoot', exposed=exposed, stealth=stealth)
                    self.flash_timer = 0.06
                    if e.has_gun:
                        self._drop_gun(e.x + 14, e.y, ammo=e.ammo)
                    break

        for e in alive:
            for b in e.bullets:
                if not b.alive:
                    continue
                if not (0 <= b.x <= WORLD_W and 0 <= b.y <= WORLD_H):
                    b.alive = False; continue
                if any(b.get_rect().colliderect(o) for o in obstacles):
                    b.alive = False; continue
                if b.get_rect().colliderect(self.player.get_rect()):
                    b.alive = False
                    self.player.alive = False

    def _check_thrown_collisions(self):
        alive = [e for e in self.enemies if e.alive]
        obstacles = self._obstacle_rects()
        for tw in self.player.thrown_weapons:
            if not tw.alive:
                continue
            tr = tw.get_rect()
            if any(tr.colliderect(o) for o in obstacles):
                tw.alive = False
                self._drop_gun(tw.x, tw.y, ammo=tw.ammo)
                continue
            for e in alive:
                if tr.colliderect(e.get_rect()):
                    tw.alive = False
                    exposed = (e.state == e.STATE_CHASE)
                    stealth = (e.state == e.STATE_PATROL)
                    e.kill()
                    self.score.register_kill(e.x, e.y, kill_type='throw', exposed=exposed, stealth=stealth)
                    self.flash_timer = 0.06
                    self._drop_gun(tw.x, tw.y, ammo=tw.ammo)
                    if e.has_gun:
                        self._drop_gun(e.x + 18, e.y, ammo=e.ammo)
                    break

    def _check_enemy_melee(self):
        for e in [e for e in self.enemies if e.alive and not e.has_gun]:
            if e.state == e.STATE_CHASE:
                dist = math.hypot(e.x - self.player.x, e.y - self.player.y)
                if dist <= e.MELEE_RANGE:
                    self.player.alive = False

    def _check_win_lose(self):
        if not self.player.alive and self.state == self.STATE_PLAYING:
            self.state = self.STATE_LOSE
            return
        all_dead = all(not e.alive for e in self.enemies)
        if all_dead and self.state == self.STATE_PLAYING:
            # Para a música assim que o último inimigo cai
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
                self._music_state = None
            car = _car_rect()
            if car.inflate(30, 30).colliderect(self.player.get_rect()):
                self.state = self.STATE_WIN
                self._play_music(MUSIC_END)

    # ── Draw ──────────────────────────────────────────────────────────────────
    def draw(self):
        if self.state == self.STATE_INTRO:
            self._draw_intro(); return

        # Mundo no offset da câmera
        world = self.floor.copy()

        # Postos de recarga
        font_rs = pygame.font.SysFont(None, 15)
        for sx, sy in RELOAD_STATIONS:
            # Caixinha de munição
            pygame.draw.rect(world, (50, 90, 50), pygame.Rect(int(sx)-12, int(sy)-10, 24, 20))
            pygame.draw.rect(world, (80, 170, 80), pygame.Rect(int(sx)-12, int(sy)-10, 24, 20), 2)
            # Cruz
            pygame.draw.line(world, (80, 200, 80), (int(sx), int(sy)-7), (int(sx), int(sy)+7), 2)
            pygame.draw.line(world, (80, 200, 80), (int(sx)-5, int(sy)), (int(sx)+5, int(sy)), 2)
            # Label
            lbl = font_rs.render("G=Rec.", True, (120, 220, 120))
            world.blit(lbl, lbl.get_rect(center=(int(sx), int(sy)+18)))

        # Pickups de arma
        font_pk = pygame.font.SysFont(None, 16)
        for pk in self.gun_pickups:
            gx, gy, ammo = pk['x'], pk['y'], pk['ammo']
            # Corpo da arma
            pygame.draw.rect(world, (120, 80, 28),
                             pygame.Rect(gx - 10, gy - 4, 20, 8))
            pygame.draw.rect(world, (200, 155, 75),
                             pygame.Rect(gx - 10, gy - 4, 20, 8), 1)
            # Balas restantes como bolinhas minúsculas
            for i in range(ammo):
                col = (255, 220, 50) if i < ammo else (50, 50, 50)
                pygame.draw.circle(world, col, (int(gx) - 8 + i * 5, int(gy) - 9), 2)
            # Texto G para pickup
            txt = font_pk.render("G", True, (200, 200, 100))
            world.blit(txt, txt.get_rect(center=(int(gx), int(gy) + 12)))

        # Portas
        for door in self.doors:
            door.draw(world)

        # Inimigos mortos (chão)
        for e in self.enemies:
            if not e.alive:
                e.draw(world)

        # Inimigos vivos
        for e in self.enemies:
            if e.alive:
                e.draw(world)

        # Player
        if self.player.alive:
            self.player.draw(world)

        # Indicador de carro (quando todos mortos)
        all_dead = all(not e.alive for e in self.enemies)
        if all_dead:
            car = _car_rect()
            alpha = int(abs(math.sin(pygame.time.get_ticks() / 300)) * 200)
            car_glow = pygame.Surface((car.width + 20, car.height + 20), pygame.SRCALPHA)
            pygame.draw.rect(car_glow, (50, 255, 50, alpha),
                             car_glow.get_rect(), 3)
            world.blit(car_glow, (car.x - 10, car.y - 10))

        self.screen.blit(world, (-self.camera.ox, -self.camera.oy))

        # Flash de kill
        if self.flash_timer > 0:
            fs = pygame.Surface((self.sw, self.sh), pygame.SRCALPHA)
            fs.fill((255, 40, 40, 55))
            self.screen.blit(fs, (0, 0))

        self._draw_hud()

        if self.state == self.STATE_WIN:
            self._draw_win_screen()
        elif self.state == self.STATE_LOSE:
            self._draw_lose_screen()

    def _draw_hud(self):
        self.score.draw(self.screen, self.sw)
        self.player.draw_hud(self.screen, self.sw, self.sh)

        alive_count = sum(1 for e in self.enemies if e.alive)
        total = len(self.enemies)

        font  = pygame.font.SysFont(None, 26)
        font2 = pygame.font.SysFont(None, 20)

        # Contador de inimigos
        ec = font.render(f"INIMIGOS: {alive_count}/{total}", True,
                         (200, 80, 80) if alive_count > 0 else (80, 200, 80))
        self.screen.blit(ec, ec.get_rect(center=(self.sw // 2, 14)))

        # Mensagem de objetivo
        if alive_count == 0:
            pulse = int(abs(math.sin(pygame.time.get_ticks() / 400)) * 255)
            obj = font.render("VOLTE PARA O CARRO!", True, (50, pulse, 50))
            self.screen.blit(obj, obj.get_rect(center=(self.sw // 2, 36)))
        else:
            obj = font2.render("Elimine todos os inimigos e volte ao carro", True, (130, 130, 130))
            self.screen.blit(obj, obj.get_rect(center=(self.sw // 2, 36)))

        # Controles (rodapé)
        hints = font2.render(
            "WASD=Mover  LMB=Atirar  RMB=JogarArma  F=Soco  E=Claude  G=PegarArma  R=Reiniciar",
            True, (90, 90, 90))
        self.screen.blit(hints, hints.get_rect(center=(self.sw // 2, self.sh - 14)))

    # ── Tela de vitória com animação de pontuação ─────────────────────────────
    def _draw_win_screen(self):
        self.screen.fill((5, 8, 5))

        ft  = pygame.font.SysFont(None, 72)
        fh  = pygame.font.SysFont(None, 28)
        fm  = pygame.font.SysFont(None, 22)
        fsm = pygame.font.SysFont(None, 18)

        cx = self.sw // 2

        # Título
        title = ft.render("MISSÃO COMPLETA!", True, (60, 220, 60))
        self.screen.blit(title, title.get_rect(center=(cx, 48)))

        # Linha separadora
        pygame.draw.line(self.screen, (60, 120, 60), (80, 80), (self.sw - 80, 80), 2)

        # Cabeçalho da tabela
        header_y = 100
        cols = [120, 280, 420, 560, 700]
        headers = ["KILL", "PTS", "MULTI", "COMBO", "TOTAL"]
        for hx, ht in zip(cols, headers):
            hs = fsm.render(ht, True, (120, 160, 120))
            self.screen.blit(hs, hs.get_rect(center=(hx, header_y)))
        pygame.draw.line(self.screen, (40, 80, 40),
                         (80, header_y + 12), (self.sw - 80, header_y + 12), 1)

        # Linhas de kills (animadas)
        history = self.score.kill_history
        visible = self._end_revealed

        # Quantas linhas cabem na tela antes do total
        max_visible = min(visible, 18)
        start_idx = max(0, visible - max_visible)   # scroll automático

        for i, entry in enumerate(history[start_idx:start_idx + max_visible]):
            idx_global = start_idx + i
            row_y = header_y + 24 + i * 24

            # Cor: combo alto = mais quente
            if entry['mult'] >= 4:
                col = (255, 100, 50)
            elif entry['mult'] >= 3:
                col = (255, 170, 50)
            elif entry['mult'] >= 2:
                col = (255, 215, 70)
            else:
                col = (160, 200, 160)

            # Linha aparece deslizando da direita
            age = self._end_timer - idx_global * END_LINE_INTERVAL
            slide = max(0.0, min(1.0, age / 0.18))
            offset_x = int((1.0 - slide) * 300)

            def blit_col(text, cx_, color=col):
                s = fm.render(text, True, color)
                self.screen.blit(s, s.get_rect(center=(cx_ + offset_x, row_y)))

            blit_col(f"#{entry['n']:02d}", cols[0])
            blit_col(f"+{entry['pts']}", cols[1])
            blit_col(f"x{entry['mult']}", cols[2],
                     (255, 100, 50) if entry['mult'] > 1 else col)
            blit_col(f"{entry['combo']}", cols[3])
            blit_col(f"{entry['running']:,}", cols[4])

        # Separador antes do total
        sep_y = header_y + 24 + max_visible * 24 + 6
        if self._end_revealed >= len(history):
            pygame.draw.line(self.screen, (80, 160, 80),
                             (80, sep_y), (self.sw - 80, sep_y), 2)

            # Score total contando
            score_txt = fh.render(f"PONTUAÇÃO FINAL:  {self._end_score:,} pts",
                                   True, (255, 215, 70))
            self.screen.blit(score_txt, score_txt.get_rect(center=(cx, sep_y + 28)))

            if self._end_done:
                # Pisca "Pressione R"
                pulse = int(abs(math.sin(pygame.time.get_ticks() / 500)) * 200 + 55)
                rst = fm.render("Pressione R para reiniciar", True, (pulse, pulse, pulse))
                self.screen.blit(rst, rst.get_rect(center=(cx, sep_y + 60)))
        else:
            # Score parcial enquanto ainda animando
            if self._end_score > 0:
                sc = fm.render(f"contando...  {self._end_score:,}", True, (130, 170, 130))
                self.screen.blit(sc, sc.get_rect(center=(cx, sep_y + 20)))

    # ── Tela de derrota ───────────────────────────────────────────────────────
    def _draw_lose_screen(self):
        ov = pygame.Surface((self.sw, self.sh), pygame.SRCALPHA)
        ov.fill((0, 0, 0, 160))
        self.screen.blit(ov, (0, 0))

        fb = pygame.font.SysFont(None, 88)
        fs = pygame.font.SysFont(None, 32)
        fm = pygame.font.SysFont(None, 24)

        t = fb.render("VOCÊ MORREU", True, (255, 45, 45))
        self.screen.blit(t, t.get_rect(center=(self.sw // 2, self.sh // 2 - 50)))

        kills = len(self.score.kill_history)
        sc = fs.render(f"{kills} inimigos eliminados  •  {self.score.score:,} pts",
                       True, (255, 215, 70))
        self.screen.blit(sc, sc.get_rect(center=(self.sw // 2, self.sh // 2 + 18)))

        rs = fm.render("Pressione R para reiniciar", True, (190, 190, 190))
        self.screen.blit(rs, rs.get_rect(center=(self.sw // 2, self.sh // 2 + 56)))

    # ── Paleta HM ─────────────────────────────────────────────────────────────
    _HM_CYAN    = (55,  228, 212)
    _HM_MAGENTA = (228,  28, 178)
    _HM_BG      = (14,   78,  62)
    _HM_DARK    = (6,    38,  30)
    _HM_PALM    = (185, 210, 196)

    def _draw_palm_silhouette(self, surface, bx, by, height, scale=1.0, flip=False):
        """Palmeira silhueta ao estilo Hotline Miami."""
        col = self._HM_PALM
        h   = int(height * scale)
        lean = int(22 * scale) * (-1 if flip else 1)

        # Tronco (trapézio levemente inclinado)
        w0 = int(11 * scale)
        w1 = int(5  * scale)
        trunk = [
            (bx - w0, by),
            (bx + w0, by),
            (bx + w1 + lean, by - h),
            (bx - w1 + lean, by - h),
        ]
        pygame.draw.polygon(surface, col, trunk)

        top_x = bx + lean
        top_y = by - h

        # Frondas com curvatura (droop)
        base_angles = [-85, -65, -42, -18, 8, 34, 60, 82]
        if flip:
            base_angles = [-a for a in reversed(base_angles)]

        frond_len = int(88 * scale)
        droop     = frond_len * 0.42

        for ang in base_angles:
            rad = math.radians(ang - 90)
            ex  = top_x + math.cos(rad) * frond_len
            ey  = top_y + math.sin(rad) * frond_len
            segs = 9
            for j in range(segs):
                t0 = j       / segs
                t1 = (j + 1) / segs
                p0x = top_x + (ex - top_x) * t0
                p0y = top_y + (ey - top_y) * t0 + droop * t0 * t0
                p1x = top_x + (ex - top_x) * t1
                p1y = top_y + (ey - top_y) * t1 + droop * t1 * t1
                lw  = max(1, int(3.5 * scale * (1 - t0)))
                pygame.draw.line(surface, col,
                                 (int(p0x), int(p0y)),
                                 (int(p1x), int(p1y)), lw)

    def _draw_intro(self):
        cx = self.sw // 2
        CYAN    = self._HM_CYAN
        MAGENTA = self._HM_MAGENTA

        # ── Fundo ────────────────────────────────────────────────────────────
        self.screen.fill(self._HM_BG)

        # Gradiente escuro no topo e base
        for i in range(90):
            a = int(140 * (1 - i / 90))
            s = pygame.Surface((self.sw, 1), pygame.SRCALPHA)
            s.fill((0, 0, 0, a))
            self.screen.blit(s, (0, i))
            self.screen.blit(s, (0, self.sh - 1 - i))

        # ── Palmeiras ────────────────────────────────────────────────────────
        self._draw_palm_silhouette(self.screen,  55,  self.sh, 310, scale=1.00, flip=False)
        self._draw_palm_silhouette(self.screen, 155,  self.sh, 240, scale=0.76, flip=False)
        self._draw_palm_silhouette(self.screen, self.sw - 55,  self.sh, 310, scale=1.00, flip=True)
        self._draw_palm_silhouette(self.screen, self.sw - 155, self.sh, 240, scale=0.76, flip=True)

        # ── Scanlines ────────────────────────────────────────────────────────
        scan = pygame.Surface((self.sw, self.sh), pygame.SRCALPHA)
        for sy in range(0, self.sh, 3):
            pygame.draw.line(scan, (0, 0, 0, 38), (0, sy), (self.sw, sy))
        self.screen.blit(scan, (0, 0))

        # ── Título principal (rotacionado, ciano + sombra magenta) ───────────
        ft = pygame.font.SysFont(None, 152, bold=True)
        title_str = "EMATERE"
        TILT = -7

        # Contorno escuro (8 direções)
        outline_surf = ft.render(title_str, True, self._HM_DARK)
        outline_rot  = pygame.transform.rotate(outline_surf, TILT)
        for ox, oy in [(-3,0),(3,0),(0,-3),(0,3),(-2,-2),(2,-2),(-2,2),(2,2)]:
            self.screen.blit(outline_rot, outline_rot.get_rect(center=(cx + ox, 118 + oy)))

        # Sombra magenta (offset bottom-right)
        mg_surf = ft.render(title_str, True, MAGENTA)
        mg_rot  = pygame.transform.rotate(mg_surf, TILT)
        self.screen.blit(mg_rot, mg_rot.get_rect(center=(cx + 8, 118 + 8)))

        # Texto ciano principal
        ti_surf = ft.render(title_str, True, CYAN)
        ti_rot  = pygame.transform.rotate(ti_surf, TILT)
        self.screen.blit(ti_rot, ti_rot.get_rect(center=(cx, 118)))

        # ── Subtítulo ────────────────────────────────────────────────────────
        fs = pygame.font.SysFont(None, 36, bold=True)
        sub_str = "Apartamento Sangrento"
        sub_mg  = fs.render(sub_str, True, MAGENTA)
        sub_cy  = fs.render(sub_str, True, (185, 255, 245))
        sub_rot_mg = pygame.transform.rotate(sub_mg, -5)
        sub_rot_cy = pygame.transform.rotate(sub_cy, -5)
        self.screen.blit(sub_rot_mg, sub_rot_mg.get_rect(center=(cx + 4, 202 + 4)))
        self.screen.blit(sub_rot_cy, sub_rot_cy.get_rect(center=(cx, 202)))

        # ── Linha separadora ─────────────────────────────────────────────────
        pygame.draw.line(self.screen, MAGENTA,
                         (cx - 180, 240), (cx + 180, 240), 2)

        # ── Itens de menu ────────────────────────────────────────────────────
        fm = pygame.font.SysFont(None, 56, bold=True)
        menu_y = 290

        for i, opt in enumerate(self._INTRO_OPTIONS):
            sel = (i == self._intro_sel)
            col_main   = CYAN                if sel else (30, 155, 140)
            col_shadow = MAGENTA             if sel else (130, 18, 100)

            # Seta indicadora
            if sel:
                arrow = fm.render(">", True, MAGENTA)
                self.screen.blit(arrow, arrow.get_rect(midright=(cx - 100, menu_y + i * 62)))

            sh_tx = fm.render(opt, True, col_shadow)
            mn_tx = fm.render(opt, True, col_main)
            y = menu_y + i * 62
            self.screen.blit(sh_tx, sh_tx.get_rect(center=(cx + 3, y + 3)))
            self.screen.blit(mn_tx, mn_tx.get_rect(center=(cx, y)))

        # ── Dica de navegação ────────────────────────────────────────────────
        fh = pygame.font.SysFont(None, 20)
        hint = fh.render("↑↓  WASD = navegar     ENTER = confirmar     clique = iniciar",
                          True, (60, 140, 120))
        self.screen.blit(hint, hint.get_rect(center=(cx, self.sh - 18)))
