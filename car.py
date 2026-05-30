import pygame
import math
from network import NeuralNetwork

class Car:
    def __init__(self, x, y, width, height, angle=-math.pi/2, color=(56, 189, 248)):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.color = color
        
        self.speed = 0
        self.acceleration = 0.15
        self.max_speed = 5.0
        self.friction = 0.04
        self.angle = angle  # 초기 방향 설정
        
        self.damaged = False
        self.finished = False # 결승선 완주 여부
        self.fitness = 0
        self.distance_travelled = 0
        self.start_y = y
        
        # 신경망 구성: 센서 7개 입력 -> 은닉층 8개 -> 출력 3개 (가속, 좌, 우)
        self.brain = NeuralNetwork([7, 8, 3])
        self.sensor = Sensor(self)
        
        self.controls = {"forward": False, "left": False, "right": False}
        self.polygon = []

    def update(self, road_borders, finish_y=None):
        # 차량 주변 350px 내의 경계선만 필터링 (연산량 급감)
        nearby_borders = [
            b for b in road_borders
            if min(b[0]["y"], b[1]["y"]) - 350 <= self.y <= max(b[0]["y"], b[1]["y"]) + 350
        ]

        if not self.damaged and not self.finished:
            self._move()
            self.polygon = self._create_polygon()
            self.damaged = self._assess_damage(nearby_borders)
            self.distance_travelled = abs(self.y - self.start_y)
            
            # 결승선 완주 체크 (y 좌표가 작을수록 결승선 방향)
            if finish_y is not None and self.y <= finish_y:
                self.finished = True
                self.speed = 0
                self.controls = {"forward": False, "left": False, "right": False}
            
        if self.sensor and not self.finished:
            self.sensor.update(nearby_borders)
            # 센서 데이터 가공 (0~1 사이 값)
            offsets = [1 - s["offset"] if s else 0 for s in self.sensor.readings]
            # 인스턴스 메서드 process_inputs 호출
            outputs = self.brain.process_inputs(offsets)
            
            self.controls["forward"] = outputs[0] > 0
            self.controls["left"] = outputs[1] > 0
            self.controls["right"] = outputs[2] > 0

    def _assess_damage(self, road_borders):
        for border in road_borders:
            if self._polys_intersect(self.polygon, border):
                return True
        return False

    def _polys_intersect(self, poly1, poly2):
        for i in range(len(poly1)):
            for j in range(len(poly2)):
                touch = self._get_intersection(
                    poly1[i], poly1[(i + 1) % len(poly1)],
                    poly2[j], poly2[(j + 1) % len(poly2)]
                )
                if touch:
                    return True
        return False

    def _get_intersection(self, A, B, C, D):
        t_top = (D["x"] - C["x"]) * (A["y"] - C["y"]) - (D["y"] - C["y"]) * (A["x"] - C["x"])
        u_top = (C["y"] - A["y"]) * (A["x"] - B["x"]) - (C["x"] - A.get("x", 0) if isinstance(A, dict) else A[0]) * (A["y"] - B["y"])
        # Wait, A is a dict with x, y. Let's fix keys.
        
        t_top = (D['x']-C['x'])*(A['y']-C['y'])-(D['y']-C['y'])*(A['x']-C['x'])
        u_top = (C['y']-A['y'])*(A['x']-B['x'])-(C['x']-A['x'])*(A['y']-B['y'])
        bottom = (D['y']-C['y'])*(B['x']-A['x'])-(D['x']-C['x'])*(B['y']-A['y'])
        
        if bottom != 0:
            t = t_top / bottom
            u = u_top / bottom
            if 0 <= t <= 1 and 0 <= u <= 1:
                return {"x": A['x'] + t * (B['x'] - A['x']), "y": A['y'] + t * (B['y'] - A['y']), "offset": t}
        return None

    def _create_polygon(self):
        points = []
        rad = math.hypot(self.width, self.height) / 2
        alpha = math.atan2(self.width, self.height)
        
        angles = [
            self.angle - alpha,
            self.angle + alpha,
            math.pi + self.angle - alpha,
            math.pi + self.angle + alpha
        ]
        
        for ang in angles:
            points.append({
                "x": self.x - math.sin(ang) * rad,
                "y": self.y - math.cos(ang) * rad
            })
        return points

    def _move(self):
        if self.controls["forward"]:
            self.speed += self.acceleration
        
        if self.speed > self.max_speed: self.speed = self.max_speed
        if self.speed > 0: self.speed -= self.friction
        if abs(self.speed) < self.friction: self.speed = 0
        
        if self.speed != 0:
            flip = 1 if self.speed > 0 else -1
            if self.controls["left"]: self.angle += 0.05 * flip
            if self.controls["right"]: self.angle -= 0.05 * flip
            
        self.x -= math.sin(self.angle) * self.speed
        self.y -= math.cos(self.angle) * self.speed

    def draw(self, screen):
        color = (239, 68, 68, 128) if self.damaged else self.color
        if len(self.polygon) > 0:
            pygame.draw.polygon(screen, color, [(p["x"], p["y"]) for p in self.polygon])
        
        if not self.damaged:
            self.sensor.draw(screen)

class Sensor:
    def __init__(self, car):
        self.car = car
        self.ray_count = 7 # 5개에서 7개로 증설
        self.ray_length = 250 # 가시거리 확장
        self.ray_spread = math.pi * 0.8 # 더 넓은 시야 확보
        self.rays = []
        self.readings = []

    def update(self, road_borders):
        self.rays = []
        for i in range(self.ray_count):
            ray_angle = self._lerp(
                self.ray_spread / 2,
                -self.ray_spread / 2,
                0.5 if self.ray_count == 1 else i / (self.ray_count - 1)
            ) + self.car.angle
            
            start = {"x": self.car.x, "y": self.car.y}
            end = {
                "x": self.car.x - math.sin(ray_angle) * self.ray_length,
                "y": self.car.y - math.cos(ray_angle) * self.ray_length
            }
            self.rays.append([start, end])
            
        self.readings = []
        for ray in self.rays:
            self.readings.append(self._get_reading(ray, road_borders))

    def _get_reading(self, ray, road_borders):
        touches = []
        for border in road_borders:
            touch = self.car._get_intersection(ray[0], ray[1], border[0], border[1])
            if touch:
                touches.append(touch)
        
        if not touches: return None
        return min(touches, key=lambda x: x["offset"])

    def _lerp(self, a, b, t):
        return a + (b - a) * t

    def draw(self, screen):
        for i in range(self.ray_count):
            end = self.rays[i][1]
            if self.readings[i]:
                end = self.readings[i]
            
            # 하얀색 기본 센서 선
            pygame.draw.line(screen, (255, 255, 255, 50), (self.rays[i][0]["x"], self.rays[i][0]["y"]), (end["x"], end["y"]), 1)
            # 빨간색 충돌 지점 표시
            pygame.draw.line(screen, (239, 68, 68, 100), (end["x"], end["y"]), (self.rays[i][1]["x"], self.rays[i][1]["y"]), 1)
