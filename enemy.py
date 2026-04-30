import pygame
import math
import random


# ── Navegação por waypoints ────────────────────────────────────────────────────
# Espelha o layout de game.py (BX=180, MID_Y1=300, MID_Y2=420, DIV_D=1020)
# Zonas:
#  0=outside  1=RoomA  2=RoomB  3=RoomC  4=RoomD(master)
#  5=Corredor  6=RoomF  7=RoomG  8=RoomH

def _zone(x, y):
    if x < 180:
        return 0
    if y < 300:
        if x < 460:  return 1
        if x < 740:  return 2
        if x < 1020: return 3
        return 4
    if y < 420:
        if x < 1020: return 5
        return 4
    if x >= 1020: return 4
    if x < 460:  return 6
    if x < 740:  return 7
    return 8

# Waypoint da porta entre cada zona e o corredor (zona 5)
# Usando offset de 30px para dentro de cada zona (evita ficar colado na parede)
_DOOR_WP = {
    (0, 5): (195, 360), (5, 0): (165, 360),
    (1, 5): (320, 315), (5, 1): (320, 285),
    (2, 5): (600, 315), (5, 2): (600, 285),
    (3, 5): (880, 315), (5, 3): (880, 285),
    (4, 5): (1005, 360),(5, 4): (1035, 360),
    (6, 5): (320, 405), (5, 6): (320, 435),
    (7, 5): (600, 405), (5, 7): (600, 435),
    (8, 5): (880, 405), (5, 8): (880, 435),
}

def _nav_path(ex, ey, tx, ty):
    """
    Retorna lista de waypoints (x,y) que o inimigo deve seguir para chegar em (tx,ty).
    Toda navegação entre zonas passa pelo corredor (zona 5).
    """
    ez = _zone(ex, ey)
    tz = _zone(tx, ty)

    if ez == tz:
        return [(tx, ty)]

    wps = []

    if ez == 5:
        # Já no corredor → vai direto à porta da zona alvo
        d = _DOOR_WP.get((5, tz))
        if d: wps.append(d)

    elif tz == 5:
        # Alvo no corredor → sai da zona atual pelo corredor
        d = _DOOR_WP.get((ez, 5))
        if d: wps.append(d)

    else:
        # Zonas diferentes e nenhuma é o corredor → passar pelo corredor
        d_out = _DOOR_WP.get((ez, 5))
        d_in  = _DOOR_WP.get((5, tz))
        if d_out: wps.append(d_out)
        if d_in:  wps.append(d_in)

    wps.append((tx, ty))
    return wps


class EnemyBullet:
    SPEED = 300

    def __init__(self, x, y, angle_deg):
        self.x = float(x)
        self.y = float(y)
        rad = math.radians(angle_deg)
        self.vx = math.cos(rad) * self.SPEED
        self.vy = math.sin(rad) * self.SPEED
        self.alive = True
        self.radius = 4

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, surface):
        pygame.draw.circle(surface, (255, 80, 80), (int(self.x), int(self.y)), self.radius)

    def get_rect(self):
        return pygame.Rect(self.x - self.radius, self.y - self.radius,
                           self.radius * 2, self.radius * 2)


class Enemy:
    SIZE = 16
    SPEED_CHASE   = 115
    SPEED_PATROL  = 65
    MELEE_RANGE   = 44
    SHOOT_RANGE   = 230
    FOV_ANGLE     = 105   # graus totais do cone
    VIEW_RANGE    = 195   # pixels de alcance visual
    HEAR_RANGE    = 360   # pixels de alcance auditivo (tiro)
    SHOOT_COOLDOWN = 1.7
    MAX_AMMO      = 6

    STATE_PATROL  = "patrol"
    STATE_SOUND   = "sound"    # indo investigar ruído
    STATE_CHASE   = "chase"
    STATE_STUNNED = "stunned"
    STATE_RELOAD  = "reload"   # indo recarregar
    STATE_DEAD    = "dead"

    def __init__(self, x, y, has_gun=True, patrol_points=None, start_angle=0.0):
        self.x = float(x)
        self.y = float(y)
        self.angle = float(start_angle)
        self.has_gun = has_gun
        self.ammo    = self.MAX_AMMO if has_gun else 0
        self.state = self.STATE_PATROL
        self.alive = True

        self.stun_timer    = 0.0
        self.shoot_cooldown = random.uniform(0, self.SHOOT_COOLDOWN)
        self.patrol_points = patrol_points or [(x, y)]
        self.patrol_idx    = 0
        self.patrol_wait   = random.uniform(0, 1.0)
        self.sound_target  = None

        self.bullets    = []
        self.death_angle = 0.0

        # Navegação por waypoints (pathfinding por zonas)
        self._nav_wps      = []    # fila de waypoints restantes
        self._nav_timer    = 0.0   # tempo até recomputar o caminho
        self._reload_target   = None   # (x,y) do ponto de recarga
        self._seeking_pickup  = False  # indo buscar arma no chão

    # ── Public API ────────────────────────────────────────────────────────────
    def needs_reload(self):
        """True quando deve buscar recarga (tem arma mas sem bala)."""
        return (self.has_gun and self.ammo <= 0
                and self.state not in (self.STATE_DEAD, self.STATE_STUNNED, self.STATE_RELOAD))

    def set_reload_target(self, x, y, seeking_pickup=False):
        self._reload_target  = (float(x), float(y))
        self._seeking_pickup = seeking_pickup
        self.state = self.STATE_RELOAD
        self._nav_wps.clear()

    def stun(self, duration):
        if self.state == self.STATE_DEAD:
            return
        self.state = self.STATE_STUNNED
        self.stun_timer = duration

    def kill(self):
        self.alive = False
        self.state = self.STATE_DEAD
        self.death_angle = self.angle
        self.bullets.clear()

    def get_rect(self):
        return pygame.Rect(self.x - self.SIZE, self.y - self.SIZE,
                           self.SIZE * 2, self.SIZE * 2)

    def hear_gunshot(self, gx, gy):
        """Reage a um tiro: vai investigar a origem do som."""
        if self.state in (self.STATE_DEAD, self.STATE_STUNNED):
            return
        dist = math.hypot(gx - self.x, gy - self.y)
        if dist <= self.HEAR_RANGE:
            self.sound_target = (gx, gy)
            if self.state != self.STATE_CHASE:
                self.state = self.STATE_SOUND

    # ── Vision / LOS ──────────────────────────────────────────────────────────
    def can_see_player(self, player, obstacle_rects):
        """
        Retorna True se o inimigo enxerga o player.
        Campo de visão: cone frontal de FOV_ANGLE graus.
        Distância muito pequena sempre detecta.
        Portas fechadas e paredes bloqueiam a visão (LOS check).
        """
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

    # ── Update ────────────────────────────────────────────────────────────────
    def update(self, dt, player, obstacle_rects):
        """
        obstacle_rects: lista combinada de paredes + rects de portas fechadas.
        """
        if self.state == self.STATE_DEAD:
            return

        for b in self.bullets:
            b.update(dt)
        self.bullets = [b for b in self.bullets if b.alive]
        self.shoot_cooldown = max(0, self.shoot_cooldown - dt)

        if self.state == self.STATE_STUNNED:
            self.stun_timer -= dt
            if self.stun_timer <= 0:
                self.state = self.STATE_PATROL
            return

        # Verificar visão do player a cada frame
        sees = self.can_see_player(player, obstacle_rects)
        if sees:
            self.state = self.STATE_CHASE

        dist_to_player = math.hypot(player.x - self.x, player.y - self.y)
        angle_to_player = math.degrees(math.atan2(player.y - self.y, player.x - self.x))

        if self.state == self.STATE_PATROL:
            self._do_patrol(dt, obstacle_rects)

        elif self.state == self.STATE_SOUND:
            if self.sound_target:
                tx, ty = self.sound_target
                # Usa pathfinding para chegar ao ponto do som
                step = self._nav_step(self.x, self.y, tx, ty)
                d = math.hypot(step[0] - self.x, step[1] - self.y)
                if math.hypot(tx - self.x, ty - self.y) < 32:
                    self.sound_target = None
                    self._nav_wps.clear()
                    self.state = self.STATE_PATROL
                else:
                    self.angle = math.degrees(math.atan2(step[1] - self.y, step[0] - self.x))
                    self._move_toward(step[0], step[1], dt, obstacle_rects, self.SPEED_PATROL)
            else:
                self.state = self.STATE_PATROL

        elif self.state == self.STATE_RELOAD:
            if self._reload_target:
                tx, ty = self._reload_target
                dist_r = math.hypot(tx - self.x, ty - self.y)
                if dist_r < 26:
                    if not self._seeking_pickup:
                        # Chegou no posto de recarga
                        self.ammo = self.MAX_AMMO
                    self._reload_target = None
                    self._seeking_pickup = False
                    self.state = self.STATE_PATROL
                else:
                    step = self._nav_step(self.x, self.y, tx, ty)
                    self.angle = math.degrees(math.atan2(step[1]-self.y, step[0]-self.x))
                    self._move_toward(step[0], step[1], dt, obstacle_rects, self.SPEED_CHASE * 0.75)
            else:
                self.state = self.STATE_PATROL

        elif self.state == self.STATE_CHASE:
            if not player.alive:
                self.state = self.STATE_PATROL
                self._nav_wps.clear()
                return

            # Volta a patrulhar se perdeu o player e está longe
            if not sees and dist_to_player > self.VIEW_RANGE * 1.6:
                self.state = self.STATE_PATROL
                self._nav_wps.clear()
                return

            # Recomputa caminho periodicamente ou quando vazio
            self._nav_timer -= dt
            if self._nav_timer <= 0 or not self._nav_wps:
                self._nav_wps = _nav_path(self.x, self.y, player.x, player.y)
                self._nav_timer = 0.45

            # Próximo waypoint a seguir
            wp = self._nav_step(self.x, self.y, player.x, player.y)
            self.angle = math.degrees(math.atan2(wp[1] - self.y, wp[0] - self.x))

            if self.has_gun and dist_to_player > self.MELEE_RANGE:
                if dist_to_player > self.SHOOT_RANGE * 0.5:
                    self._move_toward(wp[0], wp[1], dt, obstacle_rects,
                                      self.SPEED_CHASE * 0.45)
                self._try_shoot(angle_to_player)
            else:
                self._move_toward(wp[0], wp[1], dt, obstacle_rects, self.SPEED_CHASE)

    def _nav_step(self, ex, ey, tx, ty):
        """
        Retorna o próximo (x,y) imediato a seguir no caminho até (tx,ty).
        Gerencia a fila _nav_wps: remove waypoints já alcançados.
        """
        if not self._nav_wps:
            self._nav_wps = _nav_path(ex, ey, tx, ty)

        # Remove waypoints já ultrapassados (chegou perto o suficiente)
        while len(self._nav_wps) > 1:
            wpx, wpy = self._nav_wps[0]
            if math.hypot(wpx - ex, wpy - ey) < 24:
                self._nav_wps.pop(0)
            else:
                break

        return self._nav_wps[0]

    def _do_patrol(self, dt, obstacle_rects):
        if len(self.patrol_points) <= 1:
            self.angle = (self.angle + 35 * dt) % 360
            return

        target = self.patrol_points[self.patrol_idx % len(self.patrol_points)]
        dx = target[0] - self.x
        dy = target[1] - self.y
        dist = math.hypot(dx, dy)

        if dist < 14:
            self.patrol_wait -= dt
            if self.patrol_wait <= 0:
                self.patrol_idx = (self.patrol_idx + 1) % len(self.patrol_points)
                self.patrol_wait = random.uniform(0.6, 1.8)
                # Vira para a próxima direção
            else:
                self.angle = (self.angle + 50 * dt) % 360
        else:
            self.angle = math.degrees(math.atan2(dy, dx))
            self._move_toward(target[0], target[1], dt, obstacle_rects, self.SPEED_PATROL)

    def _move_toward(self, tx, ty, dt, obstacle_rects, speed):
        dx = tx - self.x
        dy = ty - self.y
        dist = math.hypot(dx, dy)
        if dist < 1:
            return
        dx /= dist
        dy /= dist

        nx = self.x + dx * speed * dt
        ny = self.y + dy * speed * dt

        rx = pygame.Rect(nx - self.SIZE, self.y - self.SIZE, self.SIZE * 2, self.SIZE * 2)
        ry = pygame.Rect(self.x - self.SIZE, ny - self.SIZE, self.SIZE * 2, self.SIZE * 2)

        if not any(rx.colliderect(r) for r in obstacle_rects):
            self.x = nx
        if not any(ry.colliderect(r) for r in obstacle_rects):
            self.y = ny

    def _try_shoot(self, angle):
        if self.shoot_cooldown <= 0 and self.ammo > 0:
            self.bullets.append(EnemyBullet(self.x, self.y, angle))
            self.shoot_cooldown = self.SHOOT_COOLDOWN + random.uniform(-0.3, 0.5)
            self.ammo -= 1

    # ── Draw ──────────────────────────────────────────────────────────────────
    def draw(self, surface):
        if self.state == self.STATE_DEAD:
            self._draw_dead(surface)
            return

        for b in self.bullets:
            b.draw(surface)

        # Cone de visão (FOV) – visual sutil no chão
        self._draw_fov(surface)

        # Sombra
        sh = pygame.Surface((self.SIZE * 2 + 8, 14), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 55), sh.get_rect())
        surface.blit(sh, (int(self.x) - self.SIZE - 4, int(self.y) + self.SIZE - 6))

        # Corpo
        col = {
            self.STATE_PATROL:  (58, 62, 78),
            self.STATE_SOUND:   (170, 140, 20),
            self.STATE_CHASE:   (195, 50, 50),
            self.STATE_STUNNED: (70, 155, 215),
        }.get(self.state, (58, 62, 78))

        pygame.draw.circle(surface, col, (int(self.x), int(self.y)), self.SIZE - 2)
        pygame.draw.circle(surface, (18, 18, 22), (int(self.x), int(self.y)), self.SIZE - 2, 2)

        # Seta de direção
        rad = math.radians(self.angle)
        ex = self.x + math.cos(rad) * (self.SIZE + 5)
        ey = self.y + math.sin(rad) * (self.SIZE + 5)
        pygame.draw.line(surface, (200, 200, 200), (int(self.x), int(self.y)),
                         (int(ex), int(ey)), 2)

        if self.has_gun:
            gx = self.x + math.cos(rad) * (self.SIZE + 13)
            gy = self.y + math.sin(rad) * (self.SIZE + 13)
            pygame.draw.line(surface, (80, 80, 80), (int(ex), int(ey)),
                             (int(gx), int(gy)), 3)

        # Ícone de estado
        font = pygame.font.SysFont(None, 20)
        if self.state == self.STATE_CHASE:
            txt = font.render("!", True, (255, 60, 60))
            surface.blit(txt, txt.get_rect(center=(int(self.x), int(self.y) - self.SIZE - 13)))
        elif self.state == self.STATE_SOUND:
            txt = font.render("?", True, (255, 210, 50))
            surface.blit(txt, txt.get_rect(center=(int(self.x), int(self.y) - self.SIZE - 13)))
        elif self.state == self.STATE_STUNNED:
            txt = font.render("*_*", True, (140, 210, 255))
            surface.blit(txt, txt.get_rect(center=(int(self.x), int(self.y) - self.SIZE - 13)))
        elif self.state == self.STATE_RELOAD:
            txt = font.render("R!", True, (255, 165, 20))
            surface.blit(txt, txt.get_rect(center=(int(self.x), int(self.y) - self.SIZE - 13)))

        # Bolinhas de ammo acima do inimigo armado
        if self.has_gun:
            dot_y = int(self.y) - self.SIZE - 24
            dot_start = int(self.x) - (self.MAX_AMMO - 1) * 4
            for i in range(self.MAX_AMMO):
                col = (255, 220, 50) if i < self.ammo else (45, 45, 45)
                pygame.draw.circle(surface, col, (dot_start + i * 8, dot_y), 3)

    def _draw_fov(self, surface):
        """Desenha o cone de visão como setor translúcido."""
        r = self.VIEW_RANGE
        cone = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
        cx = cy = r + 2

        alpha = 14 if self.state == self.STATE_PATROL else 22
        if self.state == self.STATE_SOUND:
            alpha = 18
        col = (255, 255, 100, alpha) if self.state == self.STATE_CHASE else (120, 200, 255, alpha)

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

    def _draw_dead(self, surface):
        # Poça de sangue
        pool = pygame.Surface((self.SIZE * 5, self.SIZE * 5), pygame.SRCALPHA)
        pygame.draw.ellipse(pool, (130, 0, 0, 190),
                            (6, 6, self.SIZE * 5 - 12, self.SIZE * 5 - 12))
        surface.blit(pool, (int(self.x) - self.SIZE * 2 - 6,
                             int(self.y) - self.SIZE * 2 - 6))
        # Corpo caído (rotacionado)
        body = pygame.Surface((self.SIZE * 2, self.SIZE * 2), pygame.SRCALPHA)
        pygame.draw.circle(body, (42, 42, 52), (self.SIZE, self.SIZE), self.SIZE - 2)
        rotated = pygame.transform.rotate(body, self.death_angle)
        surface.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))
