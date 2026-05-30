import pygame
import math


class Track:
    def __init__(self, screen_width, screen_height):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.points = []
        self.borders = []
        self.track_width = 220
        self._finish_font = None
        self._finish_label_font = None
        self._obstacles = []      # 렌더링용 장애물 데이터
        self.generate_track()

    def generate_track(self):
        current_y = self.screen_height - 100
        segment_count = 400
        total_length = 15000

        self.points = []
        self.borders = []
        self._widths = []
        self._perp_angles = []
        self._obstacles = []

        def smooth(t_sub):
            """코사인 이징 보간 – 경계에서 속도=0 보장"""
            return 0.5 - 0.5 * math.cos(t_sub * math.pi)

        # ═══════════════════════════════════════════════════════════════
        # 구간 설계 테이블  (어려운 코스를 앞으로 당김)
        #
        # 경계 오프셋 시퀀스:
        #   0 → +280 → -280 → +50 → +320 → -190 → +150 → -210 → +50 → 0 → 0
        #
        # 진동항 sin(t_sub·π·N): N이 정수이면 양 끝에서 0 → 연속성 유지
        # 구간폭: 직선=넓게, 코너=좁게
        #
        # 컬럼: (t0, t1, v_start, v_end, wobble_amp, wobble_freq, width_px)
        # ═══════════════════════════════════════════════════════════════
        seg_table = [
            (0.00, 0.04,    0,     0,   0,  0,  215),  # 짧은 직선 출발 (0.06→0.04)
            (0.04, 0.13,    0,  +280,   0,  0,  185),  # 빠른 우측 스윕 (헤어핀 조기 진입)
            (0.13, 0.25, +280,  -280,  50,  3,  138),  # ★ 헤어핀 대반전 (0.17→0.13 조기)
            (0.25, 0.36, -280,   +50,   0,  0,  172),  # 좌→중앙 회복
            (0.36, 0.48,  +50,  +320,  28,  2,  158),  # ★ 대형 루프 정점 (0.42→0.36 조기)
            (0.48, 0.58, +320,  -190,  65,  4,  128),  # ★ 극적인 좌측 진동
            (0.58, 0.65, -190,  +150,   0,  0,  150),  # 우측 반전
            (0.65, 0.73, +150,  -210,  60,  5,  112),  # ★ 고속 치카네 (5주기, 최협)
            (0.73, 0.83, -210,   +50,  28,  2,  145),  # 복잡한 회복
            (0.83, 0.91,  +50,     0,   0,  0,  182),  # 직선 진입로
            (0.91, 1.00,    0,     0,   0,  0,  205),  # 결승선 직선 (넓게 개방)
        ]

        for i in range(segment_count):
            t = i / segment_count
            y = current_y - (i * (total_length / segment_count))
            x_base = self.screen_width // 2

            cur = seg_table[0]
            for seg in seg_table:
                if t >= seg[0]:
                    cur = seg

            t0, t1, v0, v1, wa, wf, sw = cur
            span = t1 - t0
            t_sub = max(0.0, min(1.0, (t - t0) / span)) if span > 1e-9 else 1.0

            base   = v0 + (v1 - v0) * smooth(t_sub)
            wobble = wa * math.sin(t_sub * math.pi * wf) if wa > 0 else 0
            offset = base + wobble

            x = x_base + offset
            x = max(60, min(self.screen_width + 1000, x))
            self.points.append({"x": x, "y": y})
            self._widths.append(sw)

        # ── 경계점 계산 (인접 포인트 평균 방향각 → 틈 완전 제거) ──────
        left_side  = []
        right_side = []

        for i in range(segment_count):
            p  = self.points[i]
            hw = self._widths[i] / 2

            if i == 0:
                nx    = self.points[1]
                angle = math.atan2(nx["y"] - p["y"], nx["x"] - p["x"])
            elif i == segment_count - 1:
                px    = self.points[i - 1]
                angle = math.atan2(p["y"] - px["y"], p["x"] - px["x"])
            else:
                px    = self.points[i - 1]
                nx    = self.points[i + 1]
                angle = math.atan2(nx["y"] - px["y"], nx["x"] - px["x"])

            perp = angle + math.pi / 2
            self._perp_angles.append(perp)

            l = {"x": p["x"] + math.cos(perp) * hw, "y": p["y"] + math.sin(perp) * hw}
            r = {"x": p["x"] - math.cos(perp) * hw, "y": p["y"] - math.sin(perp) * hw}
            left_side.append(l)
            right_side.append(r)

        for i in range(segment_count - 1):
            self.borders.append([left_side[i],  left_side[i + 1]])
            self.borders.append([right_side[i], right_side[i + 1]])

        self._left_side  = left_side
        self._right_side = right_side

        # ── 장애물 생성 ──────────────────────────────────────────────────
        # 장애물은 한쪽 벽에서 안쪽으로 튀어나온 블록 형태.
        # 차량 너비(30px) 기준, 나머지 통로 ≥ 65px 확보 → 통과 가능.
        #
        # (t_center, side, depth_px, span_segs)
        # ─  side='left'  → left_side (화면 우측벽)에서 안쪽으로
        # ─  side='right' → right_side(화면 좌측벽)에서 안쪽으로
        obstacle_defs = [
            (0.19, 'right', 55, 9),   # 헤어핀 직후 – 첫 장애물 (비교적 쉬움)
            (0.39, 'left',  52, 8),   # 대형 루프 진입부 – 좌측 장애물
            (0.52, 'right', 50, 8),   # 극적인 스윕 후 – 우측 장애물
            (0.69, 'left',  42, 9),   # 치카네/회복 구간 
            (0.75, 'right', 42, 8),   # [신규 추가 1] 치카네 탈출 직후 좌측 벽면 돌출
            (0.81, 'left',  40, 8),   # [신규 추가 2] 고속 직선 주로 진입 전 최종 압박
        ]
        self._build_obstacles(left_side, right_side, segment_count, obstacle_defs)

    # ─────────────────────────────────────────────────────────────────
    def _build_obstacles(self, left_side, right_side, segment_count, defs):
        """장애물 기하 계산 및 충돌 경계선 등록"""
        for (ct, side, depth, span) in defs:
            s = int(ct * segment_count)
            s = max(2, min(segment_count - span - 2, s))

            base_pts = []
            tip_pts  = []

            for k in range(span + 1):
                idx = s + k
                if idx >= segment_count:
                    break
                perp = self._perp_angles[idx]

                if side == 'left':
                    # left_side는 +perp 방향 벽; 안쪽은 -perp 방향
                    bp = left_side[idx]
                    tp = {
                        "x": bp["x"] - math.cos(perp) * depth,
                        "y": bp["y"] - math.sin(perp) * depth,
                    }
                else:
                    # right_side는 -perp 방향 벽; 안쪽은 +perp 방향
                    bp = right_side[idx]
                    tp = {
                        "x": bp["x"] + math.cos(perp) * depth,
                        "y": bp["y"] + math.sin(perp) * depth,
                    }

                base_pts.append(bp)
                tip_pts.append(tp)

            if len(tip_pts) < 2:
                continue

            # 충돌 경계선을 borders 에 추가 → car.py 의 센서/충돌 감지에 자동 포함
            self.borders.append([base_pts[0], tip_pts[0]])          # 진입 모서리
            for k in range(len(tip_pts) - 1):
                self.borders.append([tip_pts[k], tip_pts[k + 1]])   # 장애물 측면
            self.borders.append([tip_pts[-1], base_pts[-1]])         # 출구 모서리

            self._obstacles.append({
                "side":      side,
                "base_pts":  base_pts,
                "tip_pts":   tip_pts,
            })

    # ─────────────────────────────────────────────────────────────────
    def draw(self, screen, camera_x, camera_y):
        sh = screen.get_height()
        n  = len(self._left_side)

        # 1. 아스팔트 도로면 채우기 (폴리곤 쿼드)
        for i in range(n - 1):
            ly = self._left_side[i]["y"] - camera_y
            if ly < -350 or ly > sh + 350:
                continue
            quad = [
                (self._left_side[i]["x"]    - camera_x, self._left_side[i]["y"]    - camera_y),
                (self._left_side[i+1]["x"]  - camera_x, self._left_side[i+1]["y"]  - camera_y),
                (self._right_side[i+1]["x"] - camera_x, self._right_side[i+1]["y"] - camera_y),
                (self._right_side[i]["x"]   - camera_x, self._right_side[i]["y"]   - camera_y),
            ]
            v = 34 + int(4 * math.sin(i * 0.4))   # 미세 밝기 변화 → 아스팔트 질감
            pygame.draw.polygon(screen, (v, v, v + 4), quad)

        # 2. 장애물 렌더링 (주황/흑색 교번 줄무늬 배리어)
        self._draw_obstacles(screen, camera_x, camera_y)

        # 3. 타이트 코너 커브 스트라이프 (빨강/흰색 교번)
        for i in range(n - 1):
            w = self._widths[i] if i < len(self._widths) else 200
            if w > 148:
                continue
            ly = self._left_side[i]["y"] - camera_y
            if ly < -150 or ly > sh + 150:
                continue
            c = (220, 50, 50) if (i // 5) % 2 == 0 else (245, 245, 245)
            pygame.draw.line(screen, c,
                             (self._left_side[i]["x"]   - camera_x, self._left_side[i]["y"]   - camera_y),
                             (self._left_side[i+1]["x"] - camera_x, self._left_side[i+1]["y"] - camera_y), 6)
            pygame.draw.line(screen, c,
                             (self._right_side[i]["x"]   - camera_x, self._right_side[i]["y"]   - camera_y),
                             (self._right_side[i+1]["x"] - camera_x, self._right_side[i+1]["y"] - camera_y), 6)

        # 4. 중앙 대시선
        for i in range(len(self.points) - 1):
            if i % 16 < 8:
                p1, p2 = self.points[i], self.points[i + 1]
                ly = p1["y"] - camera_y
                if ly < -100 or ly > sh + 100:
                    continue
                pygame.draw.line(screen, (65, 85, 105),
                                 (p1["x"] - camera_x, p1["y"] - camera_y),
                                 (p2["x"] - camera_x, p2["y"] - camera_y), 2)

        # 5. 외곽 경계선 (넓은 구간 – 좁은 구간은 이미 스트라이프로 표현)
        for idx, border in enumerate(self.borders):
            seg_i = idx // 2
            w = self._widths[seg_i] if seg_i < len(self._widths) else 200
            if w <= 148:
                continue
            ly = border[0]["y"] - camera_y
            if ly < -150 or ly > sh + 150:
                continue
            pygame.draw.line(screen, (155, 170, 185),
                             (border[0]["x"] - camera_x, border[0]["y"] - camera_y),
                             (border[1]["x"] - camera_x, border[1]["y"] - camera_y), 3)

        # 6. 결승선
        self._draw_finish_line(screen, camera_x, camera_y)

    # ─────────────────────────────────────────────────────────────────
    def _draw_obstacles(self, screen, camera_x, camera_y):
        """장애물을 주황/흑색 줄무늬 배리어 블록으로 렌더링"""
        sh = screen.get_height()
        for obs in self._obstacles:
            base_pts = obs["base_pts"]
            tip_pts  = obs["tip_pts"]
            nb = len(base_pts)
            if nb < 2:
                continue

            # 가시 범위 체크
            mid_y = tip_pts[nb // 2]["y"] - camera_y
            if mid_y < -300 or mid_y > sh + 300:
                continue

            # 전체 폴리곤 (주황색 베이스)
            poly = (
                [(bp["x"] - camera_x, bp["y"] - camera_y) for bp in base_pts] +
                [(tp["x"] - camera_x, tp["y"] - camera_y) for tp in reversed(tip_pts)]
            )
            pygame.draw.polygon(screen, (200, 85, 10), poly)

            # 줄무늬 (흑/주황 교번)
            for k in range(nb - 1):
                if k % 2 == 0:
                    stripe = [
                        (base_pts[k]["x"]   - camera_x, base_pts[k]["y"]   - camera_y),
                        (base_pts[k+1]["x"] - camera_x, base_pts[k+1]["y"] - camera_y),
                        (tip_pts[k+1]["x"]  - camera_x, tip_pts[k+1]["y"]  - camera_y),
                        (tip_pts[k]["x"]    - camera_x, tip_pts[k]["y"]    - camera_y),
                    ]
                    pygame.draw.polygon(screen, (25, 25, 25), stripe)

            # 외곽선
            pygame.draw.polygon(screen, (255, 160, 0), poly, 2)

    # ─────────────────────────────────────────────────────────────────
    def _draw_finish_line(self, screen, camera_x, camera_y):
        """체커기 패턴 + FINISH 라벨"""
        n      = len(self.points)
        finish = self.points[n - 1]
        prev   = self.points[max(0, n - 8)]

        dx = finish["x"] - prev["x"]
        dy = finish["y"] - prev["y"]
        length = math.hypot(dx, dy)
        if length < 0.001:
            return

        fwd_x,   fwd_y   = dx / length, dy / length
        right_x, right_y = -fwd_y, fwd_x

        tw = self._widths[-1] if self._widths else 205
        sq = 18
        num_across = max(2, int(tw / sq) + 2)
        num_along  = 5

        fx = finish["x"] - camera_x
        fy = finish["y"] - camera_y

        # 체커기 사각형
        for row in range(num_along):
            for col in range(num_across):
                along_off  = -row * sq
                across_off = (col - num_across / 2.0) * sq
                corners = []
                for da, dr in [(0, 0), (sq, 0), (sq, sq), (0, sq)]:
                    sx = fx + (along_off + da) * fwd_x + (across_off + dr) * right_x
                    sy = fy + (along_off + da) * fwd_y + (across_off + dr) * right_y
                    corners.append((sx, sy))
                color = (255, 255, 255) if (row + col) % 2 == 0 else (8, 8, 8)
                pygame.draw.polygon(screen, color, corners)

        # 결승선 강조 라인 (초록)
        lf = self._left_side[-1]
        rf = self._right_side[-1]
        pygame.draw.line(screen, (34, 197, 94),
                         (lf["x"] - camera_x, lf["y"] - camera_y),
                         (rf["x"] - camera_x, rf["y"] - camera_y), 6)

        # FINISH 라벨
        if self._finish_font is None:
            pygame.font.init()
            self._finish_font       = pygame.font.SysFont("Arial", 30, bold=True)
            self._finish_label_font = pygame.font.SysFont("Arial", 16)

        label_surf = self._finish_font.render("🏁  F I N I S H", True, (34, 197, 94))
        sub_surf   = self._finish_label_font.render("GOAL LINE", True, (148, 163, 184))

        margin = tw / 2 + 80
        lx = fx + right_x * margin - label_surf.get_width() / 2
        ly = fy + right_y * margin - label_surf.get_height() / 2
        screen.blit(label_surf, (lx, ly))
        screen.blit(sub_surf,   (lx + 14, ly + 34))