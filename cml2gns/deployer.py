"""
Deploy parsed topologies onto a live GNS3 server.
"""

from __future__ import annotations

import logging
from typing import Any

from cml2gns.models.gns3_model import GNS3Link
from cml2gns.models.topology import ParsedTopology
from cml2gns.pipeline import parse_topology, unmapped_node_types
from cml2gns.utils.annotations import extract_drawings
from cml2gns.utils.node_mappings import lookup_node_mapping
from cml2gns.utils.validators import validate_topology

logger = logging.getLogger(__name__)


def deploy_topology(
    input_file: Any,
    client: Any,
    node_mappings: dict[str, Any],
    project_name: str | None = None,
    rollback_on_error: bool = True,
    *,
    cml_parser: Any = None,
    virl_parser: Any = None,
) -> dict[str, Any]:
    """Create a runnable project on a GNS3 server from installed templates.

    Offline ``.gns3`` generation cannot infer proprietary image filenames
    or local template settings. Server deployment resolves the mappings
    against templates that are actually installed and asks GNS3 to create
    each node from those templates.
    """
    topology, file_type = parse_topology(
        input_file, cml_parser=cml_parser, virl_parser=virl_parser
    )
    validate_topology(topology)

    used_mappings: dict[str, Any] = {}
    unmapped = unmapped_node_types(topology, node_mappings)
    for node in topology.nodes.values():
        node_type = node.node_type or "unknown"
        mapping = lookup_node_mapping(node_type, node_mappings)
        if mapping is not None:
            used_mappings[node_type] = mapping

    if unmapped:
        raise ValueError(
            "Cannot deploy unmapped node types: " + ", ".join(sorted(unmapped))
        )

    resolved, missing_templates = client.resolve_node_mappings(used_mappings)
    if missing_templates:
        raise ValueError(
            "Required GNS3 templates are not installed: "
            + ", ".join(sorted(set(missing_templates)))
        )

    project = client.create_project(project_name or topology.name)
    if not isinstance(project, dict) or not project.get("project_id"):
        raise ValueError("GNS3 server did not return a project_id")

    project_id = project["project_id"]
    created_nodes: dict[str, Any] = {}
    created_links = 0
    created_drawings = 0

    try:
        for node in topology.nodes.values():
            mapping = lookup_node_mapping(node.node_type or "unknown", resolved)
            if mapping is None:
                raise ValueError(
                    f"Cannot deploy unmapped node type: {node.node_type or 'unknown'}"
                )
            server_node = client.create_node_from_template(
                project_id=project_id,
                template_id=mapping["template_id"],
                name=node.label,
                x=node.x or 0,
                y=node.y or 0,
            )
            if not isinstance(server_node, dict) or not server_node.get("node_id"):
                raise ValueError(
                    f"GNS3 server did not return a node_id for {node.label}"
                )
            created_nodes[node.id] = server_node

        for link in topology.links.values():
            node1 = created_nodes[link.node1_id]
            node2 = created_nodes[link.node2_id]
            endpoints = [
                server_endpoint(node1, link.interface1),
                server_endpoint(node2, link.interface2),
            ]
            link_model = GNS3Link(
                interface1=link.interface1,
                interface2=link.interface2,
            )
            client.create_link(
                project_id,
                endpoints,
                link_type=link_model._detect_link_type(),
            )
            created_links += 1

        for drawing in extract_drawings(topology):
            client.create_drawing(project_id, drawing.to_dict())
            created_drawings += 1
    except Exception:
        if rollback_on_error:
            try:
                client.delete_project(project_id)
            except Exception:
                logger.exception(
                    "Failed to roll back partial GNS3 project %s", project_id
                )
        raise

    config_count = sum(
        len(node.iter_configurations())
        if hasattr(node, "iter_configurations")
        else int(bool(node.configuration))
        for node in topology.nodes.values()
    )
    return {
        "project_id": project_id,
        "project_name": project.get("name") or project_name or topology.name,
        "project_url": f"{client.base_url}/v2/projects/{project_id}",
        "file_type": file_type,
        "node_count": len(created_nodes),
        "link_count": created_links,
        "drawing_count": created_drawings,
        "config_count": config_count,
    }


def server_endpoint(server_node: dict[str, Any], interface: Any) -> dict[str, Any]:
    """Resolve a CML interface label to a server node adapter/port pair."""
    ports = server_node.get("ports") or []
    normalized = str(interface or "").casefold().replace(" ", "")

    for port in ports:
        names = (port.get("name"), port.get("short_name"))
        if any(
            name is not None and str(name).casefold().replace(" ", "") == normalized
            for name in names
        ):
            return {
                "node_id": server_node["node_id"],
                "adapter_number": int(port.get("adapter_number", 0)),
                "port_number": int(port.get("port_number", 0)),
            }

    adapter, port_number = GNS3Link._parse_interface(interface)
    if ports:
        for port in ports:
            if (
                int(port.get("adapter_number", -1)) == adapter
                and int(port.get("port_number", -1)) == port_number
            ):
                return {
                    "node_id": server_node["node_id"],
                    "adapter_number": adapter,
                    "port_number": port_number,
                }
        raise ValueError(
            f"Interface '{interface}' is not available on GNS3 node "
            f"'{server_node.get('name', server_node['node_id'])}'"
        )

    return {
        "node_id": server_node["node_id"],
        "adapter_number": adapter,
        "port_number": port_number,
    }


def topology_config_count(topology: ParsedTopology) -> int:
    """Count startup configurations attached to topology nodes."""
    return sum(
        len(node.iter_configurations())
        if hasattr(node, "iter_configurations")
        else int(bool(getattr(node, "configuration", "")))
        for node in topology.nodes.values()
    )
