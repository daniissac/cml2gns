"""
Models for CML topologies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class CMLTopology:
    """
    Model for a CML topology.
    """

    name: str = "Unnamed Topology"
    description: str = ""
    notes: str = ""
    nodes: dict[str, CMLNode] = field(default_factory=dict)
    links: dict[str, CMLLink] = field(default_factory=dict)
    annotations: list[Any] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.name = self.name or "Unnamed Topology"
        self.description = self.description or ""
        self.notes = self.notes or ""

    def add_node(self, node: CMLNode) -> None:
        """Add a node to the topology."""
        if node.id in self.nodes:
            raise ValueError(f"Duplicate node ID: {node.id}")
        self.nodes[node.id] = node

    def add_link(self, link: CMLLink) -> None:
        """Add a link to the topology."""
        if link.id in self.links:
            raise ValueError(f"Duplicate link ID: {link.id}")
        self.links[link.id] = link

    def to_dict(self) -> dict[str, Any]:
        """Serialize the topology back to CML YAML-compatible dict."""
        links = []
        for link in self.links.values():
            node1 = self.nodes.get(link.node1_id)
            node2 = self.nodes.get(link.node2_id)
            links.append(
                {
                    "id": link.id,
                    "n1": link.node1_id,
                    "i1": (
                        node1.get_interface_id(link.interface1)
                        if node1
                        else link.interface1
                    ),
                    "n2": link.node2_id,
                    "i2": (
                        node2.get_interface_id(link.interface2)
                        if node2
                        else link.interface2
                    ),
                }
            )
        return {
            "lab": {
                "title": self.name,
                "description": self.description,
                "notes": self.notes,
                "version": "0.3.0",
                "nodes": [node.to_dict() for node in self.nodes.values()],
                "links": links,
            }
        }

    def __repr__(self) -> str:
        return (
            f"CMLTopology(name={self.name}, nodes={len(self.nodes)}, "
            f"links={len(self.links)})"
        )


@dataclass
class CMLInterface:
    """
    Model for a CML node interface.
    """

    id: Any
    label: str | None = None
    slot: Any | None = None
    type: str | None = None

    def __init__(
        self,
        id: Any,
        label: str | None = None,
        slot: Any | None = None,
        iface_type: str | None = None,
        type: str | None = None,
    ) -> None:
        self.id = id
        self.label = label
        self.slot = slot
        self.type = type if type is not None else iface_type

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"id": self.id}
        if self.label:
            d["label"] = self.label
        if self.slot is not None:
            d["slot"] = self.slot
        if self.type:
            d["type"] = self.type
        return d

    def __repr__(self) -> str:
        return f"CMLInterface(id={self.id}, label={self.label})"


@dataclass
class CMLNode:
    """
    Model for a CML node.
    """

    id: str
    label: str = ""
    node_type: str | None = None
    x: float = 0
    y: float = 0
    configuration: Any = None
    image_definition: str | None = None
    ram: Any | None = None
    cpus: Any | None = None
    boot_disk_size: Any | None = None
    data_volume: Any | None = None
    cpu_limit: Any | None = None
    tags: list[Any] | None = None
    interfaces: list[CMLInterface | str] = field(default_factory=list)
    configuration_files: list[dict[str, str]] = field(default_factory=list, init=False)
    gns3_template: str | None = field(default=None, init=False)
    console_type: str | None = field(default=None, init=False)
    gns3_compute_type: str | None = field(default=None, init=False)
    gns3_symbol: str | None = field(default=None, init=False)
    gns3_properties: dict[str, Any] = field(default_factory=dict, init=False)
    gns3_template_id: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.label = self.label or self.id
        self.configuration, self.configuration_files = self._normalize_configuration(
            self.configuration
        )
        self.tags = self.tags or []

    @staticmethod
    def _normalize_configuration(
        configuration: Any,
    ) -> tuple[str, list[dict[str, str]]]:
        """Normalize legacy text and current named CML config records.

        CML exports may represent a node configuration as a string or as a
        list of ``{name, content}`` records. ``configuration`` remains the
        primary config text for backwards compatibility, while
        ``configuration_files`` retains every named record.
        """
        if configuration is None or configuration == "" or configuration == []:
            return "", []
        if isinstance(configuration, str):
            return configuration, []

        records = configuration if isinstance(configuration, list) else [configuration]
        normalized: list[dict[str, str]] = []
        for index, record in enumerate(records, start=1):
            if not isinstance(record, dict):
                raise ValueError(
                    "CML node configuration records must be mappings with "
                    "'name' and 'content' fields"
                )
            name = record.get("name") or f"config_{index}.txt"
            content = record.get("content", "")
            if not isinstance(name, str) or not isinstance(content, str):
                raise ValueError(
                    "CML node configuration record names and contents must be strings"
                )
            normalized.append({"name": name, "content": content})

        primary = normalized[0]["content"] if normalized else ""
        return primary, normalized

    def iter_configurations(self) -> list[dict[str, Any]]:
        """Return every config as a named record without exposing mutable state."""
        if self.configuration_files:
            return [dict(record) for record in self.configuration_files]
        if self.configuration:
            return [{"name": None, "content": self.configuration}]
        return []

    def add_interface(self, interface: CMLInterface | str) -> None:
        """Add an interface to the node (CMLInterface or str)."""
        self.interfaces.append(interface)

    def get_interface_label(self, interface_id: Any) -> str | None:
        """Resolve an interface ID to its label, falling back to the ID itself."""
        for iface in self.interfaces:
            if isinstance(iface, CMLInterface):
                if str(iface.id) == str(interface_id):
                    return iface.label or str(interface_id)
            elif str(iface) == str(interface_id):
                return str(iface)
        return str(interface_id) if interface_id is not None else None

    def get_interface_id(self, interface_ref: Any) -> Any:
        """Resolve an interface label back to its CML interface ID."""
        for iface in self.interfaces:
            if isinstance(iface, CMLInterface):
                if str(iface.id) == str(interface_ref):
                    return iface.id
                if iface.label and str(iface.label) == str(interface_ref):
                    return iface.id
            elif str(iface) == str(interface_ref):
                return iface
        return interface_ref

    def to_dict(self) -> dict[str, Any]:
        configuration: Any = (
            [dict(record) for record in self.configuration_files]
            if self.configuration_files
            else self.configuration
        )
        d: dict[str, Any] = {
            "id": self.id,
            "label": self.label,
            "node_definition": self.node_type,
            "x": self.x,
            "y": self.y,
            "configuration": configuration,
        }
        if self.image_definition:
            d["image_definition"] = self.image_definition
        if self.ram is not None:
            d["ram"] = self.ram
        if self.cpus is not None:
            d["cpus"] = self.cpus
        if self.boot_disk_size is not None:
            d["boot_disk_size"] = self.boot_disk_size
        if self.data_volume is not None:
            d["data_volume"] = self.data_volume
        if self.cpu_limit is not None:
            d["cpu_limit"] = self.cpu_limit
        if self.interfaces:
            d["interfaces"] = [
                iface.to_dict() if isinstance(iface, CMLInterface) else {"id": iface}
                for iface in self.interfaces
            ]
        if self.tags:
            d["tags"] = self.tags
        return d

    def __repr__(self) -> str:
        return f"CMLNode(id={self.id}, type={self.node_type})"


@dataclass
class CMLLink:
    """
    Model for a CML link.
    """

    id: str
    node1_id: str
    interface1: Any
    node2_id: str
    interface2: Any

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "n1": self.node1_id,
            "i1": self.interface1,
            "n2": self.node2_id,
            "i2": self.interface2,
        }

    def __repr__(self) -> str:
        return (
            f"CMLLink(id={self.id}, {self.node1_id}:{self.interface1} <-> "
            f"{self.node2_id}:{self.interface2})"
        )
