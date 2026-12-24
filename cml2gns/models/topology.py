"""Shared topology typing helpers."""

from __future__ import annotations

from typing import Any, Protocol, Union

from cml2gns.models.cml_model import CMLTopology
from cml2gns.models.virl_model import VIRLTopology


class TopologyNode(Protocol):
    """Duck-typed node shared by CML and VIRL topologies."""

    id: str
    label: str
    node_type: str | None
    x: Any
    y: Any
    configuration: str
    gns3_template: str | None
    console_type: str | None


class TopologyLink(Protocol):
    """Duck-typed link shared by CML and VIRL topologies."""

    id: str
    node1_id: str
    node2_id: str
    interface1: Any
    interface2: Any


class Topology(Protocol):
    """Duck-typed topology produced by any supported parser."""

    name: str
    description: str
    notes: str
    nodes: dict[str, Any]
    links: dict[str, Any]


ParsedTopology = Union[CMLTopology, VIRLTopology]
