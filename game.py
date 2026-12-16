import math

import pygame

import config


class Game:
    """The arrow. 0 degrees = pointing right, 90 = down (the screen's y goes down)."""

    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.x = width / 2
        self.y = height / 2
        self.heading = -90.0         # direction the arrow points now (it starts pointing up)
        self.goal_heading = -90.0    # direction it is turning to
        self.moving = False
        self.speed = 1.0             # 1 = normal, 0.5 = half speed

    def command(self, cmd):
        if cmd == "START":
            self.moving = True
        elif cmd == "STOP":
            self.moving = False
        elif cmd == "TOGGLE":
            self.moving = not self.moving
        elif cmd == "SLOW":
            self.speed = config.YELLOW_SPEED
        elif cmd == "NORMAL":
            self.speed = 1.0
        elif cmd == "RIGHT":
            self.goal_heading += 90
        elif cmd == "LEFT":
            self.goal_heading -= 90

    def update(self, dt):
        # turn smoothly toward the goal direction
        diff = self.goal_heading - self.heading
        step = config.TURN_SPEED * dt
        if abs(diff) <= step:
            self.heading = self.goal_heading
        else:
            self.heading += step if diff > 0 else -step

        # move (the arrow comes out the other side when it leaves the screen)
        if self.moving:
            rad = math.radians(self.heading)
            self.x = (self.x + math.cos(rad) * config.ARROW_SPEED * self.speed * dt) % self.w
            self.y = (self.y + math.sin(rad) * config.ARROW_SPEED * self.speed * dt) % self.h

    def draw(self, screen):
        c = math.cos(math.radians(self.heading))
        s = math.sin(math.radians(self.heading))
        shape = [(32, 0), (-20, -20), (-8, 0), (-20, 20)]
        points = [(self.x + px * c - py * s, self.y + px * s + py * c) for px, py in shape]
        color = (80, 220, 120) if self.moving else (200, 200, 200)
        pygame.draw.polygon(screen, color, points)
