"""
Pure conversion pipeline helpers.

These functions detect, parse, and inspect topology files without owning
CLI, filesystem layout, or GNS3 server side effects.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import yaml

from cml2gns.models.topology import ParsedTopology
from cml2gns.parsers.cml_parser import CMLParser
from cml2gns.parsers.containerlab_parser import ContainerlabParser
from cml2gns.parsers.gns3_parser import GNS3Parser
from cml2gns.parsers.virl_parser import VIRLParser
from cml2gns.utils.node_mappings import lookup_node_mapping

logger = logging.getLogger(__name__)

FileType = str


def detect_file_type(input_file: str | Path) -> FileType:
    """
    Detect if the input file is CML, VIRL, GNS3, or containerlab format.

    Returns:
        str: "cml", "virl", "gns3", or "containerlab"
    """
    input_path = Path(input_file)
    lower_name = input_path.name.lower()

    if lower_name.endswith((".clab.yml", ".clab.yaml")):
        logger.info(f"Detected containerlab format for {input_path}")
        return "containerlab"

    if input_path.suffix.lower() == ".gns3":
        logger.info(f"Detected GNS3 format for {input_path}")
        return "gns3"

    if input_path.suffix.lower() in {".xml", ".virl"}:
        logger.info(f"Detected VIRL format for {input_path}")
        return "virl"

    with open(input_path, encoding="utf-8") as f:
        content = f.read()

    if content.lstrip().startswith("{"):
        try:
            data = json.loads(content)
            if isinstance(data, dict) and (
                data.get("type") == "topology" or "topology" in data
            ):
                logger.info(f"Detected GNS3 format for {input_path}")
                return "gns3"
        except (json.JSONDecodeError, UnicodeDecodeError):
            pass

    if content.lstrip().startswith("<"):
        logger.info(f"Detected VIRL format for {input_path}")
        return "virl"

    try:
        data = yaml.safe_load(content)
    except yaml.YAMLError:
        data = None

    if isinstance(data, dict) and any(
        key in data for key in ("lab", "topology", "nodes")
    ):
        logger.info(f"Detected CML format for {input_path}")
        return "cml"

    logger.error(f"Could not determine file type for {input_path}")
    raise ValueError(
        f"Unknown file format for {input_path}. "
        f"Must be CML, VIRL, GNS3, or containerlab."
    )


def parse_topology(
    input_file: str | Path,
    *,
    cml_parser: CMLParser | None = None,
    virl_parser: VIRLParser | None = None,
) -> tuple[ParsedTopology, FileType]:
    """Parse an input file and return the topology and detected file type."""
    input_path = Path(input_file)
    file_type = detect_file_type(input_path)

    if file_type == "cml":
        topology: ParsedTopology = (cml_parser or CMLParser()).parse(input_path)
    elif file_type == "virl":
        topology = (virl_parser or VIRLParser()).parse(input_path)
    elif file_type == "gns3":
        topology = GNS3Parser().parse(input_path)
    elif file_type == "containerlab":
        topology = ContainerlabParser().parse(input_path)
    else:
        raise ValueError(f"Unsupported file type: {file_type}")

    return topology, file_type


def unmapped_node_types(
    topology: ParsedTopology, node_mappings: dict[str, Any]
) -> set[str]:
    """Return node types that have no mapping in ``node_mappings``."""
    unmapped: set[str] = set()
    for node in topology.nodes.values():
        node_type = node.node_type or "unknown"
        if lookup_node_mapping(node_type, node_mappings) is None:
            unmapped.add(node_type)
    return unmapped
