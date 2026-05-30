import pygame
import sys
import copy
import math
import random
from car import Car
from track import Track
from network import NeuralNetwork

# 설정 (초기값)
WIDTH, HEIGHT = 800, 900
CAR_COUNT = 10
MAX_GENERATIONS = 15
MAX_FRAMES_PER_GEN = 60 * 60 

class Simulation:
    def __init__(self):
        pygame.init()
        # 전체 화면 설정 및 해상도 자동 감지
        info = pygame.display.Info()
        global WIDTH, HEIGHT
        WIDTH, HEIGHT = info.current_w, info.current_h
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.NOFRAME)
        
        pygame.display.set_caption("AI Car Evolution Simulation")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Arial", 20)
        self.bold_font = pygame.font.SysFont("Arial", 32, bold=True)
        
        self.stagnation_count = 0 
        self.overall_best_distance = 0
        self.best_pool = [] 
        self.successful_gen = None # 완주에 처음 성공한 세대 번호 저장
        self.simulation_finished = False
        self.reset_all()

    def reset_all(self):
        """완전 초기화 (시연 시작 시)"""
        self.track = Track(WIDTH, HEIGHT)
        self.generation = 1
        self.best_brain = None
        self.max_distance = 0
        self.successful_gen = None
        self.simulation_finished = False
        self.start_new_generation()

    def start_new_generation(self):
        SPAWN_IDX = 3  # 차량 전체 바디가 도로면 위에 위치하도록 약간 앞에서 스폰
        start_x = self.track.points[SPAWN_IDX]["x"]
        start_y = self.track.points[SPAWN_IDX]["y"]
        
        # 초기 방향 계산 (스폰 포인트 기준으로 다음 포인트를 바라보게)
        p1 = self.track.points[SPAWN_IDX]
        p2 = self.track.points[SPAWN_IDX + 1]
        spawn_angle = math.atan2(p1["x"] - p2["x"], p1["y"] - p2["y"])
        
        self.frame_in_gen = 0 # 현재 세대 진행 프레임 초기화
        
        self.cars = []
        for i in range(CAR_COUNT):
            car = Car(start_x, start_y, 30, 50, angle=spawn_angle)
            
            if self.best_pool:
                mutation_boost = 1.5 if self.stagnation_count > 2 else 1.0
                
                if i == 0:
                    # 1등: 엘리트 보존
                    car.brain = copy.deepcopy(self.best_pool[0])
                    car.color = (34, 197, 94)
                elif i < 5:
                    # 2~5등: 상위 3대 중 무작위 2대 교차 (Recombination)
                    p1_parent = random.choice(self.best_pool)
                    p2_parent = random.choice(self.best_pool)
                    car.brain = NeuralNetwork.crossover(p1_parent, p2_parent)
                    NeuralNetwork.mutate(car.brain, amount=0.5 * mutation_boost)
                elif i < 9:
                    # 6~9등: 엘리트 기반 강력 변이 (Mutation)
                    car.brain = copy.deepcopy(self.best_pool[0])
                    NeuralNetwork.mutate(car.brain, amount=1.5 * mutation_boost, prob=0.5)
                else:
                    # 10%: 정체 돌파용 무작위 개체 (Random Immigrants)
                    car.color = (255, 165, 0)
                    car.brain = NeuralNetwork([7, 8, 3])
                    NeuralNetwork.heuristic_init(car.brain)
            else:
                NeuralNetwork.heuristic_init(car.brain)
            
            self.cars.append(car)

    def run(self):
        running = True
        while running:
            self.screen.fill((15, 23, 42)) # 다크 블루 배경
            
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r: # R키로 초기화
                        self.reset_all()
                    if event.key == pygame.K_ESCAPE or event.key == pygame.K_q: # ESC나 Q키로 종료
                        running = False

            # 업데이트 및 생존/활동 여부 확인
            if not self.simulation_finished:
                self.frame_in_gen += 1
                finish_y = self.track.points[-1]["y"]
                
                active_cars = []
                
                # 실시간 선두 확인 (완주 차량 제외하고 멀리 간 차 우선)
                running_cars = [c for c in self.cars if not c.damaged and not c.finished]
                if running_cars:
                    current_leader = max(running_cars, key=lambda c: c.distance_travelled)
                else:
                    current_leader = None
                
                for car in self.cars:
                    # 색상 업데이트: 완주차량 금색, 선두는 형광 초록, 나머지는 회색
                    if car.finished:
                        car.color = (234, 179, 8) # 완주: 금색
                    elif car == current_leader and not car.damaged:
                        car.color = (34, 197, 94) # 선두: 형광 초록
                    else:
                        car.color = (100, 116, 139, 100) # 나머지: 차분한 회색
                    
                    if not car.damaged and not car.finished:
                        car.update(self.track.borders, finish_y)
                        
                        if car.finished:
                            self.simulation_finished = True
                            self.successful_gen = self.generation
                        
                        # 소환 직후(60프레임 이내)에는 속도가 낮아도 무조건 active로 간주
                        if self.frame_in_gen < 60 or abs(car.speed) > 0.1:
                            active_cars.append(car)
                            
                        if car.distance_travelled > self.max_distance:
                            self.max_distance = car.distance_travelled
                    elif car.finished:
                        # 완주한 차량의 주행거리는 결승선까지의 총 거리로 고정
                        car.distance_travelled = abs(finish_y - car.start_y)
                        if car.distance_travelled > self.max_distance:
                            self.max_distance = car.distance_travelled

                # 모든 차가 파손되었거나, 시간이 다 되면 다음 세대로
                if not active_cars or self.frame_in_gen > MAX_FRAMES_PER_GEN:
                    # 완주 여부(finished)를 1순위, 주행거리(distance_travelled)를 2순위로 정렬
                    sorted_cars = sorted(self.cars, key=lambda c: (c.finished, c.distance_travelled), reverse=True)
                    gen_best_car = sorted_cars[0]
                    
                    # 완주 성공 기록 설정
                    if gen_best_car.finished and self.successful_gen is None:
                        self.successful_gen = self.generation
                        self.simulation_finished = True
                        
                    self.best_pool = [copy.deepcopy(c.brain) for c in sorted_cars[:3]]
                    
                    if gen_best_car.finished or gen_best_car.distance_travelled > self.overall_best_distance + 10:
                        if gen_best_car.finished:
                            self.overall_best_distance = abs(finish_y - gen_best_car.start_y)
                        else:
                            self.overall_best_distance = gen_best_car.distance_travelled
                        self.stagnation_count = 0
                    else:
                        self.stagnation_count += 1
                    
                    self.generation += 1
                    if self.generation > MAX_GENERATIONS:
                        # 15세대가 끝나면 다시 1세대부터 (학습 결과 유지하며 반복 시연 가능)
                        self.generation = 1
                        self.start_new_generation()
                    else:
                        self.start_new_generation()

            # 카메라 추적 (가장 앞에 있는 차 기준, X축도 추적)
            best_car = max(self.cars, key=lambda c: c.distance_travelled)
            camera_x = best_car.x - WIDTH * 0.5
            camera_y = best_car.y - HEIGHT * 0.7

            # 그리기
            self.track.draw(self.screen, camera_x, camera_y)
            for car in self.cars:
                self._draw_car_relative(car, camera_x, camera_y)

            self.draw_ui()
            
            pygame.display.flip()
            self.clock.tick(60)

        pygame.quit()
        sys.exit()

    def _draw_car_relative(self, car, camera_x, camera_y):
        if car.finished:
            color = (234, 179, 8) # 완주: 금색
        else:
            color = (239, 68, 68, 100) if car.damaged else car.color
            
        if car.polygon:
            points = [(p["x"] - camera_x, p["y"] - camera_y) for p in car.polygon]
            pygame.draw.polygon(self.screen, color, points)
            if car.finished:
                # 완주 차량 하이라이트 테두리
                pygame.draw.polygon(self.screen, (253, 224, 71), points, 3)
            
            # 센서는 살아있고 완주하지 않았을 때만
            if not car.damaged and not car.finished:
                for i in range(car.sensor.ray_count):
                    end = car.sensor.rays[i][1]
                    if car.sensor.readings[i]:
                        end = car.sensor.readings[i]
                    
                    pygame.draw.line(self.screen, (255, 255, 255, 30), 
                                     (car.sensor.rays[i][0]["x"] - camera_x, car.sensor.rays[i][0]["y"] - camera_y), 
                                     (end["x"] - camera_x, end["y"] - camera_y), 1)

    def draw_ui(self):
        # 1. 기존 통계 패널 (좌상단) - 높이 늘림
        overlay = pygame.Surface((270, 210), pygame.SRCALPHA)
        overlay.fill((30, 41, 59, 180))
        self.screen.blit(overlay, (20, 20))
        
        gen_text = self.bold_font.render(f"Gen: {self.generation}", True, (56, 189, 248))
        dist_text = self.font.render(f"Best: {int(self.max_distance)}m", True, (241, 245, 249))
        
        # 현재 살아 움직이는 차량 수
        alive_count = len([c for c in self.cars if not c.damaged and not c.finished])
        alive_text = self.font.render(f"Alive: {alive_count}/{CAR_COUNT}", True, (241, 245, 249))
        
        if self.successful_gen is not None:
            success_text = self.font.render(f"Goal Clear! (Gen {self.successful_gen})", True, (234, 179, 8))
        else:
            success_text = self.font.render("Goal Clear: In Progress...", True, (148, 163, 184))
            
        hint_text = self.font.render("R: Reset / ESC, Q: Quit", True, (148, 163, 184))

        self.screen.blit(gen_text, (40, 35))
        self.screen.blit(dist_text, (40, 75))
        self.screen.blit(alive_text, (40, 105))
        self.screen.blit(success_text, (40, 135))
        
        # 남은 시간 바 (Timeout)
        pygame.draw.rect(self.screen, (30, 41, 59), (40, 165, 180, 10))
        time_ratio = max(0, 1 - (self.frame_in_gen / MAX_FRAMES_PER_GEN))
        pygame.draw.rect(self.screen, (56, 189, 248), (40, 165, 180 * time_ratio, 10))
        
        self.screen.blit(hint_text, (40, 180))

        # 누적 또는 현재 완주 차량이 존재할 경우 축하 배너 렌더링
        if self.simulation_finished:
            # 완주 성공 대형 배너 렌더링 (시연용 효과 극대화)
            goal_banner = pygame.Surface((650, 160), pygame.SRCALPHA)
            goal_banner.fill((34, 197, 94, 220)) # 초록색 반투명
            pygame.draw.rect(goal_banner, (241, 245, 249), goal_banner.get_rect(), 4, border_radius=15)
            
            goal_label = self.bold_font.render("AI TRAINING COMPLETED!", True, (241, 245, 249))
            sub_label1 = self.font.render(f"Generation {self.generation} successfully cleared the track!", True, (241, 245, 249))
            sub_label2 = self.font.render("Press 'R' to restart the simulation and watch again.", True, (241, 245, 249))
            
            goal_rect = goal_label.get_rect(center=(325, 45))
            sub_rect1 = sub_label1.get_rect(center=(325, 95))
            sub_rect2 = sub_label2.get_rect(center=(325, 125))
            
            goal_banner.blit(goal_label, goal_rect)
            goal_banner.blit(sub_label1, sub_rect1)
            goal_banner.blit(sub_label2, sub_rect2)
            
            self.screen.blit(goal_banner, (WIDTH // 2 - 325, HEIGHT // 2 - 80))

        # 2. 신경망 시각화 패널 (왼쪽 하단으로 이동, 겹치지 않게 조절)
        self.draw_network_visualizer()

    def draw_network_visualizer(self):
        width, height = 250, 240
        x_offset = 20 # 왼쪽 정렬
        y_offset = 250 # 통계창 아래
        
        # 배경
        bg = pygame.Surface((width, height), pygame.SRCALPHA)
        bg.fill((15, 23, 42, 200))
        pygame.draw.rect(bg, (56, 189, 248, 100), bg.get_rect(), 1, border_radius=10)
        self.screen.blit(bg, (x_offset, y_offset))
        
        title = self.font.render("Neural Network Brain", True, (241, 245, 249))
        self.screen.blit(title, (x_offset + 20, y_offset + 10))

        # 시각화할 자동차 (현재 선두 차량)
        best_car = max(self.cars, key=lambda c: c.distance_travelled)
        network = best_car.brain
        
        # 레이어 정보 (센서 7, 은닉 8, 출력 3)
        layer_sizes = [7, 8, 3]
        layer_x = [x_offset + 40, x_offset + 125, x_offset + 210]
        
        # 노드 위치 계산
        node_positions = []
        for i, size in enumerate(layer_sizes):
            layer_nodes = []
            spacing = (height - 60) / (size + 1)
            for j in range(size):
                layer_nodes.append((layer_x[i], y_offset + 50 + (j + 1) * spacing))
            node_positions.append(layer_nodes)

        # 1. 가중치(Weights) 선 그리기
        for i in range(len(network.layers)):
            layer = network.layers[i]
            num_input_nodes = len(node_positions[i])
            for j in range(num_input_nodes):
                for k in range(len(layer.weights[j])):
                    weight = layer.weights[j][k]
                    color = (34, 197, 94) if weight > 0 else (239, 68, 68)
                    alpha = int(abs(weight) * 200)
                    intensity = min(255, alpha + 50)
                    draw_color = (intensity, intensity, intensity) if abs(weight) < 0.2 else color
                    
                    pygame.draw.line(self.screen, draw_color, 
                                     node_positions[i][j], 
                                     node_positions[i+1][k], 
                                     max(1, int(abs(weight) * 3)))

        # 2. 노드(Neurons) 그리기
        for layer in node_positions:
            for pos in layer:
                pygame.draw.circle(self.screen, (30, 41, 59), pos, 8)
                pygame.draw.circle(self.screen, (241, 245, 249), pos, 8, 2)

if __name__ == "__main__":
    try:
        sim = Simulation()
        sim.run()
    except Exception as e:
        import traceback
        with open("error.log", "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        raise e
