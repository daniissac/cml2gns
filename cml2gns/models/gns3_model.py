"""
Models for GNS3 projects.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from typing import Any

# Serial interface patterns for link_type detection
_SERIAL_PATTERN = re.compile(r"^[Ss]erial", re.IGNORECASE)


@dataclass
class GNS3Project:
    """
    Model for a GNS3 project.
    """

    DEFAULT_VERSION = "2.2.59"
    DEFAULT_REVISION = 9

    name: str = "Unnamed Project"
    project_id: str | None = None
    version: str = DEFAULT_VERSION
    revision: int = DEFAULT_REVISION
    nodes: dict[str | None, GNS3Node] = field(default_factory=dict)
    links: dict[str | None, GNS3Link] = field(default_factory=dict)
    drawings: list[GNS3Drawing] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.name = self.name or "Unnamed Project"
        self.version = self.version or self.DEFAULT_VERSION
        if self.revision is None:
            self.revision = self.DEFAULT_REVISION

    def add_node(self, node: GNS3Node) -> None:
        """Add a node to the project."""
        self.nodes[node.node_id] = node

    def add_link(self, link: GNS3Link) -> None:
        """Add a link to the project."""
        self.links[link.link_id] = link

    def add_drawing(self, drawing: GNS3Drawing) -> None:
        """Add a drawing/annotation to the project."""
        self.drawings.append(drawing)

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_id": self.project_id,
            "name": self.name,
            "auto_start": False,
            "auto_close": True,
            "scene_width": 2000,
            "scene_height": 1000,
            "revision": self.revision,
            "version": self.version,
            "type": "topology",
            "topology": {
                "nodes": [node.to_dict() for node in self.nodes.values()],
                "links": [link.to_dict() for link in self.links.values()],
                "drawings": [d.to_dict() for d in self.drawings],
                "computes": [],
            },
        }

    def __repr__(self) -> str:
        return (
            f"GNS3Project(name={self.name}, nodes={len(self.nodes)}, "
            f"links={len(self.links)})"
        )


@dataclass
class GNS3Node:
    """
    Model for a GNS3 node.
    """

    name: str | None = None
    node_type: str | None = None
    node_id: str | None = None
    console_type: str = "telnet"
    compute_type: str = "qemu"
    x: float = 0
    y: float = 0
    symbol: str | None = None
    properties: dict[str, Any] | None = None
    template_id: str | None = None

    def __post_init__(self) -> None:
        self.symbol = self.symbol or ":/symbols/classic/computer.svg"
        self.properties = self.properties or {}

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "node_id": self.node_id,
            "name": self.name,
            "node_type": self.compute_type,
            "compute_id": "local",
            "console_type": self.console_type,
            "console_auto_start": False,
            "symbol": self.symbol,
            "x": self.x,
            "y": self.y,
            "z": 1,
            "properties": dict(self.properties or {}),
        }
        if self.template_id:
            data["template_id"] = self.template_id
        return data

    def __repr__(self) -> str:
        return f"GNS3Node(name={self.name}, type={self.node_type})"


@dataclass
class GNS3Link:
    """
    Model for a GNS3 link.
    """

    link_id: str | None = None
    node1_id: str | None = None
    node2_id: str | None = None
    interface1: Any = None
    interface2: Any = None

    def to_dict(self) -> dict[str, Any]:
        adapter1, port1 = self._parse_interface(self.interface1)
        adapter2, port2 = self._parse_interface(self.interface2)
        return {
            "link_id": self.link_id,
            "link_type": self._detect_link_type(),
            "nodes": [
                {
                    "node_id": self.node1_id,
                    "adapter_number": adapter1,
                    "port_number": port1,
                },
                {
                    "node_id": self.node2_id,
                    "adapter_number": adapter2,
                    "port_number": port2,
                },
            ],
            "suspend": False,
        }

    def _detect_link_type(self) -> str:
        """Return 'serial' if either interface looks like a serial port."""
        for iface in (self.interface1, self.interface2):
            if iface and _SERIAL_PATTERN.match(str(iface)):
                return "serial"
        return "ethernet"

    @staticmethod
    def _parse_interface(interface: Any) -> tuple[int, int]:
        """
        Parse an interface name into adapter and port numbers.

        For interfaces like GigabitEthernet0/1, the first number (0) is the
        adapter and the second (1) is the port. For single-number interfaces
        like eth0, the number is the adapter and port defaults to 0.
        """
        if interface is None:
            return 0, 0

        if isinstance(interface, (int, float)):
            return int(interface), 0

        match = re.search(r"(\d+)/(\d+)(?:/(\d+))?$", str(interface))
        if match:
            if match.group(3) is not None:
                return int(match.group(1)), int(match.group(3))
            return int(match.group(1)), int(match.group(2))

        match = re.search(r"(\d+)$", str(interface))
        if match:
            return int(match.group(1)), 0

        return 0, 0

    def __repr__(self) -> str:
        return (
            f"GNS3Link(id={self.link_id}, {self.node1_id}:{self.interface1} <-> "
            f"{self.node2_id}:{self.interface2})"
        )


@dataclass
class GNS3Drawing:
    """
    Model for a GNS3 drawing (annotation/label/shape on the canvas).
    """

    drawing_id: str | None = None
    svg: str | None = None
    x: float = 0
    y: float = 0
    z: float = 0
    rotation: float = 0
    locked: bool = False

    def __post_init__(self) -> None:
        self.drawing_id = self.drawing_id or str(uuid.uuid4())
        self.svg = self.svg or ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "drawing_id": self.drawing_id,
            "svg": self.svg,
            "x": self.x,
            "y": self.y,
            "z": self.z,
            "rotation": self.rotation,
            "locked": self.locked,
        }

    @staticmethod
    def from_text(
        text: str,
        x: float = 0,
        y: float = 0,
        font_size: int = 14,
        color: str = "#000000",
    ) -> GNS3Drawing:
        """Create a drawing from plain text (renders as an SVG text element)."""
        escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        height = font_size + 10
        width = max(len(text) * (font_size // 2), 50)
        svg = (
            f'<svg width="{width}" height="{height}">'
            f'<text font-family="monospace" font-size="{font_size}" '
            f'fill="{color}" x="0" y="{font_size}">{escaped}</text></svg>'
        )
        return GNS3Drawing(svg=svg, x=x, y=y)

    def __repr__(self) -> str:
        return f"GNS3Drawing(id={self.drawing_id}, x={self.x}, y={self.y})"
