#!/usr/bin/env python3
"""Staged particle animation: a rotating circle rises into a heart."""

from __future__ import annotations

import argparse
import colorsys
import math
import random
import sys
import time
from dataclasses import dataclass

from PyQt6.QtCore import QPoint, QTimer, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget


WIDTH = 900
HEIGHT = 800
FRAME_MS = 16
CIRCLE_SPIN_SPEED = 2.8


@dataclass(frozen=True)
class Point3D:
    x: float
    y: float
    z: float


@dataclass(frozen=True)
class HeartParticle:
    position: Point3D
    size: float
    phase: float
    fill: float


@dataclass(frozen=True)
class CircleParticle:
    start: Point3D
    size: float
    phase: float
    target: Point3D | None = None
    target_size: float | None = None


def parse_hex_color(value: str) -> tuple[float, float, float]:
    """Return an RGB tuple in 0..1 from #RGB or #RRGGBB."""
    color = value.strip().lstrip("#")
    if len(color) == 3:
        color = "".join(channel * 2 for channel in color)
    if len(color) != 6:
        raise argparse.ArgumentTypeError("color must be #RGB or #RRGGBB")

    try:
        red = int(color[0:2], 16) / 255
        green = int(color[2:4], 16) / 255
        blue = int(color[4:6], 16) / 255
    except ValueError as exc:
        raise argparse.ArgumentTypeError("color must contain only hex digits") from exc

    return red, green, blue


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    return max(lower, min(upper, value))


def opacity_value(value: str) -> float:
    number = float(value)
    if not 0.05 <= number <= 1.0:
        raise argparse.ArgumentTypeError("must be between 0.05 and 1.0")
    return number


def smoothstep(value: float) -> float:
    value = clamp(value)
    return value * value * (3 - 2 * value)


def ease_in_cubic(value: float) -> float:
    value = clamp(value)
    return value * value * value


def mix(a: float, b: float, amount: float) -> float:
    return a + (b - a) * amount


def heart_curve(theta: float) -> tuple[float, float]:
    x = 16 * math.sin(theta) ** 3
    y = 13 * math.cos(theta) - 5 * math.cos(2 * theta)
    y -= 2 * math.cos(3 * theta) + math.cos(4 * theta)
    return x, y


def build_heart_particles(count: int) -> list[HeartParticle]:
    particles: list[HeartParticle] = []
    for _ in range(count):
        theta = random.uniform(0, 2 * math.pi)
        edge_x, edge_y = heart_curve(theta)
        fill = math.sqrt(random.random())
        thickness = (1 - fill) * 8 + 1.4
        position = Point3D(
            x=edge_x * fill,
            y=-edge_y * fill,
            z=random.uniform(-thickness, thickness),
        )
        particles.append(
            HeartParticle(
                position=position,
                size=random.uniform(1.2, 3.2) * (0.75 + fill * 0.35),
                phase=random.uniform(0, 2 * math.pi),
                fill=fill,
            )
        )
    return particles


def build_circle_particles(
    count: int,
    merge_targets: list[HeartParticle],
    circle_radius: float,
    circle_y: float,
) -> list[CircleParticle]:
    particles: list[CircleParticle] = []
    for index in range(count):
        angle = random.uniform(0, 2 * math.pi)
        radius = circle_radius * math.sqrt(random.random())
        start = Point3D(
            x=math.cos(angle) * radius,
            y=circle_y + random.uniform(-1.4, 1.4),
            z=math.sin(angle) * radius,
        )
        target = merge_targets[index].position if index < len(merge_targets) else None
        target_size = merge_targets[index].size if index < len(merge_targets) else None
        particles.append(
            CircleParticle(
                start=start,
                size=random.uniform(1.2, 2.8),
                phase=random.uniform(0, 2 * math.pi),
                target=target,
                target_size=target_size,
            )
        )
    return particles


class CircleToHeartAnimation(QWidget):
    def __init__(
        self,
        initial_rgb: tuple[float, float, float],
        circle_rgb: tuple[float, float, float],
        heart_particles: int,
        circle_particles: int,
        merge_count: int,
        spin_seconds: float,
        merge_seconds: float,
        final_seconds: float,
        circle_radius: float,
        auto_close: bool,
        opacity: float,
        decorated: bool,
    ) -> None:
        super().__init__()
        self.setWindowTitle("Circle Particles Merging Into A Heart")
        self.resize(WIDTH, HEIGHT)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setWindowOpacity(opacity)
        if not decorated:
            self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)

        hue, saturation, value = colorsys.rgb_to_hsv(*initial_rgb)
        circle_hue, circle_saturation, circle_value = colorsys.rgb_to_hsv(*circle_rgb)
        self.hue = hue
        self.saturation = saturation
        self.brightness = value
        self.circle_hue = circle_hue
        self.circle_saturation = circle_saturation
        self.circle_value = circle_value

        self.merge_count = min(merge_count, heart_particles, circle_particles)
        self.base_heart = build_heart_particles(max(0, heart_particles - self.merge_count))
        self.merge_targets = build_heart_particles(self.merge_count)
        self.circle_particles = build_circle_particles(
            circle_particles,
            self.merge_targets,
            circle_radius=circle_radius,
            circle_y=17.5,
        )

        self.spin_seconds = max(0.1, spin_seconds)
        self.merge_seconds = max(0.1, merge_seconds)
        self.final_seconds = max(0.1, final_seconds)
        self.total_seconds = self.spin_seconds + self.merge_seconds + self.final_seconds
        self.auto_close = auto_close
        self.start_time = time.perf_counter()
        self.clock = 0.0
        self.closed = False
        self.drag_position: QPoint | None = None
        self.heart_angle_at_merge_end = CIRCLE_SPIN_SPEED * self.merge_seconds / 3

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(FRAME_MS)

    def heart_color(self, depth: float, phase: float, merge_amount: float = 1.0) -> QColor:
        hue = (self.hue + depth * 0.04 + math.sin(phase) * 0.01) % 1.0
        pulse = 0.82 + 0.18 * depth + 0.08 * math.sin(self.clock * 5 + phase)
        return self.to_qcolor(hue, self.saturation, self.brightness * pulse * merge_amount)

    def circle_color(self, depth: float, phase: float, merge_amount: float = 0.0) -> QColor:
        hue = mix(self.circle_hue, self.hue, merge_amount)
        hue = (hue + depth * 0.05 + math.sin(self.clock * 4 + phase) * 0.015) % 1.0
        saturation = mix(self.circle_saturation, self.saturation, merge_amount)
        brightness = mix(self.circle_value, self.brightness, merge_amount)
        sparkle = 0.74 + 0.3 * depth + 0.12 * math.sin(self.clock * 7 + phase)
        return self.to_qcolor(hue, saturation, brightness * sparkle)

    @staticmethod
    def to_qcolor(hue: float, saturation: float, brightness: float) -> QColor:
        red, green, blue = colorsys.hsv_to_rgb(hue, clamp(saturation), clamp(brightness))
        return QColor(int(red * 255), int(green * 255), int(blue * 255), 255)

    def project(self, point: Point3D, center_x: float, center_y: float, scale: float) -> tuple[float, float, float]:
        camera = 390
        perspective = camera / (camera - point.z * 8)
        return center_x + point.x * scale * perspective, center_y + point.y * scale * perspective, perspective

    def rotated_around_spine(self, point: Point3D, angle: float) -> Point3D:
        sin_angle = math.sin(angle)
        cos_angle = math.cos(angle)
        return Point3D(
            x=point.x * cos_angle + point.z * sin_angle,
            y=point.y,
            z=-point.x * sin_angle + point.z * cos_angle,
        )

    def moving_circle_position(self, particle: CircleParticle, angle: float) -> Point3D:
        spin = self.rotated_around_spine(particle.start, angle + particle.phase * 0.08)
        wobble = math.sin(self.clock * 8 + particle.phase) * 0.35
        return Point3D(spin.x, spin.y + wobble, spin.z)

    def merged_particle_position(
        self,
        particle: CircleParticle,
        circle_angle: float,
        heart_angle: float,
        merge_progress: float,
    ) -> tuple[Point3D, float]:
        start = self.moving_circle_position(particle, circle_angle)
        if particle.target is None:
            return start, 0.0
        target = self.rotated_around_spine(particle.target, heart_angle)

        delay = (math.sin(particle.phase) + 1) * 0.08
        local_progress = smoothstep((merge_progress - delay) / 0.84)
        pull = ease_in_cubic(local_progress)

        dx = target.x - start.x
        dy = target.y - start.y
        dz = target.z - start.z
        distance = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        tangent_x = -dz / distance
        tangent_z = dx / distance
        swirl = math.sin((1 - local_progress) * math.pi * 3 + particle.phase)
        swirl_radius = (1 - local_progress) ** 2 * 4.2
        settle = math.sin(local_progress * math.pi) * local_progress * 1.8

        position = Point3D(
            x=mix(start.x, target.x, pull) + tangent_x * swirl * swirl_radius,
            y=mix(start.y, target.y, pull) + math.sin(particle.phase + self.clock * 6) * (1 - local_progress) * 0.45,
            z=mix(start.z, target.z, pull) + tangent_z * swirl * swirl_radius - settle,
        )
        return position, local_progress

    def heart_angle(self, merge_progress: float, final_progress: float) -> float:
        if merge_progress < 1:
            return self.heart_angle_at_merge_end * merge_progress**3

        return self.heart_angle_at_merge_end + CIRCLE_SPIN_SPEED * self.final_seconds * final_progress

    def projected_heart_particles(
        self,
        particles: list[HeartParticle],
        heart_angle: float,
        center_x: float,
        center_y: float,
        scale: float,
    ) -> list[tuple[float, float, float, float, QColor]]:
        projected: list[tuple[float, float, float, float, QColor]] = []
        for particle in particles:
            pulse = 1 + 0.015 * math.sin(self.clock * 6 + particle.phase)
            position = Point3D(
                particle.position.x * pulse,
                particle.position.y * pulse,
                particle.position.z,
            )
            rotated = self.rotated_around_spine(position, heart_angle)
            x, y, perspective = self.project(rotated, center_x, center_y, scale)
            depth = clamp((rotated.z + 18) / 36)
            radius = particle.size * (0.75 + depth * 1.45) * perspective
            color = self.heart_color(depth, particle.phase)
            projected.append((depth, x, y, radius, color))
        return projected

    def rendered_particles(self) -> list[tuple[float, float, float, float, QColor]]:
        width = max(self.width(), 1)
        height = max(self.height(), 1)
        center_x = width / 2
        heart_center_y = height * 0.38
        scale = min(width, height) / 39

        merge_progress = clamp((self.clock - self.spin_seconds) / self.merge_seconds)
        final_progress = clamp((self.clock - self.spin_seconds - self.merge_seconds) / self.final_seconds)
        heart_angle = self.heart_angle(merge_progress, final_progress)
        circle_angle = self.clock * CIRCLE_SPIN_SPEED

        rendered: list[tuple[float, float, float, float, QColor]] = []
        rendered.extend(self.projected_heart_particles(self.base_heart, heart_angle, center_x, heart_center_y, scale))

        for particle in self.circle_particles:
            position, amount = self.merged_particle_position(particle, circle_angle, heart_angle, merge_progress)
            if amount >= 0.995 and particle.target is not None:
                position = self.rotated_around_spine(particle.target, heart_angle)

            if merge_progress >= 1 and particle.target is None:
                position = self.rotated_around_spine(particle.start, circle_angle + heart_angle)

            x, y, perspective = self.project(position, center_x, heart_center_y, scale)
            depth = clamp((position.z + 22) / 44)
            target_size = particle.target_size if particle.target_size is not None else particle.size
            size = mix(particle.size, target_size, amount)
            radius = size * (0.85 + depth * 1.25) * perspective
            color = self.circle_color(depth, particle.phase, amount)
            rendered.append((depth, x, y, radius, color))

        return rendered

    def tick(self) -> None:
        self.clock = time.perf_counter() - self.start_time
        if self.clock >= self.total_seconds:
            if self.auto_close and not self.closed:
                self.closed = True
                QTimer.singleShot(300, self.close)
            self.timer.stop()
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(Qt.PenStyle.NoPen))

        for _depth, x, y, radius, color in sorted(self.rendered_particles()):
            painter.setBrush(color)
            painter.drawEllipse(int(x - radius), int(y - radius), int(radius * 2), int(radius * 2))

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self.drag_position is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.drag_position = None
            event.accept()


def positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def non_negative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return number


def positive_float(value: str) -> float:
    number = float(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def main() -> None:
    parser = argparse.ArgumentParser(description="Particle circle merging into a rotating heart")
    parser.add_argument(
        "--color",
        default="#ff3366",
        type=parse_hex_color,
        help="heart color as #RGB or #RRGGBB, for example #ff3366",
    )
    parser.add_argument(
        "--circle-color",
        default="#30d5ff",
        type=parse_hex_color,
        help="starting circle color as #RGB or #RRGGBB, for example #30d5ff",
    )
    parser.add_argument("--heart-particles", type=positive_int, default=1250, help="total heart particle count")
    parser.add_argument("--circle-particles", type=positive_int, default=520, help="particle count in the lower circle")
    parser.add_argument(
        "--merge-count",
        type=non_negative_int,
        default=0,
        help="circle particles that fly into the heart; 0 means all circle particles",
    )
    parser.add_argument("--circle-radius", type=positive_float, default=5.4, help="radius of the lower particle circle")
    parser.add_argument("--spin-seconds", type=positive_float, default=2.1, help="seconds before particles fly upward")
    parser.add_argument("--merge-seconds", type=positive_float, default=3.2, help="seconds for circle particles to merge into the heart")
    parser.add_argument("--final-seconds", type=positive_float, default=2.6, help="seconds the heart and circle rotate together")
    parser.add_argument("--no-auto-close", action="store_true", help="hold the final frame instead of closing the window")
    parser.add_argument(
        "--opacity",
        type=opacity_value,
        default=1.0,
        help="whole-window opacity from 0.05 to 1.0; background remains transparent",
    )
    parser.add_argument("--decorated", action="store_true", help="keep the normal title bar and window border")
    args = parser.parse_args()
    merge_count = args.circle_particles if args.merge_count == 0 else args.merge_count

    app = QApplication(sys.argv)
    window = CircleToHeartAnimation(
        initial_rgb=args.color,
        circle_rgb=args.circle_color,
        heart_particles=args.heart_particles,
        circle_particles=args.circle_particles,
        merge_count=merge_count,
        spin_seconds=args.spin_seconds,
        merge_seconds=args.merge_seconds,
        final_seconds=args.final_seconds,
        circle_radius=args.circle_radius,
        auto_close=not args.no_auto_close,
        opacity=args.opacity,
        decorated=args.decorated,
    )
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
