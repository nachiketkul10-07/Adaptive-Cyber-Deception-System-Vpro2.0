"""Standalone Pygame Computer-to-Computer ADCS Live Simulation.

Visualizes:
- OUTSIDE (Left): User's workstation/computer sending requests & receiving responses.
- NETWORK (Center): Animated TLS packets flowing computer-to-computer.
- INSIDE (Right): ADCS internal defense pipeline (Auth/Geo, RBAC, Isolation Forest,
  Risk & Trust, Policy Engine, Deception/Sandbox, and Unblock Safety Multiplier).

Run:
    python simulation/adcs_pygame_sim.py
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import pygame  # noqa: E402
from adcs.api.live_simulator import run_live_simulation  # noqa: E402

WIDTH, HEIGHT = 1360, 820
FPS = 60

# Dark Watermelon Cyber palette (no purple/violet)
BG_DARK = (8, 14, 20)
GRID_LINE = (16, 36, 44)
PANEL_BG = (13, 22, 30)
PANEL_ALT = (17, 29, 39)
BORDER_SUBTLE = (34, 58, 72)
TEXT_PRIMARY = (238, 244, 248)
TEXT_MUTED = (138, 160, 176)

TEAL = (20, 184, 166)
TEAL_BRIGHT = (45, 212, 191)
AMBER = (245, 158, 11)
ROSE = (251, 113, 133)
RED = (239, 68, 68)
SLATE = (71, 85, 105)

STATUS_COLORS: dict[str, tuple[int, int, int]] = {
    "PASS": TEAL_BRIGHT,
    "WARN": AMBER,
    "TRAP": ROSE,
    "BLOCK": RED,
    "SKIP": SLATE,
}

SCENARIO_BUTTONS = [
    ("normal_original", "1. Normal Access"),
    ("rbac_denied", "2. RBAC Denied"),
    ("context_drift_modified", "3. Context Drift"),
    ("anomaly_decoy_sandbox", "4. IF Anomaly"),
    ("sandbox_trap_autoblock", "5. Trap Block"),
    ("unblock_safety_multiplier", "6. Unblock 1.26x"),
    ("mandatory_location_blocked", "7. Geo Gate"),
]


def decision_color(decision: str) -> tuple[int, int, int]:
    if decision == "ORIGINAL":
        return TEAL_BRIGHT
    if decision == "MODIFIED":
        return AMBER
    if decision == "DECOY":
        return ROSE
    return RED


def draw_box(
    surface: pygame.Surface,
    rect: pygame.Rect,
    fill: tuple[int, int, int],
    border: tuple[int, int, int],
    border_width: int = 1,
    radius: int = 10,
) -> None:
    pygame.draw.rect(surface, fill, rect, border_radius=radius)
    pygame.draw.rect(surface, border, rect, width=border_width, border_radius=radius)


def wrap_text(font: pygame.font.Font, text: str, max_width: int) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines() or [""]:
        words = raw_line.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if font.size(candidate)[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current or not raw_line:
            lines.append(current)
    return lines


class ButtonRect:
    def __init__(self, key: str, label: str, rect: pygame.Rect, primary: bool = False):
        self.key = key
        self.label = label
        self.rect = rect
        self.primary = primary


class ADCSPygameSimulator:
    def __init__(self, headless: bool = False):
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        pygame.init()
        pygame.display.set_caption("ADCS — Computer-to-Computer Live Cyber Deception Simulator")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()

        self.font_title = pygame.font.SysFont("segoeui", 20, bold=True)
        self.font_heading = pygame.font.SysFont("segoeui", 15, bold=True)
        self.font_body = pygame.font.SysFont("segoeui", 13)
        self.font_small = pygame.font.SysFont("segoeui", 11)
        self.font_mono = pygame.font.SysFont("consolas", 12)
        self.font_mono_sm = pygame.font.SysFont("consolas", 11)

        self.all_scenarios: list[dict[str, Any]] = run_live_simulation("ALL")["scenarios"]
        self.active_scenarios: list[dict[str, Any]] = list(self.all_scenarios)
        self.scenario_idx = 0
        self.stage_idx = 0
        self.stage_elapsed = 0.0
        self.is_playing = True
        self.run_all_mode = True
        self.speed = 1.0
        self.packet_t = 0.0
        self.time_acc = 0.0

        self.buttons: list[ButtonRect] = self._build_buttons()

    def _build_buttons(self) -> list[ButtonRect]:
        buttons: list[ButtonRect] = []
        x = 20
        y = 54
        for key, label in SCENARIO_BUTTONS:
            w = 128
            buttons.append(ButtonRect(key, label, pygame.Rect(x, y, w, 32)))
            x += w + 8

        # Action buttons on the right of the top bar
        buttons.append(ButtonRect("RUN_ALL", "RUN FULL DEMO", pygame.Rect(980, y, 140, 32), primary=True))
        buttons.append(ButtonRect("PLAY_PAUSE", "Pause", pygame.Rect(1128, y, 72, 32)))
        buttons.append(ButtonRect("SPEED", "1x", pygame.Rect(1208, y, 52, 32)))
        buttons.append(ButtonRect("REPLAY", "Replay", pygame.Rect(1268, y, 72, 32)))
        return buttons

    def select_scenario(self, scenario_id: str) -> None:
        if scenario_id == "ALL":
            self.active_scenarios = list(self.all_scenarios)
            self.run_all_mode = True
        else:
            self.active_scenarios = [s for s in self.all_scenarios if s["id"] == scenario_id]
            self.run_all_mode = False
        self.scenario_idx = 0
        self.stage_idx = 0
        self.stage_elapsed = 0.0
        self.is_playing = True

    def handle_click(self, pos: tuple[int, int]) -> None:
        for btn in self.buttons:
            if not btn.rect.collidepoint(pos):
                continue
            if btn.key == "RUN_ALL":
                self.select_scenario("ALL")
            elif btn.key == "PLAY_PAUSE":
                self.is_playing = not self.is_playing
                btn.label = "Pause" if self.is_playing else "Play"
            elif btn.key == "SPEED":
                self.speed = 2.0 if self.speed == 1.0 else 1.0
                btn.label = "2x" if self.speed == 2.0 else "1x"
            elif btn.key == "REPLAY":
                self.scenario_idx = 0
                self.stage_idx = 0
                self.stage_elapsed = 0.0
                self.is_playing = True
            else:
                self.select_scenario(btn.key)
            for b in self.buttons:
                if b.key == "PLAY_PAUSE":
                    b.label = "Pause" if self.is_playing else "Play"
            break

    def update(self, dt: float) -> None:
        self.time_acc += dt
        self.packet_t = (self.packet_t + dt * 0.9 * self.speed) % 1.0
        if not self.is_playing or not self.active_scenarios:
            return

        current = self.active_scenarios[self.scenario_idx]
        step_duration = 1.25 / self.speed
        self.stage_elapsed += dt
        if self.stage_elapsed >= step_duration:
            self.stage_elapsed = 0.0
            if self.stage_idx < len(current["stages"]) - 1:
                self.stage_idx += 1
            elif self.run_all_mode and self.scenario_idx < len(self.active_scenarios) - 1:
                self.scenario_idx += 1
                self.stage_idx = 0
            else:
                self.is_playing = False
                for b in self.buttons:
                    if b.key == "PLAY_PAUSE":
                        b.label = "Play"

    def draw_grid(self) -> None:
        self.screen.fill(BG_DARK)
        for gx in range(0, WIDTH, 34):
            pygame.draw.line(self.screen, GRID_LINE, (gx, 0), (gx, HEIGHT), 1)
        for gy in range(0, HEIGHT, 34):
            pygame.draw.line(self.screen, GRID_LINE, (0, gy), (WIDTH, gy), 1)

    def draw_header_and_controls(self, scenario: dict[str, Any]) -> None:
        title = self.font_title.render(
            "ADCS — Computer-to-Computer Live Cyber Deception Simulation", True, TEXT_PRIMARY
        )
        self.screen.blit(title, (20, 14))

        mode_text = f"Scenario {self.scenario_idx + 1}/{len(self.active_scenarios)}: {scenario['title']}"
        mode_surf = self.font_mono.render(mode_text, True, TEAL_BRIGHT)
        self.screen.blit(mode_surf, (WIDTH - mode_surf.get_width() - 20, 18))

        mouse_pos = pygame.mouse.get_pos()
        for btn in self.buttons:
            is_selected = btn.key == scenario["id"] and not self.run_all_mode
            hovered = btn.rect.collidepoint(mouse_pos)
            if btn.primary:
                fill = TEAL if not hovered else TEAL_BRIGHT
                border = TEAL_BRIGHT
                txt_col = (6, 15, 18)
            elif is_selected:
                fill = (18, 56, 60)
                border = TEAL_BRIGHT
                txt_col = TEAL_BRIGHT
            else:
                fill = PANEL_ALT if not hovered else (26, 42, 56)
                border = TEAL if hovered else BORDER_SUBTLE
                txt_col = TEXT_PRIMARY
            draw_box(self.screen, btn.rect, fill, border, border_width=2 if is_selected else 1, radius=7)
            lbl = self.font_small.render(btn.label, True, txt_col)
            self.screen.blit(
                lbl,
                (btn.rect.centerx - lbl.get_width() // 2, btn.rect.centery - lbl.get_height() // 2),
            )

    def draw_user_computer(self, scenario: dict[str, Any]) -> tuple[int, int]:
        """Draw LEFT panel: User's Outside Workstation."""
        outer = pygame.Rect(20, 102, 410, 610)
        draw_box(self.screen, outer, PANEL_BG, BORDER_SUBTLE, 1, 12)

        hdr = self.font_heading.render("OUTSIDE: USER COMPUTER (CLIENT)", True, TEAL_BRIGHT)
        self.screen.blit(hdr, (36, 116))

        ctx = scenario["user_context"]
        dec = scenario["metrics"]["decision"]
        dec_col = decision_color(dec)

        # Monitor frame
        monitor = pygame.Rect(38, 148, 374, 240)
        draw_box(self.screen, monitor, (9, 15, 22), TEAL if self.stage_idx < 2 else dec_col, 2, 10)
        # Monitor stand
        pygame.draw.rect(self.screen, BORDER_SUBTLE, pygame.Rect(200, 388, 50, 16))
        pygame.draw.rect(self.screen, BORDER_SUBTLE, pygame.Rect(165, 404, 120, 8), border_radius=4)

        # Inside monitor: User Identity & Action
        self.screen.blit(self.font_mono.render(f"USER   : {ctx['username']} ({ctx['role']})", True, TEXT_PRIMARY), (52, 162))
        self.screen.blit(self.font_mono.render(f"DEPT   : {ctx['department']}", True, TEXT_MUTED), (52, 182))
        self.screen.blit(self.font_mono.render(f"DEVICE : {ctx['device']}", True, TEXT_MUTED), (52, 202))
        self.screen.blit(self.font_mono.render(f"GEO/IP : {ctx['location']}", True, AMBER if "VPN" in ctx['location'] or "Proxy" in ctx['location'] or "DENIED" in ctx['location'] else TEAL_BRIGHT), (52, 222))

        pygame.draw.line(self.screen, BORDER_SUBTLE, (52, 248), (398, 248), 1)
        self.screen.blit(self.font_heading.render("User Action:", True, TEXT_PRIMARY), (52, 258))
        action_line = f"Requesting -> {ctx['target_file']}"
        self.screen.blit(self.font_mono.render(action_line[:44], True, TEAL_BRIGHT), (52, 282))
        self.screen.blit(
            self.font_mono_sm.render(f"File Sensitivity: {ctx['file_sensitivity']:.2f}", True, TEXT_MUTED),
            (52, 304),
        )

        # Status badge inside user's screen
        stage_done = self.stage_idx >= len(scenario["stages"]) - 1
        client_status = f"RECEIVED: {dec}" if stage_done else "AWAITING SERVER RESPONSE..."
        badge_col = dec_col if stage_done else AMBER
        badge_rect = pygame.Rect(52, 336, 346, 36)
        draw_box(self.screen, badge_rect, (18, 28, 38), badge_col, 1, 6)
        b_surf = self.font_mono.render(client_status, True, badge_col)
        self.screen.blit(b_surf, (badge_rect.centerx - b_surf.get_width() // 2, badge_rect.centery - b_surf.get_height() // 2))

        # Delivered content box below monitor
        resp_box = pygame.Rect(38, 424, 374, 270)
        draw_box(self.screen, resp_box, (10, 16, 23), BORDER_SUBTLE, 1, 10)
        self.screen.blit(self.font_heading.render("What Arrived on User's Screen:", True, TEXT_PRIMARY), (52, 436))
        if stage_done:
            wrapped = wrap_text(self.font_mono_sm, scenario["preview"], 346)[:12]
            ry = 464
            for line in wrapped:
                self.screen.blit(self.font_mono_sm.render(line, True, dec_col if dec != "ORIGINAL" else TEAL_BRIGHT), (52, ry))
                ry += 18
        else:
            self.screen.blit(self.font_mono_sm.render("Transmitting request & evaluating ADCS pipeline...", True, TEXT_MUTED), (52, 470))

        return (outer.right, 268)

    def draw_network_channel(
        self,
        left_pt: tuple[int, int],
        right_pt: tuple[int, int],
        scenario: dict[str, Any],
    ) -> None:
        """Draw CENTER animated computer-to-computer network conduit."""
        cx = (left_pt[0] + right_pt[0]) // 2
        y_req = left_pt[1] - 32
        y_resp = left_pt[1] + 48

        # Request line (Client -> Server)
        pygame.draw.line(self.screen, BORDER_SUBTLE, (left_pt[0], y_req), (right_pt[0], y_req), 3)
        req_lbl = self.font_mono_sm.render("TLS REQUEST ->", True, TEAL_BRIGHT)
        self.screen.blit(req_lbl, (cx - req_lbl.get_width() // 2, y_req - 22))

        # Response line (Server -> Client)
        dec = scenario["metrics"]["decision"]
        resp_col = decision_color(dec)
        pygame.draw.line(self.screen, BORDER_SUBTLE, (left_pt[0], y_resp), (right_pt[0], y_resp), 3)
        resp_lbl = self.font_mono_sm.render(f"<- {dec}", True, resp_col)
        self.screen.blit(resp_lbl, (cx - resp_lbl.get_width() // 2, y_resp + 12))

        # Animated request packet
        if self.stage_idx <= 2:
            px = int(left_pt[0] + (right_pt[0] - left_pt[0]) * self.packet_t)
            pygame.draw.circle(self.screen, TEAL, (px, y_req), 11)
            pygame.draw.circle(self.screen, TEAL_BRIGHT, (px, y_req), 6)

        # Animated response packet returning
        if self.stage_idx >= 4:
            px = int(right_pt[0] - (right_pt[0] - left_pt[0]) * self.packet_t)
            pygame.draw.circle(self.screen, resp_col, (px, y_resp), 11)
            pygame.draw.circle(self.screen, TEXT_PRIMARY, (px, y_resp), 5)

        # Center gateway icon
        gw = pygame.Rect(cx - 56, y_req + 10, 112, 30)
        draw_box(self.screen, gw, PANEL_ALT, TEAL, 1, 6)
        gw_lbl = self.font_mono_sm.render("HTTPS / TLS 1.3", True, TEXT_PRIMARY)
        self.screen.blit(gw_lbl, (gw.centerx - gw_lbl.get_width() // 2, gw.centery - gw_lbl.get_height() // 2))

    def draw_adcs_server(self, scenario: dict[str, Any]) -> tuple[int, int]:
        """Draw RIGHT panel: ADCS Internal Defense Server."""
        outer = pygame.Rect(580, 102, 760, 610)
        draw_box(self.screen, outer, PANEL_BG, BORDER_SUBTLE, 1, 12)

        hdr = self.font_heading.render("INSIDE: ADCS DEFENSE SYSTEM (REAL ENGINE PIPELINE)", True, TEAL_BRIGHT)
        self.screen.blit(hdr, (598, 116))

        stages = scenario["stages"]
        # 6 internal pipeline boxes in a 2x3 grid
        box_w, box_h = 226, 86
        start_x, start_y = 602, 152
        gap_x, gap_y = 20, 22

        for idx, st in enumerate(stages):
            row = idx // 3
            col = idx % 3
            bx = start_x + col * (box_w + gap_x)
            by = start_y + row * (box_h + gap_y)
            rect = pygame.Rect(bx, by, box_w, box_h)

            is_current = idx == self.stage_idx
            is_reached = idx <= self.stage_idx
            st_col = STATUS_COLORS.get(st["status"], SLATE) if is_reached else SLATE

            if is_current:
                pulse = int(2 + 2 * math.sin(self.time_acc * 8))
                glow_rect = rect.inflate(pulse * 2, pulse * 2)
                pygame.draw.rect(self.screen, st_col, glow_rect, width=2, border_radius=12)

            draw_box(self.screen, rect, PANEL_ALT if is_reached else (12, 19, 26), st_col, 2 if is_current else 1, 9)
            title = self.font_heading.render(f"{idx + 1}. {st['name']}", True, TEXT_PRIMARY if is_reached else TEXT_MUTED)
            self.screen.blit(title, (bx + 12, by + 10))

            badge_text = st["status"] if is_reached else "PENDING"
            badge = self.font_mono_sm.render(badge_text, True, st_col if is_reached else TEXT_MUTED)
            self.screen.blit(badge, (bx + box_w - badge.get_width() - 12, by + 12))

            detail_lines = wrap_text(self.font_small, st["detail"], box_w - 24)[:2]
            dy = by + 38
            for dl in detail_lines:
                self.screen.blit(self.font_small.render(dl, True, TEXT_MUTED), (bx + 12, dy))
                dy += 16

        # Live Metrics Gauges (Bottom-Left of Server Panel)
        m = scenario["metrics"]
        metrics_rect = pygame.Rect(602, 376, 355, 318)
        draw_box(self.screen, metrics_rect, (10, 16, 23), BORDER_SUBTLE, 1, 10)
        self.screen.blit(self.font_heading.render("Live Risk, Anomaly & Trust Engine", True, TEXT_PRIMARY), (618, 390))

        bars = [
            ("Effective Risk", m["effective_risk"], RED if m["effective_risk"] >= 0.7 else AMBER if m["effective_risk"] >= 0.4 else TEAL_BRIGHT),
            ("Isolation Forest", m["anomaly_score"], ROSE if m["anomaly_score"] >= 0.8 else AMBER if m["anomaly_score"] >= 0.5 else TEAL_BRIGHT),
            ("User Trust", m["trust_score"], TEAL_BRIGHT if m["trust_score"] >= 0.6 else AMBER),
            ("Raw Risk", m["raw_risk"], AMBER),
        ]
        by_bar = 426
        for label, val, col in bars:
            self.screen.blit(self.font_body.render(label, True, TEXT_MUTED), (618, by_bar))
            val_surf = self.font_mono.render(f"{val:.2f}", True, col)
            self.screen.blit(val_surf, (940 - val_surf.get_width(), by_bar))
            track = pygame.Rect(618, by_bar + 22, 322, 12)
            pygame.draw.rect(self.screen, (24, 36, 46), track, border_radius=6)
            fill_w = max(0, min(322, int(322 * val)))
            if fill_w > 0:
                pygame.draw.rect(self.screen, col, pygame.Rect(618, by_bar + 22, fill_w, 12), border_radius=6)
            by_bar += 50

        mult_txt = f"Unblock Safety Multiplier: {m['unblock_multiplier']:.2f}x"
        self.screen.blit(self.font_mono.render(mult_txt, True, AMBER if m["unblock_multiplier"] > 1.05 else TEAL_BRIGHT), (618, 642))

        # Containment / Vault Decision Panel (Bottom-Right of Server Panel)
        vault_rect = pygame.Rect(974, 376, 348, 318)
        dec = m["decision"]
        dec_col = decision_color(dec)
        draw_box(self.screen, vault_rect, (10, 16, 23), dec_col, 2, 10)
        self.screen.blit(self.font_heading.render("ADCS Containment & Response", True, TEXT_PRIMARY), (990, 390))

        dec_banner = pygame.Rect(990, 424, 316, 44)
        draw_box(self.screen, dec_banner, (18, 28, 38), dec_col, 1, 8)
        d_surf = self.font_heading.render(f"OUTCOME: {dec}", True, dec_col)
        self.screen.blit(d_surf, (dec_banner.centerx - d_surf.get_width() // 2, dec_banner.centery - d_surf.get_height() // 2))

        summary_lines = wrap_text(self.font_body, scenario["summary"], 312)
        sy = 486
        for sl in summary_lines:
            self.screen.blit(self.font_body.render(sl, True, TEXT_PRIMARY), (990, sy))
            sy += 20

        active_stage = stages[self.stage_idx]
        self.screen.blit(self.font_heading.render("Current Step:", True, TEAL_BRIGHT), (990, 588))
        for al in wrap_text(self.font_small, f"{active_stage['name']}: {active_stage['detail']}", 312)[:3]:
            self.screen.blit(self.font_small.render(al, True, TEXT_MUTED), (990, 610 + 16 * wrap_text(self.font_small, f"{active_stage['name']}: {active_stage['detail']}", 312).index(al)))

        return (outer.left, 268)

    def draw_footer(self, scenario: dict[str, Any]) -> None:
        footer = pygame.Rect(20, 728, WIDTH - 40, 74)
        draw_box(self.screen, footer, PANEL_BG, BORDER_SUBTLE, 1, 10)
        st = scenario["stages"][self.stage_idx]
        st_col = STATUS_COLORS.get(st["status"], TEXT_PRIMARY)
        line1 = f"[STAGE {self.stage_idx + 1}/6 • {st['name'].upper()} • {st['status']}]  {st['detail']}"
        self.screen.blit(self.font_mono.render(line1[:135], True, st_col), (36, 744))
        line2 = "Tip: Click any situation button above to inspect it individually, or click 'RUN FULL DEMO' to run all 7 scenarios."
        self.screen.blit(self.font_small.render(line2, True, TEXT_MUTED), (36, 772))

    def render_frame(self) -> None:
        scenario = self.active_scenarios[self.scenario_idx]
        self.draw_grid()
        self.draw_header_and_controls(scenario)
        left_pt = self.draw_user_computer(scenario)
        right_pt = self.draw_adcs_server(scenario)
        self.draw_network_channel(left_pt, right_pt, scenario)
        self.draw_footer(scenario)
        pygame.display.flip()

    def run(self, max_frames: int | None = None) -> None:
        frame = 0
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.handle_click(event.pos)
            self.update(dt)
            self.render_frame()
            frame += 1
            if max_frames is not None and frame >= max_frames:
                running = False
        pygame.quit()


def main() -> None:
    parser = argparse.ArgumentParser(description="ADCS Pygame Computer-to-Computer Simulator")
    parser.add_argument("--headless-smoke", action="store_true", help="Render 5 frames in dummy video mode and exit.")
    args = parser.parse_args()
    sim = ADCSPygameSimulator(headless=args.headless_smoke)
    sim.run(max_frames=5 if args.headless_smoke else None)


if __name__ == "__main__":
    main()
