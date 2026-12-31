import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)


def render_master_icon(size: int = 512) -> QImage:
    _app = QGuiApplication.instance() or QGuiApplication([])
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)

    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)

    # 1. Windows 11 Squircle Tile Background
    tile_rect = QRectF(28.0, 28.0, 456.0, 456.0)
    bg_grad = QLinearGradient(QPointF(28.0, 28.0), QPointF(484.0, 484.0))
    bg_grad.setColorAt(0.0, QColor("#101b33"))
    bg_grad.setColorAt(0.55, QColor("#0b1322"))
    bg_grad.setColorAt(1.0, QColor("#070b13"))

    border_grad = QLinearGradient(QPointF(28.0, 28.0), QPointF(484.0, 484.0))
    border_grad.setColorAt(0.0, QColor("#38bdf8"))
    border_grad.setColorAt(0.5, QColor("#0284c7"))
    border_grad.setColorAt(1.0, QColor("#1e3a5f"))

    p.setPen(QPen(QBrush(border_grad), 12.0))
    p.setBrush(QBrush(bg_grad))
    p.drawRoundedRect(tile_rect, 108.0, 108.0)

    # 2. Subtle ambient cyan glow in center
    glow = QRadialGradient(QPointF(256.0, 252.0), 195.0)
    glow.setColorAt(0.0, QColor(14, 165, 233, 68))
    glow.setColorAt(1.0, QColor(14, 165, 233, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(glow))
    p.drawEllipse(QPointF(256.0, 252.0), 195.0, 195.0)

    # 3. Telemetry Gauge Arc
    arc_rect = QRectF(100.0, 100.0, 312.0, 312.0)
    track_pen = QPen(QColor(56, 189, 248, 45), 22.0, Qt.SolidLine, Qt.RoundCap)
    p.setPen(track_pen)
    p.setBrush(Qt.NoBrush)
    p.drawArc(arc_rect, 210 * 16, -240 * 16)

    arc_grad = QLinearGradient(QPointF(100.0, 256.0), QPointF(412.0, 120.0))
    arc_grad.setColorAt(0.0, QColor("#0078D4"))
    arc_grad.setColorAt(1.0, QColor("#38bdf8"))
    active_pen = QPen(QBrush(arc_grad), 22.0, Qt.SolidLine, Qt.RoundCap)
    p.setPen(active_pen)
    p.drawArc(arc_rect, 210 * 16, -185 * 16)

    # 4. Central Optimization Bolt Emblem (Drop shadow + Gradient Fill)
    bolt = QPainterPath()
    bolt.moveTo(286.0, 118.0)
    bolt.lineTo(174.0, 268.0)
    bolt.lineTo(248.0, 268.0)
    bolt.lineTo(222.0, 396.0)
    bolt.lineTo(342.0, 236.0)
    bolt.lineTo(266.0, 236.0)
    bolt.closeSubpath()

    shadow_path = bolt.translated(0.0, 10.0)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 120))
    p.drawPath(shadow_path)

    bolt_grad = QLinearGradient(QPointF(256.0, 118.0), QPointF(256.0, 396.0))
    bolt_grad.setColorAt(0.0, QColor("#ffffff"))
    bolt_grad.setColorAt(0.45, QColor("#bae6fd"))
    bolt_grad.setColorAt(1.0, QColor("#38bdf8"))

    p.setPen(QPen(QColor("#e0f2fe"), 3.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QBrush(bolt_grad))
    p.drawPath(bolt)

    p.end()
    return img


def qimage_to_dib_bytes(img: QImage) -> bytes:
    argb = img.convertToFormat(QImage.Format_ARGB32)
    w, h = argb.width(), argb.height()
    stride = argb.bytesPerLine()
    raw = bytes(argb.constBits())

    xor_buf = bytearray()
    and_row_bytes = ((w + 31) // 32) * 4
    and_buf = bytearray()

    for y in range(h - 1, -1, -1):
        row = raw[y * stride : y * stride + w * 4]
        xor_buf.extend(row)

        and_row = bytearray(and_row_bytes)
        for x in range(w):
            alpha = row[x * 4 + 3]
            if alpha < 16:
                and_row[x // 8] |= 1 << (7 - (x % 8))
        and_buf.extend(and_row)

    bih = struct.pack(
        "<IiiHHIIiiII",
        40,
        w,
        h * 2,
        1,
        32,
        0,
        len(xor_buf) + len(and_buf),
        0,
        0,
        0,
        0,
    )
    return bih + bytes(xor_buf) + bytes(and_buf)


def qimage_to_png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(buf.data())


def build_ico(ico_path: Path, png_preview_path: Path) -> None:
    master = render_master_icon(512)
    ico_path.parent.mkdir(parents=True, exist_ok=True)

    preview = master.scaled(256, 256, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    preview.save(str(png_preview_path), "PNG")

    sizes = [16, 24, 32, 48, 64, 256]
    frames = []
    for sz in sizes:
        scaled = master.scaled(sz, sz, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        payload = qimage_to_png_bytes(scaled) if sz == 256 else qimage_to_dib_bytes(scaled)
        frames.append((sz, payload))

    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + (16 * len(frames))
    entries = bytearray()
    blobs = bytearray()

    for sz, payload in frames:
        dim_byte = 0 if sz == 256 else sz
        entries.extend(struct.pack("<BBBBHHII", dim_byte, dim_byte, 0, 0, 1, 32, len(payload), offset))
        blobs.extend(payload)
        offset += len(payload)

    ico_path.write_bytes(header + bytes(entries) + bytes(blobs))
    print(f"OK: Icono oficial generado en {ico_path} ({ico_path.stat().st_size} bytes)")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    build_ico(root / "assets" / "icon.ico", root / "assets" / "icon_preview.png")