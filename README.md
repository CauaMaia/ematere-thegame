# EMATERE – Apartamento Sangrento

Jogo top-down de ação desenvolvido em Python com Pygame como projeto semestral de Computação Gráfica.

---

## Sumário

1. [Visão Geral do Projeto](#1-visão-geral-do-projeto)
2. [Transformações Geométricas](#2-transformações-geométricas)
   - [2.1 Translação](#21-translação)
   - [2.2 Rotação](#22-rotação)
   - [2.3 Escala](#23-escala)
   - [2.4 Reflexão](#24-reflexão)
3. [Formação de Imagem em Computação Gráfica](#3-formação-de-imagem-em-computação-gráfica)
   - [3.1 Representação Vetorial e Matricial](#31-representação-vetorial-e-matricial)
   - [3.2 Pixels e Resolução](#32-pixels-e-resolução)
   - [3.3 Superfícies e Canal Alpha](#33-superfícies-e-canal-alpha)
4. [Visão do Jogo e Percepção do Usuário](#4-visão-do-jogo-e-percepção-do-usuário)
   - [4.1 Sistema de Câmera (Viewport)](#41-sistema-de-câmera-viewport)
   - [4.2 Campo de Visão dos Inimigos (FOV)](#42-campo-de-visão-dos-inimigos-fov)
   - [4.3 Raycasting e Linha de Visão (LOS)](#43-raycasting-e-linha-de-visão-los)
   - [4.4 Feedback Visual ao Jogador](#44-feedback-visual-ao-jogador)
5. [Controles](#5-controles)
6. [Sistema de Pontuação](#6-sistema-de-pontuação)

---

## 1. Visão Geral do Projeto

EMATERE é um jogo de visão aérea (*top-down*) inspirado em Hotline Miami. O jogador controla uma personagem num apartamento, eliminando inimigos com diferentes mecânicas de combate. O projeto aplica diretamente os conceitos fundamentais de Computação Gráfica: **transformações geométricas**, **formação de imagem** e **percepção visual**.

O mundo do jogo possui dimensão **1280 × 760 pixels** e é composto por 8 salas interligadas por portas automáticas. A tela de exibição é **960 × 720 pixels**, e uma câmera deslizante centraliza o viewport no jogador.

---

## 2. Transformações Geométricas

As quatro transformações geométricas clássicas estão presentes em elementos concretos do jogo.

---

### 2.1 Translação

**Conceito:** Translação é o deslocamento de um ponto (ou objeto) no espaço, somando um vetor *(dx, dy)* à sua posição atual. Matematicamente:

```
P' = P + T   onde T = (tx, ty)
```

**No jogo – movimento do jogador** (`player.py`):

O jogador se move pelo mapa com WASD. A cada frame, o vetor de entrada é normalizado (para evitar velocidade diagonal maior) e a nova posição é calculada somando o deslocamento à posição atual:

```python
def move(self, keys, obstacles, dt):
    """Translação com colisão contra paredes e portas fechadas."""
    dx, dy = 0.0, 0.0
    if keys[pygame.K_w] or keys[pygame.K_UP]:    dy -= 1
    if keys[pygame.K_s] or keys[pygame.K_DOWN]:  dy += 1
    if keys[pygame.K_a] or keys[pygame.K_LEFT]:  dx -= 1
    if keys[pygame.K_d] or keys[pygame.K_RIGHT]: dx += 1

    length = math.hypot(dx, dy)
    if length > 0:
        dx /= length
        dy /= length

    nx = self.x + dx * self.SPEED * dt
    ny = self.y + dy * self.SPEED * dt
    ...
    if not any(rx.colliderect(o) for o in obstacles):
        self.x = nx
    if not any(ry.colliderect(o) for o in obstacles):
        self.y = ny
```

**No jogo – movimento do projétil** (`player.py`):

A bala é criada com velocidade decomposta em componentes *(vx, vy)* a partir do ângulo de disparo. A cada frame aplica-se a translação:

```python
class Bullet:
    SPEED = 620

    def __init__(self, x, y, angle_deg):
        self.x = float(x)
        self.y = float(y)
        rad = math.radians(angle_deg)
        self.vx = math.cos(rad) * self.SPEED
        self.vy = math.sin(rad) * self.SPEED

    def update(self, dt):
        # Translação
        self.x += self.vx * dt
        self.y += self.vy * dt
```

**No jogo – arma arremessada** (`player.py`):

A `ThrownWeapon` combina translação com rotação simultânea, acumulando distância percorrida para calcular quando o objeto para:

```python
class ThrownWeapon:
    SPEED = 420

    def update(self, dt):
        # Translação + rotação contínua
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.rotation += 700 * dt
        self.travel += self.SPEED * dt
        if self.travel >= self.max_travel:
            self.alive = False
```

---

### 2.2 Rotação

**Conceito:** Rotação é a transformação que gira um ponto em torno de uma origem por um ângulo θ. A matriz de rotação 2D é:

```
R(θ) = | cos θ  -sin θ |
       | sin θ   cos θ |
```

Para qualquer ponto P = (x, y):
```
P' = (x·cosθ − y·sinθ,  x·sinθ + y·cosθ)
```

**No jogo – mira 360° do jogador** (`player.py`):

O jogador aponta para o cursor do mouse. A função `aim_at` calcula o ângulo entre o personagem e o cursor com `atan2`, resultando em rotação livre de 360°. O braço e a arma são desenhados projetando um ponto na direção desse ângulo usando cos/sin:

```python
def aim_at(self, wx, wy):
    """Aponta para coordenada de mundo (rotação 360°)."""
    dx = wx - self.x
    dy = wy - self.y
    self.angle = math.degrees(math.atan2(dy, dx))
    self.flip_x = dx < 0
```

```python
# Braço / arma (segue a mira – rotação)
rad = math.radians(self.angle)
arm_end = (self.SIZE + math.cos(rad) * (self.SIZE + 5),
           self.SIZE + math.sin(rad) * (self.SIZE + 5))
pygame.draw.line(body, (95, 55, 15),
                 (self.SIZE, self.SIZE), (int(arm_end[0]), int(arm_end[1])), 3)

if self.has_gun:
    gun_end = (self.SIZE + math.cos(rad) * (self.SIZE + 14),
               self.SIZE + math.sin(rad) * (self.SIZE + 14))
    pygame.draw.line(body, (55, 55, 55),
                     (int(arm_end[0]), int(arm_end[1])),
                     (int(gun_end[0]), int(gun_end[1])), 4)
```

**No jogo – hitbox de soco rotacionado** (`player.py`):

O hitbox do ataque corpo a corpo é um retângulo que precisa ser orientado na direção da mira. Os quatro cantos locais do retângulo são rotacionados manualmente aplicando a matriz R(θ):

```python
local_corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
cos_a, sin_a = math.cos(rad_m), math.sin(rad_m)
world_pts = [
    (hx + cx * cos_a - cy * sin_a,
     hy + cx * sin_a + cy * cos_a)
    for cx, cy in local_corners
]
```

O hitbox visual é então rotacionado com a API do Pygame:

```python
rotated_tmp = pygame.transform.rotate(tmp, -self.angle)
surface.blit(rotated_tmp,
             rotated_tmp.get_rect(center=(int(hx), int(hy))))
```

**No jogo – arma arremessada girando** (`player.py`):

A superfície da arma é rotacionada continuamente a cada frame, criando o efeito visual de rotação durante o voo:

```python
def draw(self, surface):
    surf = pygame.Surface((18, 7), pygame.SRCALPHA)
    surf.fill((160, 90, 25))
    rotated = pygame.transform.rotate(surf, -self.rotation)
    surface.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))
```

**No jogo – corpo do inimigo morto** (`enemy.py`):

Quando um inimigo morre, seu sprite é rotacionado pelo ângulo que ele tinha no momento da morte, indicando visualmente que o corpo "caiu":

```python
def _draw_dead(self, surface):
    body = pygame.Surface((self.SIZE * 2, self.SIZE * 2), pygame.SRCALPHA)
    pygame.draw.circle(body, (42, 42, 52), (self.SIZE, self.SIZE), self.SIZE - 2)
    rotated = pygame.transform.rotate(body, self.death_angle)
    surface.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))
```

---

### 2.3 Escala

**Conceito:** A transformação de escala multiplica as coordenadas de um objeto por fatores *(sx, sy)*:

```
P' = (x · sx,  y · sy)
```

Quando `sx = sy`, temos escala uniforme (isotropia). Quando diferem, há escala anisotrópica (distorção).

**No jogo – função auxiliar de escala** (`player.py`):

Uma função utilitária realiza escala proporcional de qualquer superfície Pygame:

```python
def scale_surface(surface, factor):
    """Transformação de escala."""
    w = int(surface.get_width() * factor)
    h = int(surface.get_height() * factor)
    return pygame.transform.scale(surface, (w, h))
```

**No jogo – efeito Claude com escala crescente** (`player.py`):

O efeito visual do poder especial "Claude" usa escala crescente ao longo do tempo para criar um anel que se expande. O fator de escala é calculado interpolando `t` de 0 a 1 ao longo da duração do efeito:

```python
def draw(self, surface):
    # Escala crescente (transformação de escala)
    t = self.timer / self.DURATION
    scale = 1.0 + t * 2.8
    alpha = max(0, int(255 * (1 - t)))
    size = int(32 * scale)
    s = pygame.Surface((size * 2 + 4, size * 2 + 4), pygame.SRCALPHA)
    # Anel + letra C
    pygame.draw.circle(s, (90, 170, 255, alpha), (size + 2, size + 2), size, 3)
    font = pygame.font.SysFont(None, max(14, int(22 * scale)))
    txt = font.render("C", True, (90, 170, 255))
    txt.set_alpha(alpha)
    s.blit(txt, txt.get_rect(center=(size + 2, size + 2)))
    surface.blit(s, s.get_rect(center=(int(self.x), int(self.y))))
```

O tamanho do anel cresce de `32` até `32 × (1 + 2.8) = 121.6` pixels, enquanto a opacidade decai de 255 a 0 — combinando escala com transparência para um efeito de "onda expansiva".

---

### 2.4 Reflexão

**Conceito:** Reflexão é um caso especial de escala com fator negativo. A reflexão horizontal (espelhamento no eixo Y) é obtida com `sx = −1, sy = 1`:

```
P' = (−x,  y)
```

**No jogo – sprite do jogador espelhado conforme a direção** (`player.py`):

Quando o jogador mira para a esquerda (dx < 0), o sprite é espelhado horizontalmente. Isso é fundamental para manter a coerência visual: a arma sempre aparece do lado correto em relação ao cursor:

```python
def aim_at(self, wx, wy):
    """Aponta para coordenada de mundo (rotação 360°)."""
    dx = wx - self.x
    dy = wy - self.y
    self.angle = math.degrees(math.atan2(dy, dx))
    # Reflexão: espelha sprite quando vira para esquerda
    self.flip_x = dx < 0
```

```python
# Reflexão (flip horizontal baseado na direção)
if self.flip_x:
    body = pygame.transform.flip(body, True, False)
surface.blit(body, (int(self.x) - self.SIZE, int(self.y) - self.SIZE))
```

`pygame.transform.flip(surface, flip_x, flip_y)` aplica reflexão nos eixos indicados. Com `flip_x=True` e `flip_y=False`, obtemos exatamente o espelhamento horizontal — equivalente à matriz de reflexão no eixo Y.

---

## 3. Formação de Imagem em Computação Gráfica

### 3.1 Representação Vetorial e Matricial

**Conceito:** Em computação gráfica, objetos podem ser representados de duas formas fundamentais:

- **Vetorial**: objetos definidos por equações matemáticas (pontos, retas, curvas, polígonos). São independentes de resolução — podem ser escalados sem perda de qualidade.
- **Matricial (raster)**: imagem representada como uma grade de pixels, cada um com valor de cor. Depende de resolução.

O jogo usa **representação vetorial** para todos os elementos dinâmicos: personagens, projéteis e efeitos são definidos por equações geométricas e redesenhados a cada frame. O piso (cenário estático) é pré-renderizado numa superfície matricial.

**Representação vetorial — cone de visão do inimigo** (`enemy.py`):

O cone FOV é definido matematicamente como um setor circular: o ângulo do inimigo define o eixo central, e os pontos da borda são calculados interpolando ângulos de `−FOV/2` a `+FOV/2`:

```python
def _draw_fov(self, surface):
    """Desenha o cone de visão como setor translúcido."""
    r = self.VIEW_RANGE
    cone = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
    cx = cy = r + 2

    half = self.FOV_ANGLE / 2
    sa = math.radians(self.angle - half)
    ea = math.radians(self.angle + half)
    steps = 18
    pts = [(cx, cy)]
    for i in range(steps + 1):
        t = i / steps
        a = sa + (ea - sa) * t
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))

    if len(pts) > 2:
        pygame.draw.polygon(cone, col, pts)

    surface.blit(cone, (int(self.x) - cx, int(self.y) - cy))
```

Os 19 pontos do polígono são gerados por equações trigonométricas — representação vetorial pura, rasterizada apenas no momento do `draw`.

**Representação matricial — piso do cenário** (`game.py`):

O cenário é construído uma vez, em `build_floor()`, preenchendo uma `Surface` (matriz de pixels) com retângulos coloridos e grades. Essa matriz é copiada a cada frame e usada como base do mundo:

```python
def build_floor(walls):
    surf = pygame.Surface((WORLD_W, WORLD_H))
    surf.fill((22, 18, 22))  # fundo padrão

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

    return surf
```

Essa superfície (`pygame.Surface`) é internamente uma matriz `WORLD_W × WORLD_H` de pixels RGB.

---

### 3.2 Pixels e Resolução

**Conceito:** Um pixel (*picture element*) é a menor unidade endereçável de uma imagem matricial. A resolução define quantos pixels existem em cada dimensão — quanto maior a resolução, maior o detalhe possível.

O projeto opera com duas resoluções distintas:

| Espaço      | Dimensões       | Uso |
|-------------|-----------------|-----|
| Mundo       | 1280 × 760 px   | Espaço de simulação completo do apartamento |
| Tela        | 960 × 720 px    | Janela visível para o jogador |

```python
# main.py
SCREEN_W = 960
SCREEN_H = 720

# game.py
WORLD_W = 1280
WORLD_H = 760
```

O mundo é maior que a tela — por isso existe o sistema de câmera. O jogador nunca vê o apartamento inteiro ao mesmo tempo, o que cria tensão e imersão.

**Coordenadas de mundo vs. coordenadas de tela:**

Todo objeto no jogo existe em **coordenadas de mundo**. Para desenhar na tela, o offset da câmera é subtraído:

```python
# game.py – draw()
self.screen.blit(world, (-self.camera.ox, -self.camera.oy))
```

Isso mapeia o espaço do mundo (1280×760) para o espaço da tela (960×720) pela relação:

```
tela_x = mundo_x − camera.ox
tela_y = mundo_y − camera.oy
```

**Elementos com tamanho fixo em pixels:**

Cada personagem tem tamanho definido em pixels e usa esse valor para hitbox e desenho:

```python
class Player:
    SIZE = 17   # raio em pixels

class Enemy:
    SIZE = 16   # raio em pixels
```

O `SIZE` define tanto o raio do círculo desenhado quanto o `pygame.Rect` de colisão, garantindo consistência entre a representação visual e a lógica física.

---

### 3.3 Superfícies e Canal Alpha

**Conceito:** Além dos canais RGB (vermelho, verde, azul), imagens digitais podem ter um canal **alpha** (transparência), com valores de 0 (totalmente transparente) a 255 (totalmente opaco). Isso permite composição de imagens em camadas (*blending*).

O jogo usa extensivamente `pygame.SRCALPHA` para efeitos de transparência:

**Efeito de flash de morte** (`game.py`):

Quando o jogador mata um inimigo, um overlay semitransparente vermelho é sobreposto à tela inteira (alpha = 55 sobre fundo preto):

```python
if self.flash_timer > 0:
    fs = pygame.Surface((self.sw, self.sh), pygame.SRCALPHA)
    fs.fill((255, 40, 40, 55))
    self.screen.blit(fs, (0, 0))
```

**Sombras dos personagens** (`player.py`):

Cada personagem tem uma sombra elíptica com transparência (alpha = 55), criando profundidade visual sem custo de iluminação real:

```python
sh = pygame.Surface((self.SIZE * 2, 10), pygame.SRCALPHA)
pygame.draw.ellipse(sh, (0, 0, 0, 55), sh.get_rect())
surface.blit(sh, (int(self.x) - self.SIZE, int(self.y) + self.SIZE - 4))
```

**Fade dos popups de pontuação** (`game.py`):

Os textos de pontuação que aparecem sobre inimigos mortos desaparecem gradualmente. O alpha é calculado pela fração de tempo restante:

```python
for p in self.popups:
    base_col = p[4] if len(p) > 4 else (255, 200, 50)
    fade = p[3] / 1.8
    col = tuple(int(c * fade) for c in base_col)
    txt = fs.render(p[0], True, col)
    surface.blit(txt, txt.get_rect(center=(int(p[1]), int(p[2]))))
```

---

## 4. Visão do Jogo e Percepção do Usuário

### 4.1 Sistema de Câmera (Viewport)

**Conceito:** Em jogos com mundo maior que a tela, uma câmera define qual região do mundo está visível. É equivalente ao conceito de *viewport* — uma janela que "olha" para o espaço do mundo.

**No jogo** (`game.py`):

A câmera é centrada no jogador, com clamp para não ultrapassar os limites do mundo:

```python
class Camera:
    def __init__(self, sw, sh):
        self.ox = 0
        self.oy = 0
        self.sw = sw
        self.sh = sh

    def update(self, px, py, ww, wh):
        self.ox = max(0, min(int(px - self.sw // 2), ww - self.sw))
        self.oy = max(0, min(int(py - self.sh // 2), wh - self.sh))
```

- `px, py`: posição do jogador no mundo
- `ww, wh`: dimensões do mundo (1280 × 760)
- `self.ox, self.oy`: offset de rolagem da câmera

O resultado é que o jogador permanece sempre no centro da tela (exceto nas bordas do mapa), e o mundo desliza sob ele — criando a ilusão de movimento contínuo num espaço maior.

**Relação com a percepção:** A câmera dinâmica reduz o campo de visão do jogador (ele não vê o apartamento inteiro de uma vez), aumentando a tensão ao explorar salas desconhecidas — reforçando o ritmo de jogo.

---

### 4.2 Campo de Visão dos Inimigos (FOV)

**Conceito:** O *Field of View* (FOV) define a região que um agente consegue perceber. No jogo, cada inimigo tem um cone de visão frontal — representando a atenção visual humana, que é direcional.

**Parâmetros do FOV** (`enemy.py`):

```python
FOV_ANGLE  = 105   # graus totais do cone
VIEW_RANGE = 195   # pixels de alcance visual
HEAR_RANGE = 360   # pixels de alcance auditivo (tiro)
```

**Verificação de visão** (`enemy.py`):

A função `can_see_player` verifica três condições em cascata:
1. Distância mínima de proximidade imediata (sempre detecta se tiver LOS)
2. Distância máxima do FOV
3. Ângulo dentro do cone frontal

```python
def can_see_player(self, player, obstacle_rects):
    if not player.alive:
        return False
    dist = math.hypot(player.x - self.x, player.y - self.y)

    # Muito próximo: sempre detecta se tiver LOS
    if dist < 46 and self._has_los(player.x, player.y, obstacle_rects):
        return True

    if dist > self.VIEW_RANGE:
        return False

    # Verificação do ângulo (cone frontal)
    angle_to = math.degrees(math.atan2(player.y - self.y, player.x - self.x))
    diff = abs((angle_to - self.angle + 180) % 360 - 180)
    if diff > self.FOV_ANGLE / 2:
        return False   # player está atrás do inimigo

    return self._has_los(player.x, player.y, obstacle_rects)
```

**Relação com a percepção:** O cone de visão visível na tela (polígono translúcido) dá ao jogador informação espacial imediata: ele vê exatamente onde o inimigo está "olhando" e pode planejar se aproximar por trás. Isso torna a mecânica de stealth intuitiva sem precisar de tutorial — a representação visual comunica a regra diretamente.

---

### 4.3 Raycasting e Linha de Visão (LOS)

**Conceito:** *Line of Sight* (LOS) determina se dois pontos se "enxergam" num espaço com obstáculos. A técnica de *raycasting* traça um raio entre os pontos e testa colisão com obstáculos ao longo do caminho.

**No jogo** (`enemy.py`):

O raio é discretizado em `steps` pontos igualmente espaçados. Se qualquer ponto colidir com um obstáculo (parede ou porta fechada), a LOS é bloqueada:

```python
def _has_los(self, tx, ty, obstacle_rects):
    """Raycast por passos: retorna False se algum obstáculo bloqueia."""
    dx = tx - self.x
    dy = ty - self.y
    dist = math.hypot(dx, dy)
    if dist < 1:
        return True
    steps = max(8, int(dist / 12))
    for i in range(1, steps):
        t = i / steps
        cx = self.x + dx * t
        cy = self.y + dy * t
        pt = pygame.Rect(cx - 4, cy - 4, 8, 8)
        for rect in obstacle_rects:
            if pt.colliderect(rect):
                return False
    return True
```

O mesmo algoritmo é usado para verificar se o soco do jogador atravessa paredes (`player._wall_between`), garantindo coerência física: não se pode socar através de paredes.

**Relação com a percepção:** Portas fechadas bloqueiam visão e LOS — o jogador pode se esconder atrás delas. Abrir uma porta revela o inimigo e o expõe ao mesmo tempo. Essa mecânica emerge naturalmente do sistema de LOS, sem regras adicionais.

---

### 4.4 Feedback Visual ao Jogador

O jogo usa múltiplas camadas de feedback visual para comunicar estado ao jogador sem texto excessivo.

**HUD de munição** (`player.py`):

Balas representadas como círculos preenchidos (●) ou vazios (○) — representação visual imediata do estado do recurso:

```python
def draw_hud(self, surface, screen_w, screen_h):
    bx, by = 10, screen_h - 68
    if self.has_gun:
        for i in range(self.MAX_AMMO):
            filled = i < self.ammo
            col  = (255, 220, 50) if filled else (55, 55, 55)
            bcol = (200, 160, 20) if filled else (35, 35, 35)
            pygame.draw.circle(surface, col,  (bx + i * 18, by), 7)
            pygame.draw.circle(surface, bcol, (bx + i * 18, by), 7, 2)
        if self.ammo == 0:
            pulse = int(abs(math.sin(pygame.time.get_ticks() / 200)) * 200 + 55)
            surface.blit(font.render("VAZIA  RMB=Jogar  G=Recarregar", True, (pulse, 80, 30)),
                         (10, screen_h - 54))
```

O texto pisca em frequência sinusoidal (`math.sin`) quando a arma está vazia — atrai a atenção sem interromper o fluxo de jogo.

**Indicador de ammo dos inimigos** (`enemy.py`):

Bolinhas acima de cada inimigo armado mostram quantas balas restam, permitindo ao jogador avaliar a ameaça:

```python
if self.has_gun:
    dot_y = int(self.y) - self.SIZE - 24
    dot_start = int(self.x) - (self.MAX_AMMO - 1) * 4
    for i in range(self.MAX_AMMO):
        col = (255, 220, 50) if i < self.ammo else (45, 45, 45)
        pygame.draw.circle(surface, col, (dot_start + i * 8, dot_y), 3)
```

**Estados dos inimigos com cores e ícones** (`enemy.py`):

A cor do corpo do inimigo e o ícone acima dele comunicam o estado de IA:

```python
col = {
    self.STATE_PATROL:  (58, 62, 78),    # cinza escuro — calmo
    self.STATE_SOUND:   (170, 140, 20),  # amarelo — alerta
    self.STATE_CHASE:   (195, 50, 50),   # vermelho — te perseguindo
    self.STATE_STUNNED: (70, 155, 215),  # azul — atordoado
}.get(self.state, (58, 62, 78))
```

Ícones: `!` (perseguindo), `?` (ouviu algo), `*_*` (atordoado), `R!` (recarregando).

---

## 5. Controles

| Tecla / Botão | Ação |
|---------------|------|
| `WASD` ou setas | Mover |
| Mouse | Mirar (360°) |
| `LMB` (botão esquerdo) | Atirar |
| `RMB` (botão direito) | Jogar arma como projétil |
| `F` | Soco (ataque corpo a corpo) |
| `E` | Chamar Claude (especial — atordoa inimigo próximo) |
| `G` | Pegar arma do chão / Recarregar em posto de recarga |
| `R` | Reiniciar após vitória ou derrota |
| `ESC` | Sair do jogo |

---

## 6. Sistema de Pontuação

Cada morte recebe pontos base conforme o tipo e modificadores por contexto:

| Tipo de morte | Pontos base | Observação |
|---------------|-------------|------------|
| Soco (`F`)    | 350 pts     | Maior risco = maior recompensa |
| Arremesso (`RMB`) | 250 pts | Projétil letal de longa distância |
| Tiro (`LMB`)  | 150 pts     | Padrão |
| Claude (`E`)  | 100 pts     | Mais seguro = menos pontos |

**Modificadores:**

| Bônus | Multiplicador | Condição |
|-------|---------------|----------|
| Exposição | ×1.6 | Inimigo estava em `STATE_CHASE` (te atacando) |
| Furtivo   | ×1.4 | Inimigo estava em `STATE_PATROL` (não te viu) |
| Combo x2  | ×2   | 3–4 mortes consecutivas dentro de 3.8 s |
| Combo x3  | ×3   | 5–6 mortes consecutivas |

---

## Dependências

```
Python 3.8+
pygame 2.x
```

```bash
pip install pygame
python3 main.py
```
