"""
Models for VIRL topologies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class VIRLTopology:
    """
    Model for a VIRL topology.
    """

    name: str = "Unnamed Topology"
    description: str = ""
    notes: str = ""
    nodes: dict[str, VIRLNode] = field(default_factory=dict)
    links: dict[str, VIRLLink] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.name = self.name or "Unnamed Topology"
        self.description = self.description or ""
        self.notes = self.notes or ""

    def add_node(self, node: VIRLNode) -> None:
        """Add a node to the topology."""
        self.nodes[node.id] = node

    def add_link(self, link: VIRLLink) -> None:
        """Add a link to the topology."""
        self.links[link.id] = link

    def __repr__(self) -> str:
        return (
            f"VIRLTopology(name={self.name}, nodes={len(self.nodes)}, "
            f"links={len(self.links)})"
        )


@dataclass
class VIRLNode:
    """
    Model for a VIRL node.
    """

    id: str
    label: str = ""
    node_type: str | None = None
    x: float = 0
    y: float = 0
    configuration: str = ""
    image: str | None = None
    interfaces: list[Any] = field(default_factory=list)
    gns3_template: str | None = field(default=None, init=False)
    console_type: str | None = field(default=None, init=False)
    gns3_compute_type: str | None = field(default=None, init=False)
    gns3_symbol: str | None = field(default=None, init=False)
    gns3_properties: dict[str, Any] = field(default_factory=dict, init=False)
    gns3_template_id: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.label = self.label or self.id
        self.configuration = self.configuration or ""

    def add_interface(self, interface_id: Any) -> None:
        """Add an interface to the node."""
        self.interfaces.append(interface_id)

    def iter_configurations(self) -> list[dict[str, Any]]:
        """Return the VIRL startup config as a named record when present."""
        if self.configuration:
            return [{"name": None, "content": self.configuration}]
        return []

    def __repr__(self) -> str:
        return f"VIRLNode(id={self.id}, type={self.node_type})"


@dataclass
class VIRLLink:
    """
    Model for a VIRL link.
    """

    id: str
    node1_id: str
    interface1: Any
    node2_id: str
    interface2: Any

    def __repr__(self) -> str:
        return (
            f"VIRLLink(id={self.id}, {self.node1_id}:{self.interface1} <-> "
            f"{self.node2_id}:{self.interface2})"
        )
