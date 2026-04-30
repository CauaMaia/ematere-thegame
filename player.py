import pygame
import math


# ── Geometric helpers ─────────────────────────────────────────────────────────
def scale_surface(surface, factor):
    """Transformação de escala."""
    w = int(surface.get_width() * factor)
    h = int(surface.get_height() * factor)
    return pygame.transform.scale(surface, (w, h))


class Bullet:
    SPEED = 620

    def __init__(self, x, y, angle_deg):
        self.x = float(x)
        self.y = float(y)
        self.angle = angle_deg
        rad = math.radians(angle_deg)
        self.vx = math.cos(rad) * self.SPEED
        self.vy = math.sin(rad) * self.SPEED
        self.alive = True
        self.radius = 4

    def update(self, dt):
        # Translação
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, surface):
        pygame.draw.circle(surface, (255, 220, 50),
                           (int(self.x), int(self.y)), self.radius)

    def get_rect(self):
        return pygame.Rect(self.x - self.radius, self.y - self.radius,
                           self.radius * 2, self.radius * 2)


class ThrownWeapon:
    SPEED = 420

    def __init__(self, x, y, angle_deg):
        self.x = float(x)
        self.y = float(y)
        self.angle = angle_deg
        rad = math.radians(angle_deg)
        self.vx = math.cos(rad) * self.SPEED
        self.vy = math.sin(rad) * self.SPEED
        self.alive = True
        self.rotation = 0.0
        self.travel = 0.0
        self.max_travel = 240
        self.ammo = 0   # preenchido por Player.throw_weapon()

    def update(self, dt):
        # Translação + rotação contínua
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.rotation += 700 * dt
        self.travel += self.SPEED * dt
        if self.travel >= self.max_travel:
            self.alive = False

    def draw(self, surface):
        surf = pygame.Surface((18, 7), pygame.SRCALPHA)
        surf.fill((160, 90, 25))
        rotated = pygame.transform.rotate(surf, -self.rotation)
        surface.blit(rotated, rotated.get_rect(center=(int(self.x), int(self.y))))

    def get_rect(self):
        return pygame.Rect(self.x - 10, self.y - 10, 20, 20)


class ClaudeEffect:
    """Efeito visual do assistente especial."""
    DURATION = 1.6

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.timer = 0.0
        self.alive = True

    def update(self, dt):
        self.timer += dt
        if self.timer >= self.DURATION:
            self.alive = False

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


class Player:
    SPEED           = 205
    MELEE_RANGE     = 62   # profundidade do soco (pixels à frente)
    MELEE_WIDTH     = 52   # largura do hitbox (cobre dois lados do braço)
    MELEE_COOLDOWN  = 0.45
    SHOOT_COOLDOWN  = 0.33
    SPECIAL_COOLDOWN = 8.0
    SIZE            = 17

    MAX_AMMO = 5

    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.angle = 0.0       # rotação (graus)
        self.alive = True
        self.has_gun = True
        self.ammo    = self.MAX_AMMO
        self.flip_x = False    # reflexão horizontal

        self.bullets        = []
        self.thrown_weapons = []
        self.effects        = []

        self.melee_cooldown  = 0.0
        self.shoot_cooldown  = 0.0
        self.special_cooldown = 0.0
        self.melee_anim      = 0.0

        # Flag lida pelo game para alertar inimigos com o som do tiro
        self.fired_this_frame = False
        self.fired_pos = (0.0, 0.0)

    def get_rect(self):
        return pygame.Rect(self.x - self.SIZE, self.y - self.SIZE,
                           self.SIZE * 2, self.SIZE * 2)

    def aim_at(self, wx, wy):
        """Aponta para coordenada de mundo (rotação 360°)."""
        dx = wx - self.x
        dy = wy - self.y
        self.angle = math.degrees(math.atan2(dy, dx))
        # Reflexão: espelha sprite quando vira para esquerda
        self.flip_x = dx < 0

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

        rx = pygame.Rect(nx - self.SIZE, self.y - self.SIZE,
                         self.SIZE * 2, self.SIZE * 2)
        ry = pygame.Rect(self.x - self.SIZE, ny - self.SIZE,
                         self.SIZE * 2, self.SIZE * 2)

        if not any(rx.colliderect(o) for o in obstacles):
            self.x = nx
        if not any(ry.colliderect(o) for o in obstacles):
            self.y = ny

    def shoot(self):
        if self.has_gun and self.shoot_cooldown <= 0 and self.ammo > 0:
            self.bullets.append(Bullet(self.x, self.y, self.angle))
            self.shoot_cooldown = self.SHOOT_COOLDOWN
            self.ammo -= 1
            self.fired_this_frame = True
            self.fired_pos = (self.x, self.y)
            # Arma permanece na mão mesmo vazia — ainda pode ser jogada

    def throw_weapon(self):
        if self.has_gun:
            tw = ThrownWeapon(self.x, self.y, self.angle)
            tw.ammo = self.ammo
            self.thrown_weapons.append(tw)
            self.has_gun = False
            self.ammo = 0
            self.shoot_cooldown = 0.18

    def melee(self, enemies, obstacle_rects=()):
        """
        Ataque corpo a corpo com hitbox retangular projetada na direção da mira.
        Inclui verificação de linha de visão: paredes bloqueiam o soco.
        """
        if self.melee_cooldown > 0:
            return []
        self.melee_cooldown = self.MELEE_COOLDOWN
        self.melee_anim = 0.22

        rad = math.radians(self.angle)
        reach = self.SIZE + self.MELEE_RANGE / 2
        hx = self.x + math.cos(rad) * reach
        hy = self.y + math.sin(rad) * reach

        half_w = self.MELEE_WIDTH // 2
        half_h = self.MELEE_RANGE // 2
        hit_rect = pygame.Rect(hx - half_w, hy - half_h,
                               self.MELEE_WIDTH, self.MELEE_RANGE)

        hit = []
        for e in enemies:
            if hit_rect.colliderect(e.get_rect()):
                # Parede entre player e inimigo bloqueia o soco
                if not self._wall_between(e.x, e.y, obstacle_rects):
                    hit.append(e)
        return hit

    def _wall_between(self, tx, ty, obstacle_rects):
        """Retorna True se algum obstáculo bloqueia a linha player→(tx,ty)."""
        dx = tx - self.x
        dy = ty - self.y
        dist = math.hypot(dx, dy)
        if dist < 1:
            return False
        steps = max(5, int(dist / 12))
        for i in range(1, steps):
            t = i / steps
            pt = pygame.Rect(self.x + dx * t - 4, self.y + dy * t - 4, 8, 8)
            for rect in obstacle_rects:
                if pt.colliderect(rect):
                    return True
        return False

    def use_special(self, enemies):
        """Chama Claude: atordoa o inimigo mais próximo no alcance."""
        if self.special_cooldown > 0 or not enemies:
            return None
        nearest = min(enemies, key=lambda e: math.hypot(e.x - self.x, e.y - self.y))
        if math.hypot(nearest.x - self.x, nearest.y - self.y) > 310:
            return None
        self.special_cooldown = self.SPECIAL_COOLDOWN
        self.effects.append(ClaudeEffect(nearest.x, nearest.y - 30))
        nearest.stun(2.2)
        return nearest

    def pick_up_gun(self, ammo=5):
        self.has_gun = True
        self.ammo = max(1, ammo)

    def update(self, dt):
        self.fired_this_frame = False   # limpa a cada frame; game lê antes disso
        self.shoot_cooldown  = max(0, self.shoot_cooldown - dt)
        self.melee_cooldown  = max(0, self.melee_cooldown - dt)
        self.special_cooldown = max(0, self.special_cooldown - dt)
        self.melee_anim      = max(0, self.melee_anim - dt)

        for b in self.bullets:
            b.update(dt)
        self.bullets = [b for b in self.bullets if b.alive]

        for tw in self.thrown_weapons:
            tw.update(dt)
        self.thrown_weapons = [tw for tw in self.thrown_weapons if tw.alive]

        for ef in self.effects:
            ef.update(dt)
        self.effects = [ef for ef in self.effects if ef.alive]

    # ── Draw ──────────────────────────────────────────────────────────────────
    def draw(self, surface):
        for ef in self.effects:
            ef.draw(surface)
        for tw in self.thrown_weapons:
            tw.draw(surface)
        for b in self.bullets:
            b.draw(surface)

        body = pygame.Surface((self.SIZE * 2, self.SIZE * 2), pygame.SRCALPHA)

        # Sombra
        sh = pygame.Surface((self.SIZE * 2, 10), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 55), sh.get_rect())
        surface.blit(sh, (int(self.x) - self.SIZE, int(self.y) + self.SIZE - 4))

        # Corpo
        pygame.draw.circle(body, (215, 175, 135), (self.SIZE, self.SIZE), self.SIZE - 2)
        pygame.draw.circle(body, (185, 45, 45), (self.SIZE, self.SIZE), self.SIZE - 2, 2)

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

        # Arco de melee
        if self.melee_anim > 0:
            # Visualiza o hitbox real: rect rotacionado na direção da mira
            alpha = int(170 * (self.melee_anim / 0.22))
            rad_m  = math.radians(self.angle)
            reach  = self.SIZE + self.MELEE_RANGE / 2
            hx = self.x + math.cos(rad_m) * reach
            hy = self.y + math.sin(rad_m) * reach

            hw = self.MELEE_WIDTH / 2
            hh = self.MELEE_RANGE / 2
            local_corners = [(-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh)]
            cos_a, sin_a = math.cos(rad_m), math.sin(rad_m)
            world_pts = [
                (hx + cx * cos_a - cy * sin_a,
                 hy + cx * sin_a + cy * cos_a)
                for cx, cy in local_corners
            ]

            # Surface temporária do tamanho do hitbox para alpha
            pad = 4
            tmp_w = int(self.MELEE_WIDTH + pad * 2)
            tmp_h = int(self.MELEE_RANGE + pad * 2)
            tmp = pygame.Surface((tmp_w, tmp_h), pygame.SRCALPHA)
            local_pts = [(cx + hw + pad, cy + hh + pad) for cx, cy in local_corners]
            pygame.draw.polygon(tmp, (255, 200, 50, alpha), local_pts)
            pygame.draw.polygon(tmp, (255, 240, 100, min(255, alpha + 40)), local_pts, 2)
            rotated_tmp = pygame.transform.rotate(tmp, -self.angle)
            surface.blit(rotated_tmp,
                         rotated_tmp.get_rect(center=(int(hx), int(hy))))

        # Reflexão (flip horizontal baseado na direção)
        if self.flip_x:
            body = pygame.transform.flip(body, True, False)
        surface.blit(body, (int(self.x) - self.SIZE, int(self.y) - self.SIZE))

        # Nome
        font = pygame.font.SysFont(None, 17)
        name = font.render("Ematere", True, (255, 255, 255))
        surface.blit(name, name.get_rect(center=(int(self.x), int(self.y) - self.SIZE - 8)))

    def draw_hud(self, surface, screen_w, screen_h):
        font = pygame.font.SysFont(None, 22)

        # Balas como bolinhas (● cheio = bala, ○ vazio = gasto)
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
        else:
            surface.blit(font.render("SEM ARMA", True, (180, 60, 60)), (10, screen_h - 62))

        sp_ready = self.special_cooldown <= 0
        sp_col   = (90, 195, 255) if sp_ready else (140, 140, 190)
        sp_label = f"CLAUDE: {'PRONTO' if sp_ready else f'{self.special_cooldown:.1f}s'}"
        surface.blit(font.render(sp_label, True, sp_col), (10, screen_h - 37))

        # Barra de cooldown do especial
        bar_w = 120
        fill = max(0.0, 1.0 - self.special_cooldown / self.SPECIAL_COOLDOWN)
        pygame.draw.rect(surface, (40, 40, 80), (10, screen_h - 18, bar_w, 9))
        pygame.draw.rect(surface, (90, 170, 255), (10, screen_h - 18, int(bar_w * fill), 9))
